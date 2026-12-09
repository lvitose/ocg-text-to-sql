"""Verify that a 'full' baseline system prompt is an information superset.

Check A — property-complete: every table / column / edge / metric property in the
tier knowledge graph appears verbatim in the prompt.
Check B — superset of the released seeds: every fact in every logged agent seed of
the tier (3 iterations × 120 questions) is findable in the prompt.

usage: verify_baseline_prompt.py PROMPT_TXT KG_JSON TIER [RUNS_DIR] [RUN_GLOB]
  RUNS_DIR defaults to release_logs/legacy_logs/main_experiment_2026_05 and RUN_GLOB to the released
  main-experiment files; pass e.g. <dataset>/output/runs 'run_*_p1a_agent_ocg32_iter*.json'
  to check the prompt against the seeds of a new campaign.
"""
import sys, os, json, glob, re, collections

prompt_path, kg_path, tier = sys.argv[1], sys.argv[2], int(sys.argv[3])
logs_dir = sys.argv[4] if len(sys.argv) > 4 else 'release_logs/legacy_logs/main_experiment_2026_05'
run_glob = sys.argv[5] if len(sys.argv) > 5 else f'run_*_main_p1a_ocg{tier}_v3_iter*.json'
P = open(prompt_path, encoding='utf-8').read()
g = json.load(open(kg_path))

# ---- table sections of the prompt ------------------------------------------------
sections = {}
for m in re.finditer(r'^## (\S+)\n', P, re.M):
    sections[m.group(1)] = m.start()
names = sorted(sections, key=sections.get)
bounds = {}
for i, n in enumerate(names):
    end = sections[names[i + 1]] if i + 1 < len(names) else P.find('\n# Metrics')
    bounds[n] = (sections[n], end)

def section(t):
    b = bounds.get(t)
    return P[b[0]:b[1]] if b else ''

def col_line(t, c):
    s = section(t)
    m = re.search(r'^  - ' + re.escape(c) + r' \(.*$', s, re.M)
    return m.group(0) if m else ''

# ---- Check A ------------------------------------------------------------------------
A = collections.Counter(); missA = []
def chk(kind, ok, what):
    A[(kind, 'ok' if ok else 'MISSING')] += 1
    if not ok and len(missA) < 40:
        missA.append((kind, what))

tables = {n['name']: n for n in g['nodes'] if n['type'] == 'table'}
for t, n in tables.items():
    s = section(t)
    chk('table.section', bool(s), t)
    chk('table.description', (n.get('description') or '') in s, t)
    chk('table.grain', f"Grain: {n.get('grain','')}" in s, t)
    for pk in (n.get('primary_key') or []):
        chk('table.primary_key', pk in s.split('Columns:')[0], f'{t}.{pk}')
    if n.get('domain'):
        chk('table.domain', f"Domain: {n['domain']}" in s, t)
for n in g['nodes']:
    if n['type'] != 'column':
        continue
    t, c = n['table'], n['name']
    line = col_line(t, c)
    chk('column.line', bool(line), f'{t}.{c}')
    if not line:
        continue
    chk('column.data_type', f"({n.get('data_type','')}" in line, f'{t}.{c}')
    chk('column.description', (n.get('description') or '') in line, f'{t}.{c}')
    if n.get('is_primary_key'):
        chk('column.PK', 'PK' in line.split(':')[0], f'{t}.{c}')
    if n.get('is_foreign_key'):
        chk('column.FK_target', (n.get('fk_target') or 'FK') in line.split(':')[0], f'{t}.{c}')
    pv = n.get('popular_values') or []
    if pv:
        vals_part = line.split('| Values')[1] if '| Values' in line else ''
        # campaign policy: top 5 everywhere, complete list when fewer than 51 values are stored
        chk('column.values_top5', all(str(v) in vals_part for v in pv[:5]), f'{t}.{c}')
        if len(pv) < 51:
            chk('column.values_complete(<51 stored)', all(str(v) in vals_part for v in pv), f'{t}.{c}')
        else:
            chk('column.values_truncated(>=51 stored, by design)', True, f'{t}.{c}')
for e in g['edges']:
    if e['type'] != 'JOINS_TO':
        continue
    s, t = e['source'].replace('column:', ''), e['target'].replace('column:', '')
    st = s.split('.')[0]
    sec = section(st)
    ok_line = f"JOIN: {s} = {t} [" in sec
    chk('edge.join_line', ok_line, f'{s}={t}')
    if ok_line:
        ln = sec[sec.find(f"JOIN: {s} = {t} ["):].split('\n')[0]
        for k in ('semantic_label', 'reverse_label', 'cardinality', 'join_type', 'description'):
            if e.get(k):
                chk(f'edge.{k}', e[k] in ln, f'{s}={t}')
metrics_block = P[P.find('\n# Metrics'):]
for n in g['nodes']:
    if n['type'] != 'metric':
        continue
    nm = n['name']
    chk('metric.formula', f"[METRIC] {nm} = {n.get('calculation','')}" in metrics_block, nm)
    for k in ('description', 'filters', 'notes'):
        v = n.get(k)
        if v and str(v).strip().lower() != 'none':
            chk(f'metric.{k}', str(v) in metrics_block, nm)
    for c in (n.get('columns') or []):
        chk('metric.column', c in metrics_block, f'{nm}:{c}')

print(f'=== CHECK A: property-complete vs {kg_path}')
kinds = sorted({k for k, _ in A})
for k in kinds:
    ok, miss = A[(k, 'ok')], A[(k, 'MISSING')]
    print(f'  {k:26s} ok {ok:5d}   missing {miss:4d}')
if missA:
    print('  primeri nedostajućih:', missA[:12])

# ---- Check B: superset of logged seeds ---------------------------------------------
files = sorted(glob.glob(os.path.join(logs_dir, run_glob)))
B = collections.Counter(); missB = collections.defaultdict(list)
def chkB(kind, ok, what):
    B[(kind, 'ok' if ok else 'MISSING')] += 1
    if not ok and len(missB[kind]) < 6:
        missB[kind].append(what)

n_seeds = 0
for f in files:
    for r in json.load(open(f))['results']:
        seed = r['agent'].get('seed') or ''
        if not seed:
            continue
        n_seeds += 1
        blocks = re.split(r'\n(?==== )', seed)
        for blk in blocks:
            head = blk.split('\n', 1)[0]
            lines = blk.split('\n')[1:]
            if head.startswith('=== Database Overview'):
                for ln in lines:
                    m = re.match(r'  (\S+) \((\d+) cols, grain: (.*?)\) — (.*)$', ln)
                    if m:
                        t, _, grain, d = m.groups()
                        chkB('overview.table', bool(section(t)) and grain in section(t) and d.strip() in section(t), f'{t}: {d[:40]}')
            elif head.startswith('=== Relevant Metrics'):
                cur = None
                for ln in lines:
                    m = re.match(r'  [\d.]+  \[METRIC\] (\S+) = (.*)$', ln)
                    if m:
                        cur = m.group(1)
                        chkB('metric.formula', f"[METRIC] {cur} = {m.group(2)}" in metrics_block, cur)
                        continue
                    s = ln.strip()
                    if not cur or not s:
                        continue
                    if s.startswith('filter: '):
                        chkB('metric.filter', s[len('filter: '):] in metrics_block, f'{cur}: {s[8:60]}')
                    elif s.startswith('note: '):
                        chkB('metric.note', s[len('note: '):] in metrics_block, f'{cur}: {s[6:60]}')
                    elif s.startswith('uses: '):
                        for c in s[len('uses: '):].split(', '):
                            chkB('metric.uses', c in metrics_block, f'{cur}:{c}')
                    else:
                        chkB('metric.description', s in metrics_block, f'{cur}: {s[:60]}')
            elif head.startswith('=== Relevant Columns'):
                cur = None
                for ln in lines:
                    m = re.match(r'  [\d.]+  (\S+)\.(\S+) \(([^)]*)\) — (.*)$', ln)
                    if m:
                        t, c, flags, d = m.groups()
                        cur = (t, c)
                        line = col_line(t, c)
                        chkB('column.line', bool(line), f'{t}.{c}')
                        if line:
                            dtype = flags.split()[0]
                            chkB('column.type', f'({dtype}' in line, f'{t}.{c}')
                            chkB('column.description', d.strip() in line, f'{t}.{c}: {d[:40]}')
                            if 'PK' in flags:
                                chkB('column.PK', 'PK' in line.split(':')[0], f'{t}.{c}')
                            if 'FK→' in flags:
                                tgt = flags.split('FK→')[1].strip()
                                chkB('column.FK', tgt in line.split(':')[0], f'{t}.{c}->{tgt}')
                        continue
                    s = ln.strip()
                    if cur and s.startswith('values: '):
                        line = col_line(*cur)
                        for v in s[len('values: '):].split(', '):
                            chkB('column.value', v in line, f'{cur[0]}.{cur[1]}={v}')
            elif head.startswith('=== Value Matches'):
                for ln in lines:
                    m = re.match(r'  "(.*)" → (\S+)\.(\S+) — (.*)$', ln)
                    if m:
                        v, t, c, _ = m.groups()
                        line = col_line(t, c)
                        chkB('value_match', bool(line) and v in line, f'{t}.{c}="{v}"')
            elif head.startswith('=== Exact Column Names'):
                for ln in lines:
                    m = re.match(r'  (\S+): (.*)$', ln)
                    if m:
                        t, cols = m.groups()
                        for c in cols.split(', '):
                            chkB('exact_column', bool(col_line(t, c.strip())), f'{t}.{c}')

print(f'\n=== CHECK B: superset of {n_seeds} logged seeds (OCG-{tier}, 3 iters)')
for k in sorted({k for k, _ in B}):
    ok, miss = B[(k, 'ok')], B[(k, 'MISSING')]
    print(f'  {k:22s} ok {ok:6d}   missing {miss:5d}' + (f'   e.g. {missB[k][:3]}' if miss else ''))
