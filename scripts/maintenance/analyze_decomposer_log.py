"""Summarize decomposer success/fail rates from output/decomposer_log.jsonl.

Each line is one decomposition event with fields:
  ts, version, outcome, attempts, n_concepts, optionally error_type/msg.

Usage:
    python scripts/maintenance/analyze_decomposer_log.py
    python scripts/maintenance/analyze_decomposer_log.py --since "2026-04-29"
"""

import argparse
import datetime as dt
import json
import os
import sys
from collections import Counter, defaultdict

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOG_PATH = os.path.join(_REPO_ROOT, "output", "decomposer_log.jsonl")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--since", type=str, default=None,
                   help="Only count events after this timestamp (YYYY-MM-DD or YYYY-MM-DDTHH:MM)")
    args = p.parse_args()

    if not os.path.exists(LOG_PATH):
        print(f"No log at {LOG_PATH}")
        sys.exit(1)

    cutoff_ts = None
    if args.since:
        try:
            cutoff_ts = dt.datetime.fromisoformat(args.since).timestamp()
        except ValueError:
            cutoff_ts = dt.datetime.strptime(args.since, "%Y-%m-%d").timestamp()

    by_outcome = Counter()
    by_outcome_attempts = defaultdict(list)
    error_types = Counter()
    n_concepts_dist = Counter()
    earliest = latest = None
    total = 0

    with open(LOG_PATH) as f:
        for line in f:
            try:
                e = json.loads(line)
            except Exception:
                continue
            ts = e.get("ts")
            if cutoff_ts and ts and ts < cutoff_ts:
                continue
            total += 1
            outcome = e.get("outcome", "unknown")
            by_outcome[outcome] += 1
            by_outcome_attempts[outcome].append(e.get("attempts", 0))
            if "error_type" in e:
                error_types[e["error_type"]] += 1
            n_concepts_dist[e.get("n_concepts", 0)] += 1
            if ts:
                earliest = ts if earliest is None else min(earliest, ts)
                latest = ts if latest is None else max(latest, ts)

    if total == 0:
        print("No events match the filter.")
        return

    print(f"Decomposer log analysis ({total:,} events)")
    if earliest and latest:
        e = dt.datetime.fromtimestamp(earliest).strftime("%Y-%m-%d %H:%M:%S")
        l = dt.datetime.fromtimestamp(latest).strftime("%Y-%m-%d %H:%M:%S")
        print(f"  Span: {e} → {l}")
    print()
    print(f"{'Outcome':<25} {'Count':>8} {'Pct':>7} {'Avg attempts':>12}")
    print("-" * 60)
    for outcome, n in sorted(by_outcome.items(), key=lambda x: -x[1]):
        pct = n / total * 100
        attempts = by_outcome_attempts[outcome]
        avg_a = sum(attempts) / len(attempts) if attempts else 0
        print(f"  {outcome:<23} {n:>8,} {pct:>6.1f}% {avg_a:>12.2f}")

    success_n = by_outcome.get("success", 0)
    print(f"\nSuccess rate: {success_n / total * 100:.1f}% ({success_n:,}/{total:,})")
    fail_n = total - success_n
    print(f"Fail rate:    {fail_n / total * 100:.1f}% ({fail_n:,}/{total:,})")

    if error_types:
        print(f"\nError types in failed calls:")
        for err, n in sorted(error_types.items(), key=lambda x: -x[1]):
            print(f"  {err:<30} {n:>6,}")

    if n_concepts_dist and success_n > 0:
        print(f"\nConcepts per successful call:")
        for n_c in sorted(n_concepts_dist):
            count = n_concepts_dist[n_c]
            print(f"  {n_c} concept(s): {count:>6,}")


if __name__ == "__main__":
    main()
