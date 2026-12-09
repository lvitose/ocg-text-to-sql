#!/usr/bin/env python3
"""Five-vote LLM panel for root-cause classification of Text-to-SQL failures (stored per failure).

Every vote is an independent API call (provider-default sampling) whose raw response, prompt hash,
model id and token usage are written to <out_dir>/<failure_key>.json, so the agreement histogram and
any post-panel revision can be recomputed from the released files.

Usage:
  failure_panel.py --input failures_panel_input.jsonl --taxonomy failures_review.yaml \
                   --out-dir panel_votes [--model claude-opus-5] [--votes 5] [--thinking 4000] [--limit N] [--workers 4]
  failure_panel.py --aggregate --out-dir panel_votes --review failures_review.yaml   # histogram + majority vs human label
"""
import argparse, json, hashlib, os, sys, time, glob, collections, re, concurrent.futures as cf
import yaml

CATEGORIES = ['SCHEMA_LINKING_FAIL', 'WRONG_COLUMN', 'VALUE_LITERAL', 'LOGIC_FILTER', 'LOGIC_JOIN', 'LOGIC_AGGREGATION',
              'LOGIC_ARITHMETIC', 'LOGIC_ORDERING', 'SEMANTIC_EQUIVALENT', 'ANNOTATION_NOISE', 'AGENT_CRASH', 'LOGIC_OTHER']

SYSTEM_PROMPT = """You are one of five independent reviewers on a panel that classifies WHY a Text-to-SQL system's answer to a
business question was judged wrong by an execution-match comparator. You see the question, the gold SQL, the system's SQL,
the comparator's verdict, the first rows of both result sets and, for the agent, the schema context it had (the retrieval
seed and its tool calls). Assign exactly ONE root-cause category from the taxonomy. Reason about the queries themselves
(joins, filters, grain, arithmetic, literals, ordering) and about whether the gold is itself debatable.

Taxonomy (use the codes verbatim):
{definitions}

Rules:
- SCHEMA_LINKING_FAIL is for the agent only: a required column or table was neither in the seed nor surfaced by any tool
  call. The full-schema baseline always sees every column, so its wrong-column errors are WRONG_COLUMN.
- AGENT_CRASH only when the system produced no SQL at all (empty SQL).
- ANNOTATION_NOISE only when the system's reading of the question is a defensible alternative and the gold SQL is debatable;
  do not use it for ordinary mistakes.
- SEMANTIC_EQUIVALENT only when the SQL is functionally equivalent to the gold and the mismatch is a formatting/rounding
  artefact of the comparison, not a different answer.
- If several causes apply, pick the FIRST error in the chain that made the answer wrong.

Answer with a single JSON object and nothing else:
{{"category": "<code>", "subtype": "<short free text or null>", "confidence": <0.0-1.0>, "reason": "<one or two sentences>"}}"""


def build_user_prompt(f):
    def rows(x, n=5):
        if not x: return 'n/a'
        cols = x.get('columns') or []; rs = (x.get('rows') or [])[:n]
        return f"columns: {cols}\n" + "\n".join(str(r) for r in rs) + (f"\n... ({x.get('total_rows')} rows in total)" if x.get('total_rows') and x.get('total_rows') > n else '')
    parts = [f"TIER: OCG-{f['tier']}   SYSTEM: {'agent (graph-RAG seed + tools)' if f['system']=='agent' else 'full-schema baseline (information-complete dump, no tools)'}   ITERATION: {f['iter']}   QUESTION ID: {f['qid']}   DIFFICULTY: {f['difficulty']}",
             f"\nQUESTION:\n{f['question']}", f"\nGOLD SQL:\n{f['expected_sql']}", f"\nSYSTEM SQL:\n{f['actual_sql'] or '(empty — no SQL produced)'}",
             f"\nCOMPARATOR VERDICT: {f['mismatch_detail']}", f"\nGOLD RESULT (first rows):\n{rows(f.get('expected_result'))}", f"\nSYSTEM RESULT (first rows):\n{rows(f.get('actual_result'))}"]
    if f['system'] == 'agent':
        parts.append(f"\nTOOL CALLS MADE BY THE AGENT ({len(f.get('tool_calls') or [])}):\n" + "\n".join(f"- {c}" for c in (f.get('tool_calls') or [])) if f.get('tool_calls') else "\nTOOL CALLS MADE BY THE AGENT: none")
        miss = f.get('gold_columns_missing_from_seed')
        parts.append(f"\nGOLD COLUMNS NOT PRESENT IN THE SEED (computed): {miss if miss else 'none — every gold column was in the seed'}")
        parts.append(f"\nRETRIEVAL SEED THE AGENT RECEIVED:\n{f.get('seed') or '(none)'}")
    else:
        parts.append(f"\nBASELINE RETRY LOG: {f.get('retry_log')}")
    return "\n".join(parts)


def failure_key(f): return f"{f['qid']}__ocg{f['tier']}__{f['system']}__iter{f['iter']}"


def one_vote(client, model, system_prompt, user_prompt, thinking):
    kwargs = dict(model=model, max_tokens=1200, system=system_prompt, messages=[{"role": "user", "content": user_prompt}])
    if thinking:
        kwargs['thinking'] = {"type": "enabled", "budget_tokens": thinking}; kwargs['max_tokens'] = thinking + 1200
    for attempt in range(6):
        try:
            resp = client.messages.create(**kwargs)
            text = "".join(b.text for b in resp.content if getattr(b, 'type', '') == 'text')
            u = resp.usage
            usage = dict(input=u.input_tokens, output=u.output_tokens, cache_read=getattr(u, 'cache_read_input_tokens', 0) or 0)
            parsed = None
            try:
                s = text[text.index('{'):text.rindex('}') + 1]; parsed = json.loads(s)
            except Exception:
                parsed = None
            return dict(raw=text, parsed=parsed, usage=usage, stop_reason=resp.stop_reason)
        except Exception as e:
            wait = 5 * (attempt + 1); print(f"    retry {attempt+1}: {type(e).__name__}: {str(e)[:120]} (sleep {wait}s)", flush=True); time.sleep(wait)
    raise RuntimeError('panel call failed repeatedly')


def run(args):
    import anthropic
    client = anthropic.Anthropic()
    tax = yaml.safe_load(open(args.taxonomy))['meta']['category_definitions']
    defs = "\n".join(f"- {k}: {v}" for k, v in tax.items())
    system_prompt = SYSTEM_PROMPT.format(definitions=defs)
    failures = [json.loads(l) for l in open(args.input)]
    if args.limit: failures = failures[:args.limit]
    os.makedirs(args.out_dir, exist_ok=True)
    todo = []
    for f in failures:
        path = os.path.join(args.out_dir, failure_key(f) + '.json')
        existing = json.load(open(path)) if os.path.exists(path) else None
        have = len(existing['votes']) if existing else 0
        for v in range(have, args.votes): todo.append((f, path, v))
    print(f"{len(failures)} failures, {len(todo)} votes to collect with {args.model} (thinking={args.thinking})", flush=True)
    tot_in = tot_out = 0
    def work(item):
        f, path, v = item
        up = build_user_prompt(f)
        vote = one_vote(client, args.model, system_prompt, up, args.thinking)
        vote.update(vote_index=v, model=args.model, thinking_budget=args.thinking, prompt_sha256=hashlib.sha256((system_prompt + up).encode()).hexdigest()[:16], ts=time.strftime('%Y-%m-%dT%H:%M:%S'))
        return f, path, vote
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        for i, (f, path, vote) in enumerate(ex.map(work, todo), 1):
            rec = json.load(open(path)) if os.path.exists(path) else dict(key=failure_key(f), qid=f['qid'], tier=f['tier'], system=f['system'], iter=f['iter'], votes=[])
            rec['votes'].append(vote); rec['votes'].sort(key=lambda x: x['vote_index'])
            json.dump(rec, open(path, 'w'), indent=1)
            tot_in += vote['usage']['input']; tot_out += vote['usage']['output']
            cat = (vote['parsed'] or {}).get('category'); print(f"  [{i}/{len(todo)}] {rec['key']} vote{vote['vote_index']}: {cat}  (in {vote['usage']['input']}, out {vote['usage']['output']})", flush=True)
    print(f"done. tokens: input {tot_in:,} output {tot_out:,}")


def aggregate(args):
    review = yaml.safe_load(open(args.review)) if args.review else None
    human = {f"{f['qid']}__ocg{f['tier'].replace('OCG-','') if isinstance(f['tier'],str) else f['tier']}__{f['system']}__iter{f['iter']}": f.get('root_cause_category') for f in (review['failures'] if review else [])}
    hist = collections.Counter(); rows = []; revisions = []
    for path in sorted(glob.glob(os.path.join(args.out_dir, '*.json'))):
        rec = json.load(open(path)); cats = [(v['parsed'] or {}).get('category') for v in rec['votes']]
        cnt = collections.Counter(c for c in cats if c); top, n = (cnt.most_common(1)[0] if cnt else (None, 0))
        hist[n] += 1; h = human.get(rec['key'])
        rows.append(dict(key=rec['key'], votes=cats, majority=top, agreement=n, human=h))
        if h and top and top != h and n >= 3: revisions.append((rec['key'], h, top, n))
    print('agreement histogram (votes for the majority label):', dict(sorted(hist.items(), reverse=True)))
    print('failures with 5 votes:', sum(1 for r in rows if len([c for c in r['votes'] if c]) == 5), 'of', len(rows))
    if human:
        agree = sum(1 for r in rows if r['human'] and r['majority'] == r['human']); print(f'majority == human label: {agree}/{sum(1 for r in rows if r["human"])}')
        print(f'revisions (>=3 of 5 on an alternative to the human label): {len(revisions)}'); [print('  ', x) for x in revisions]
    json.dump(dict(histogram=dict(hist), rows=rows, revisions=revisions), open(os.path.join(args.out_dir, '_aggregate.json'), 'w'), indent=1)


def emit_batches(args):
    """Write one directory per batch: NNN_<key>.md per failure (identical prompt text to the API mode) + README with the
    answer format. A reviewer (human or LLM session) reads the files and writes answers.json in the same directory."""
    tax = yaml.safe_load(open(args.taxonomy))['meta']['category_definitions']
    defs = "\n".join(f"- {k}: {v}" for k, v in tax.items())
    system_prompt = SYSTEM_PROMPT.format(definitions=defs)
    failures = [json.loads(l) for l in open(args.input)]
    os.makedirs(args.out_dir, exist_ok=True)
    open(os.path.join(args.out_dir, 'PANEL_INSTRUCTIONS.md'), 'w').write(system_prompt + "\n")
    manifest = []
    for b in range(0, len(failures), args.batch_size):
        batch = failures[b:b + args.batch_size]; bdir = os.path.join(args.out_dir, f'batch_{b // args.batch_size + 1:02d}'); os.makedirs(bdir, exist_ok=True)
        keys = []
        for i, f in enumerate(batch, 1):
            k = failure_key(f); keys.append(k)
            open(os.path.join(bdir, f'{i:03d}_{k}.md'), 'w').write(f"# FAILURE {k}\n\n" + build_user_prompt(f) + "\n")
        manifest.append(dict(batch=os.path.basename(bdir), keys=keys))
    json.dump(manifest, open(os.path.join(args.out_dir, 'manifest.json'), 'w'), indent=1)
    print(f"{len(failures)} failures -> {len(manifest)} batches of <= {args.batch_size} in {args.out_dir}")


def merge_batches(args):
    """Merge round directories (<rounds_dir>/round_<r>/batch_XX/answers.json) into per-failure vote files."""
    os.makedirs(args.out_dir, exist_ok=True)
    manifest = json.load(open(os.path.join(args.batches, 'manifest.json')))
    votes = collections.defaultdict(list); missing = []
    for rd in sorted(glob.glob(os.path.join(args.rounds_dir, 'round_*'))):
        r = int(os.path.basename(rd).split('_')[1])
        for m in manifest:
            p = os.path.join(rd, m['batch'], 'answers.json')
            if not os.path.exists(p): missing.append((r, m['batch'])); continue
            ans = json.load(open(p)); byk = {a['key']: a for a in ans}
            for k in m['keys']:
                a = byk.get(k)
                cat = a.get('category') if a else None
                votes[k].append(dict(vote_index=r - 1, model=args.model, source=os.path.relpath(p, args.rounds_dir),
                                     parsed=(dict(category=cat, subtype=a.get('subtype'), confidence=a.get('confidence'), reason=a.get('reason')) if a else None),
                                     raw=json.dumps(a) if a else None, usage=None))
    for k, vs in votes.items():
        m = re.match(r'(.+)__ocg(\d+)__(agent|baseline)__iter(\d)', k)
        json.dump(dict(key=k, qid=m.group(1), tier=int(m.group(2)), system=m.group(3), iter=int(m.group(4)), votes=vs), open(os.path.join(args.out_dir, k + '.json'), 'w'), indent=1)
    bad = [k for k, vs in votes.items() if any(v['parsed'] is None or v['parsed']['category'] not in CATEGORIES for v in vs)]
    print(f"merged {len(votes)} failures; rounds present: {sorted(set(v['vote_index']+1 for vs in votes.values() for v in vs))}; missing answers: {missing[:10]}{'...' if len(missing)>10 else ''}; invalid/missing categories in {len(bad)} failures: {bad[:8]}")


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--input'); ap.add_argument('--taxonomy'); ap.add_argument('--out-dir', required=True)
    ap.add_argument('--model', default='claude-opus-5'); ap.add_argument('--votes', type=int, default=5); ap.add_argument('--thinking', type=int, default=4000)
    ap.add_argument('--limit', type=int, default=0); ap.add_argument('--workers', type=int, default=4); ap.add_argument('--aggregate', action='store_true'); ap.add_argument('--review')
    ap.add_argument('--emit-batches', action='store_true'); ap.add_argument('--batch-size', type=int, default=15); ap.add_argument('--merge-batches', action='store_true'); ap.add_argument('--batches'); ap.add_argument('--rounds-dir')
    a = ap.parse_args()
    import re
    if a.emit_batches: emit_batches(a)
    elif a.merge_batches: merge_batches(a)
    elif a.aggregate: aggregate(a)
    else: run(a)
