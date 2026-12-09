"""Derived numbers for dke_draft_v4 from the September campaign run files."""
import json, glob, os, re, statistics as st, sys
from collections import Counter, defaultdict
from math import comb
# Inputs. Run logs: $OCG_RUNS_DIR, else the runs/ folder beside this script's folder (the layout of the released logs),
# else <dataset>/output/runs. Benchmark file: $OCG_QUESTIONS_FILE, else config/ocg120_benchmark.yaml of the repository
# or of the dataset directory ($OCG_DATASET_DIR).
HERE=os.path.dirname(os.path.abspath(__file__))
DATASET=os.environ.get('OCG_DATASET_DIR') or os.path.expanduser('~/ocg-paper-rerun')
def _first(*paths): return next((p for p in paths if p and os.path.exists(p)), paths[-1])
R=os.path.join(_first(os.environ.get('OCG_RUNS_DIR'), os.path.join(HERE,'..','runs'), os.path.join(DATASET,'output','runs')), '')
QUESTIONS=_first(os.environ.get('OCG_QUESTIONS_FILE'), os.path.join(HERE,'..','..','..','..','config','ocg120_benchmark.yaml'), os.path.join(DATASET,'config','ocg120_benchmark.yaml'))
OUT=sys.argv[1] if len(sys.argv)>1 else '/tmp/paper_numbers_v4.json'
LABEL=re.compile(r'(p1a|p1c|p2)_(agent|agentv4|bfull|blegacy|noseed)_ocg(\d+)(?:_sch14)?_iter(\d)')
runs=defaultdict(list)
for f in sorted(glob.glob(R+'run_*.json')):
    if 'smoke' in f: continue
    d=json.load(open(f)); m=LABEL.search(d['label'])
    if d['label'].startswith('xval'): continue   # cross-family runs are aggregated separately
    runs[(m.group(1),m.group(2),int(m.group(3)))].append((int(m.group(4)),d))
for k in runs: runs[k].sort()
# comparison systems present in the run directory (the released logs hold the agent, the full-schema baseline and the no-seed arm)
OTHERS=[s for s in ('bfull','blegacy','agentv4') if any(k[1]==s for k in runs)]
def mode(d): return 'baseline' if 'baseline' in d['modes'] else 'agent'
SUPERSET_PREFIX='All expected rows found (generated has'   # comparator rule set v1 superset-rows verdict; not accepted in v1.1
superset_excluded=[]
def passed(rec):
    ok=bool(rec['pass'])
    if ok and str(rec.get('detail') or '').startswith(SUPERSET_PREFIX): return False
    return ok
def split(r,k):
    s=r[k].get('tokens_split') or {}
    dec=s.get('decomposer') or {}
    own=s.get('total', r[k]['tokens']); dtot=dec.get('total',0)
    inp=s.get('prompt',0)+dec.get('prompt',0)
    gen=s.get('output',0)+s.get('unattributed',0)+dec.get('output',0)+dec.get('unattributed',0)
    return dict(own=own, decomp=dtot, all=own+dtot, prompt=s.get('prompt',0), output=s.get('output',0),
                thinking=s.get('unattributed',0), dec_prompt=dec.get('prompt',0), dec_output=dec.get('output',0),
                dec_thinking=dec.get('unattributed',0), input=inp, gen=gen)
def mean(x): return sum(x)/len(x) if x else 0.0
out={'cells':{}, 'difficulty':{}, 'tools':{}, 'seed_chars':{}, 'empties':{}, 'mcnemar_seed_vs_noseed':{}, 'counts':{}}
neval=0; nruns=0; neval_nov4=0
for (part,sysn,tier),lst in sorted(runs.items()):
    k=mode(lst[0][1]); key=f'{part}/{sysn}/OCG-{tier}'
    ex=[]; per_iter=[]; toks=[]; passes_by_q=defaultdict(list); tools=Counter(); nq=None; rounds=[]; times=[]
    seedlens=[]; empties=0; attempts=[]; llm_calls=[]
    for it,d in lst:
        res=d['results']; nq=len(res); nruns+=1; neval+=nq
        if sysn!='agentv4': neval_nov4+=nq
        for r in res:
            if r[k]['pass'] and not passed(r[k]): superset_excluded.append(dict(label=d['label'], id=r['id']))
        per_iter.append(100*sum(1 for r in res if passed(r[k]))/nq)
        for r in res:
            passes_by_q[r['id']].append(passed(r[k])); toks.append(split(r,k)); times.append(r[k]['time']); llm_calls.append((r[k].get('tokens_split') or {}).get('calls', 0))
            if k=='agent':
                tl=r[k].get('tool_log') or []
                for c in tl:
                    n=c.get('name','')
                    if n=='_all_retries_failed': empties+=1
                    if not n.startswith('_'): tools[n]+=1
                rounds.append(r[k].get('rounds',0))
                if r[k].get('seed'): seedlens.append(len(r[k]['seed']))
            else:
                if not (r[k].get('sql') or '').strip(): empties+=1
                attempts.append(len(r[k].get('retry_log') or [1]))
    n_it=len(lst)
    agg={f: mean([t[f] for t in toks]) for f in toks[0]}
    maj=100*sum(1 for q,v in passes_by_q.items() if sum(v)>n_it/2)/nq
    out['cells'][key]=dict(part=part, system=sysn, tier=tier, n=nq, iters=n_it, ex_iters=[round(x,1) for x in per_iter],
        ex_mean=round(mean(per_iter),1), ex_mean_raw=mean(per_iter), ex_sd=round(st.pstdev(per_iter),1) if n_it>1 else 0.0, ex_sd_sample=round(st.stdev(per_iter),1) if n_it>1 else 0.0,
        ex_majority=round(maj,1), tokens=agg, time_s=round(mean(times),1),
        rounds=round(mean(rounds),2) if rounds else None, tool_calls_per_q=round(sum(tools.values())/(nq*n_it),2) if k=='agent' else None,
        seed_chars_mean=round(mean(seedlens)) if seedlens else None, empties=empties, evals=nq*n_it, llm_calls_per_q=round(mean(llm_calls),2),
        baseline_attempts=round(mean(attempts),3) if attempts else None)
    if k=='agent': out['tools'][key]={t:round(c/(nq*n_it),3) for t,c in tools.most_common()}
    # per-difficulty (p1a only)
    if part=='p1a':
        dd=defaultdict(lambda: dict(n=0,p=0,tok=[]))
        for it,d in lst:
            for r in d['results']:
                e=dd[r['difficulty']]; e['n']+=1; e['p']+=int(passed(r[k])); s=split(r,k); e['tok'].append(s['all'])
        out['difficulty'][key]={dif:dict(n=e['n']//n_it, ex=round(100*e['p']/e['n'],1), ex_raw=100*e['p']/e['n'], tokens_all=round(mean(e['tok']))) for dif,e in dd.items()}
    out['cells'][key]['passes_by_q']={str(q):v for q,v in passes_by_q.items()}
# McNemar majority vote helpers
def mcnemar(a,b):
    ids=sorted(set(a)&set(b)); bb=cc=0
    for q in ids:
        pa=sum(a[q])>len(a[q])/2; pb=sum(b[q])>len(b[q])/2
        if pa and not pb: bb+=1
        if pb and not pa: cc+=1
    n=bb+cc
    if n==0: p=1.0
    else:
        kk=min(bb,cc); p=min(1.0, 2*sum(comb(n,i) for i in range(kk+1))/2**n)
    return dict(n=len(ids), b=bb, c=cc, p=round(p,3), p_raw=p)
def pq(key): return dict(out["cells"][key]["passes_by_q"])
for tier in (14,24,32):
    a=pq(f'p1a/agent/OCG-{tier}')
    out['mcnemar_seed_vs_noseed'][f'OCG-{tier}']=mcnemar(a, pq(f'p2/noseed/OCG-{tier}'))
out['mcnemar_p1a']={}
for tier in (14,24,32):
    a=pq(f'p1a/agent/OCG-{tier}')
    for other in OTHERS:
        out['mcnemar_p1a'][f'OCG-{tier}/agent_vs_{other}']=mcnemar(a, pq(f'p1a/{other}/OCG-{tier}'))
out['mcnemar_p1c']={}
for tier in (24,32):
    a=pq(f'p1c/agent/OCG-{tier}')
    for other in OTHERS:
        out['mcnemar_p1c'][f'OCG-{tier}/agent_vs_{other}']=mcnemar(a, pq(f'p1c/{other}/OCG-{tier}'))
# Holm over the three tiers for agent vs full and agent vs legacy
def holm(ps):
    idx=sorted(range(len(ps)), key=lambda i: ps[i]); adj=[0]*len(ps); running=0
    for rank,i in enumerate(idx):
        val=min(1.0, ps[i]*(len(ps)-rank)); running=max(running,val); adj[i]=round(running,3)
    return adj
for other in OTHERS:
    ps=[out['mcnemar_p1a'][f'OCG-{t}/agent_vs_{other}']['p_raw'] for t in (14,24,32)]
    out['mcnemar_p1a'][f'holm_agent_vs_{other}']=dict(zip(['OCG-14','OCG-24','OCG-32'],holm(ps)))
ps=[out['mcnemar_seed_vs_noseed'][f'OCG-{t}']['p_raw'] for t in (14,24,32)]
out['mcnemar_seed_vs_noseed']['holm']=dict(zip(['OCG-14','OCG-24','OCG-32'],holm(ps)))
# paired percentile-bootstrap 95 % CIs of the accuracy difference (per-question mean pass rate over iterations), 10 000 resamples
import random
def boot_ci(a,b,seed=1,B=10000):
    ids=sorted(set(a)&set(b)); diffs=[mean(a[q])-mean(b[q]) for q in ids]; rnd=random.Random(seed)
    boots=sorted(100*mean(rnd.choices(diffs,k=len(diffs))) for _ in range(B))
    return dict(n=len(ids), diff=round(100*mean(diffs),1), lo=round(boots[int(0.025*B)],1), hi=round(boots[int(0.975*B)-1],1))
out['ci_p1a']={}; out['ci_seed_vs_noseed']={}
for tier in (14,24,32):
    a=pq(f'p1a/agent/OCG-{tier}')
    out['ci_p1a'][f'OCG-{tier}/agent_vs_bfull']=boot_ci(a, pq(f'p1a/bfull/OCG-{tier}'))
    out['ci_seed_vs_noseed'][f'OCG-{tier}']=boot_ci(a, pq(f'p2/noseed/OCG-{tier}'))
out['superset_rows_excluded']=superset_excluded
# strip passes_by_q from output (bulky) but keep a compact per-question pass matrix for figures
matrix={}
for key,c in out['cells'].items():
    matrix[key]={q:sum(v) for q,v in c.pop('passes_by_q').items()}
out['pass_counts_by_q']=matrix
out['counts']=dict(runs=nruns, evals=neval, evals_without_v4=neval_nov4)
# ratios at each tier (p1a)
out['ratios']={}
for tier in (14,24,32):
    a=out['cells'][f'p1a/agent/OCG-{tier}']['tokens']; f=out['cells'][f'p1a/bfull/OCG-{tier}']['tokens']; l=out['cells'].get(f'p1a/blegacy/OCG-{tier}',{}).get('tokens'); ns=out['cells'][f'p2/noseed/OCG-{tier}']['tokens']
    rt=dict(agent_all_over_full=round(a['all']/f['all'],3), agent_own_over_full=round(a['own']/f['all'],3))
    if l: rt['agent_all_over_legacy']=round(a['all']/l['all'],3)
    rt.update(noseed_minus_agent_all=round(ns['all']-a['all']), noseed_over_agent_all=round(ns['all']/a['all'],3))
    out['ratios'][f'OCG-{tier}']=rt
def g(part,sysn,f='all'):
    ts=[out['cells'].get(f'{part}/{sysn}/OCG-{t}',out['cells'].get(f'p1a/{sysn}/OCG-14'))['tokens'][f] for t in (14,24,32)]
    return ts
out['growth']={}
for sysn in ['agent']+OTHERS:
    p1a=[out['cells'][f'p1a/{sysn}/OCG-{t}']['tokens']['all'] for t in (14,24,32)]
    p1c=[out['cells'][f'p1a/{sysn}/OCG-14']['tokens']['all']]+[out['cells'][f'p1c/{sysn}/OCG-{t}']['tokens']['all'] for t in (24,32)]
    out['growth'][sysn]=dict(p1a_all=[round(x) for x in p1a], p1a_growth=round(p1a[2]/p1a[0],3), p1c_all=[round(x) for x in p1c], p1c_growth=round(p1c[2]/p1c[0],3),
                             p1c_per_table=round((p1c[2]-p1c[0])/18), p1c_ex=[out['cells'][f'p1a/{sysn}/OCG-14']['ex_mean']]+[out['cells'][f'p1c/{sysn}/OCG-{t}']['ex_mean'] for t in (24,32)])
json.dump(out, open(OUT,'w'), indent=1)
# readable summary
print(f"runs={nruns} evals={neval} evals_without_v4={neval_nov4}")
print("\n== cells (tokens all-in = agent calls + decomposer):")
print(f"{'cell':34} {'EX':>6} {'sd':>4} {'maj':>5} {'own':>7} {'dec':>6} {'ALL':>7} {'prompt':>7} {'out':>5} {'think':>6} {'s/q':>5} {'tools':>5} {'empt':>4}")
for key,c in out['cells'].items():
    t=c['tokens']
    print(f"{key:34} {c['ex_mean']:6.1f} {c['ex_sd']:4.1f} {c['ex_majority']:5.1f} {t['own']:7.0f} {t['decomp']:6.0f} {t['all']:7.0f} {t['prompt']:7.0f} {t['output']:5.0f} {t['thinking']+t['dec_thinking']:6.0f} {c['time_s']:5.1f} {str(c['tool_calls_per_q'] or ''):>5} {c['empties']:4d}")
print("\n== ratios:"); [print(' ',k,v) for k,v in out['ratios'].items()]
print("\n== growth:"); [print(' ',k,v) for k,v in out['growth'].items()]
print("\n== difficulty (p1a):")
for key,v in out['difficulty'].items(): print(' ',key, {d:(x['n'],x['ex'],x['tokens_all']) for d,x in sorted(v.items())})
print("\n== tools per question:")
for key,v in out['tools'].items(): print(' ',key, v)
print("\n== McNemar p1a:"); [print(' ',k,v) for k,v in out['mcnemar_p1a'].items()]
print("== McNemar p1c:"); [print(' ',k,v) for k,v in out['mcnemar_p1c'].items()]
print("== McNemar seed vs noseed:"); [print(' ',k,v) for k,v in out['mcnemar_seed_vs_noseed'].items()]
print("\n== seed chars:", {k:c['seed_chars_mean'] for k,c in out['cells'].items() if c['seed_chars_mean']})

# ---- extensions: per-author gaps and EX split by min_schema_size within the p1a pools ----
import yaml
qs=yaml.safe_load(open(QUESTIONS))
qs=qs['questions'] if isinstance(qs,dict) else qs
minsz={q['id']:q['min_schema_size'] for q in qs}; author={q['id']:q['id'].split('.')[0] for q in qs}
ordered={q['id']:bool(q.get('ordered')) for q in qs}
out['by_author']={}; out['by_min_schema']={}
for (part,sysn,tier),lst in sorted(runs.items()):
    if part!='p1a': continue
    k=mode(lst[0][1]); key=f'p1a/{sysn}/OCG-{tier}'
    ba=defaultdict(lambda:[0,0]); bm=defaultdict(lambda:[0,0])
    for it,d in lst:
        for r in d['results']:
            p=int(passed(r[k])); ba[author[r['id']]][0]+=p; ba[author[r['id']]][1]+=1
            bm[minsz[r['id']]][0]+=p; bm[minsz[r['id']]][1]+=1
    out['by_author'][key]={a:dict(n=v[1]//len(lst), ex=round(100*v[0]/v[1],1), ex_raw=100*v[0]/v[1]) for a,v in sorted(ba.items())}
    out['by_min_schema'][key]={str(m):dict(n=v[1]//len(lst), ex=round(100*v[0]/v[1],1), ex_raw=100*v[0]/v[1]) for m,v in sorted(bm.items())}
out['ordered_questions']=sum(ordered.values())

# ---- seed-effect extras for §6.2: Holm-type simultaneous intervals, error reduction, iteration ranges, pooled estimate
def _boots(diffs, seed=1, B=10000):
    rnd=random.Random(seed); return sorted(100*mean(rnd.choices(diffs,k=len(diffs))) for _ in range(B))
_se={}; _pooled=[]; _B=_C=0
for tier in (14,24,32):
    cs, cn = out['cells'][f'p1a/agent/OCG-{tier}'], out['cells'][f'p2/noseed/OCG-{tier}']; assert cs['iters']==cn['iters']==3
    a=out['pass_counts_by_q'][f'p1a/agent/OCG-{tier}']; b=out['pass_counts_by_q'][f'p2/noseed/OCG-{tier}']; ids=sorted(set(a)&set(b)); diffs=[(a[q]-b[q])/cs['iters'] for q in ids]; _pooled+=diffs
    bs=_boots(diffs); n_b=len(bs)
    mc=out['mcnemar_seed_vs_noseed'][f'OCG-{tier}']; _B+=mc['b']; _C+=mc['c']
    _se[f'OCG-{tier}']=dict(sim_level=98.33, sim_lo=round(bs[int(0.008333*n_b)],1), sim_hi=round(bs[int(0.991667*n_b)-1],1),
        err_noseed=round(100-cn['ex_mean_raw'],1), err_seed=round(100-cs['ex_mean_raw'],1), err_red_pct=round(100*(1-(100-cs['ex_mean_raw'])/(100-cn['ex_mean_raw']))),
        iters_seed=cs['ex_iters'], iters_noseed=cn['ex_iters'], iters_disjoint=min(cs['ex_iters'])>max(cn['ex_iters']), discordant=mc['b']+mc['c'])
_bp=_boots(_pooled); _nb=len(_bp)
_se['pooled']=dict(n_pairs=len(_pooled), diff=round(100*mean(_pooled),1), lo95=round(_bp[int(0.025*_nb)],1), hi95=round(_bp[int(0.975*_nb)-1],1),
    lo99=round(_bp[int(0.005*_nb)],1), hi99=round(_bp[int(0.995*_nb)-1],1), b=_B, c=_C)
out['seed_effect_extras']=_se
print("\nseed-effect extras:", json.dumps(_se))
json.dump(out, open(OUT,'w'), indent=1)
print("\n== EX by author (p1a):")
for key,v in out['by_author'].items(): print(' ',key, {a:(x['n'],x['ex']) for a,x in v.items()})
print("\n== EX by min_schema_size within pool (p1a):")
for key,v in out['by_min_schema'].items(): print(' ',key, {m:(x['n'],x['ex']) for m,x in v.items()})
print("\nordered questions:", out['ordered_questions'])
