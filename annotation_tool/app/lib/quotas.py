"""Per-annotator tier quotas (12 / 11 / 7 = 30) and progress helpers."""

from typing import Any


# Mandatory split per annotator
QUOTA_PER_TIER: dict[int, int] = {14: 12, 24: 11, 32: 7}
QUOTA_TOTAL: int = sum(QUOTA_PER_TIER.values())   # 30


# Difficulty quota per annotator (rough — annotator can deviate slightly)
QUOTA_PER_DIFFICULTY: dict[str, int] = {'easy': 5, 'hard': 15, 'very_hard': 10}


def tier_progress(questions: list[dict[str, Any]]) -> dict[int, int]:
    """How many questions does the annotator have in each tier?"""
    by_tier = {14: 0, 24: 0, 32: 0}
    for q in questions:
        t = q.get('min_schema_size', 14)
        if t in by_tier:
            by_tier[t] += 1
    return by_tier


def difficulty_progress(questions: list[dict[str, Any]]) -> dict[str, int]:
    by_diff = {'easy': 0, 'hard': 0, 'very_hard': 0}
    for q in questions:
        d = q.get('difficulty', 'hard')
        if d in by_diff:
            by_diff[d] += 1
    return by_diff


def quota_status(questions: list[dict[str, Any]]) -> dict[str, Any]:
    """Composite status for the dashboard sidebar."""
    tp = tier_progress(questions)
    dp = difficulty_progress(questions)
    total = sum(tp.values())
    return {
        'total': total,
        'total_target': QUOTA_TOTAL,
        'tier': {
            t: {
                'done': tp[t],
                'target': QUOTA_PER_TIER[t],
                'remaining': max(0, QUOTA_PER_TIER[t] - tp[t]),
                'pct': int(100 * tp[t] / max(1, QUOTA_PER_TIER[t])),
            }
            for t in (14, 24, 32)
        },
        'difficulty': {
            d: {'done': dp[d], 'target': QUOTA_PER_DIFFICULTY[d]}
            for d in ('easy', 'hard', 'very_hard')
        },
    }
