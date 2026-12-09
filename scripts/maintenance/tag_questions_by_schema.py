"""
Tag every question in config/eval_questions.yaml with `min_schema_size`.

Logic:
  - Detect which tables appear in expected_sql (substring match, case-insensitive).
  - If all referenced tables \u2286 SCHEMA_TABLES[14] -> min_schema_size = 14
  - Else if all \u2286 SCHEMA_TABLES[24] -> 24
  - Else -> 32

Writes the tag back into the YAML file in-place, preserving question order.
"""

import os
import sys
import yaml
from collections import Counter

# File lives at scripts/maintenance/ — repo root is two levels up.
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _REPO_ROOT)

from rag.constants import SCHEMA_TABLES


YAML_PATH = os.path.join(_REPO_ROOT, "config", "eval_questions.yaml")


def detect_min_size(sql_list):
    joined = ' '.join(sql_list).lower()
    s14 = set(SCHEMA_TABLES[14])
    s24 = set(SCHEMA_TABLES[24])
    s32 = set(SCHEMA_TABLES[32])

    used = set()
    for t in s32:
        # Use word-boundary-ish check: table name must be a whole token
        # Simple substring is good enough since all our table names are unique
        # (g_orders, product_reviews, etc. are distinctive)
        if t.lower() in joined:
            used.add(t)

    if not used:
        # Fallback: keep at 32 if detection fails
        return 32, used
    if used.issubset(s14):
        return 14, used
    if used.issubset(s24):
        return 24, used
    return 32, used


def main():
    with open(YAML_PATH) as f:
        data = yaml.safe_load(f)

    counts = Counter()
    changed = 0
    new_questions = []
    for q in data["questions"]:
        size, used_tables = detect_min_size(q.get("expected_sql", []))
        prev = q.get("min_schema_size")
        q["min_schema_size"] = size
        counts[size] += 1
        if prev != size:
            changed += 1
        new_questions.append(q)

    data["questions"] = new_questions

    # Preserve formatting: use explicit start, block style, no sort
    with open(YAML_PATH, "w") as f:
        yaml.dump(data, f, sort_keys=False, default_flow_style=False, allow_unicode=True, width=10000)

    print(f"Tagged {len(data['questions'])} questions with min_schema_size.")
    print(f"  changed/added tag on: {changed}")
    print(f"  distribution:")
    for sz in (14, 24, 32):
        print(f"    min_schema_size={sz}: {counts[sz]}")
    print(f"  cumulative counts (questions answerable at each size):")
    print(f"    @ OCG-14: {counts[14]}")
    print(f"    @ OCG-24: {counts[14] + counts[24]}")
    print(f"    @ OCG-32: {counts[14] + counts[24] + counts[32]}")


if __name__ == "__main__":
    sys.exit(main())
