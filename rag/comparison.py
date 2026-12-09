"""Execution-based SQL result comparison with flexible matching.

Compares query results using:
- Numeric tolerance (1%)
- Order-agnostic row matching
- Percentage vs ratio equivalence (31.25 ~ 0.3125)
- Sign difference handling
- Semantic string equivalences
"""

import math
import datetime
import re

from rag.constants import NUMERIC_TOLERANCE, PCT_TOLERANCE

# Semantic value equivalences for business terms
EQUIVALENCES = [
    {'one_time', 'one-time', 'one-time customer', 'one_time_customer', 'non-repeat'},
    {'repeat', 'repeat customer', 'repeat_customer', 'returning'},
    {'with voucher', 'has voucher', 'voucher used', 'with_voucher'},
    {'without voucher', 'no voucher', 'without_voucher'},
    {'registered', 'registered customer'},
    {'guest', 'guest customer'},
    {'wh-zurich', 'zurich central warehouse'},
    {'wh-bern', 'bern distribution center'},
    {'wh-basel', 'basel logistics hub'},
]


def _values_match(val1, val2) -> bool:
    """Compare two values with numeric tolerance + careful string equivalence.

    Type-strict: if exactly one side is a label (non-numeric string) and the
    other is a number, do NOT silently coerce — that hides bugs where the
    agent returns a number for a label column or vice versa. Numeric coercion
    is only attempted when BOTH sides look numeric.
    """
    if val1 is None and val2 is None:
        return True
    if val1 is None or val2 is None:
        return False

    # Date/datetime: compare via ISO string to avoid month-only collapse
    if isinstance(val1, (datetime.date, datetime.datetime)) or isinstance(val2, (datetime.date, datetime.datetime)):
        s1 = _to_iso(val1)
        s2 = _to_iso(val2)
        return s1 == s2

    # Numeric path — only when BOTH sides actually look numeric
    if _looks_numeric(val1) and _looks_numeric(val2):
        try:
            n1 = float(val1)
            n2 = float(val2)
        except (ValueError, TypeError):
            n1 = n2 = None
        if n1 is not None:
            if math.isnan(n1) and math.isnan(n2):
                return True
            if math.isnan(n1) or math.isnan(n2):
                return False
            if n2 == 0:
                return abs(n1) < NUMERIC_TOLERANCE
            # Direct relative difference
            if abs(n1 - n2) / abs(n2) <= NUMERIC_TOLERANCE:
                return True
            # Sign difference (agent missed an ABS, etc.)
            if abs(n1) > NUMERIC_TOLERANCE and abs(n2) > NUMERIC_TOLERANCE:
                if abs(abs(n1) - abs(n2)) / abs(n2) <= NUMERIC_TOLERANCE:
                    return True
            # Percentage vs ratio (31.25 ↔ 0.3125)
            if n1 != 0 and n2 != 0:
                if abs(n1 - n2 * 100) / abs(n1) <= PCT_TOLERANCE:
                    return True
                if abs(n2 - n1 * 100) / abs(n2) <= PCT_TOLERANCE:
                    return True
            return False

    # If only one side is numeric, types disagree — don't coerce
    if _looks_numeric(val1) != _looks_numeric(val2):
        return False

    # String comparison (case insensitive)
    s1 = str(val1).strip().lower()
    s2 = str(val2).strip().lower()
    if s1 == s2:
        return True

    # Date-like normalization: treat 'YYYY-MM-DD' and 'YYYY-MM-DD 00:00:00'
    # as the same value. Also strips microseconds and timezone suffix.
    d1 = _normalize_date_string(s1)
    d2 = _normalize_date_string(s2)
    if d1 is not None and d2 is not None and d1 == d2:
        return True

    # Normalize: collapse `_`, `-`, repeated whitespace
    s1_norm = re.sub(r'[\s_\-]+', ' ', s1).strip()
    s2_norm = re.sub(r'[\s_\-]+', ' ', s2).strip()
    if s1_norm == s2_norm:
        return True

    # Permissive substring match — but ONLY when the longer side is at most
    # 1.5× the shorter, to avoid "win" matching "winner" or "returning" matching
    # "returning customer with high LTV".
    if len(s1_norm) >= 4 and len(s2_norm) >= 4:
        shorter, longer = sorted((s1_norm, s2_norm), key=len)
        if len(longer) <= int(len(shorter) * 1.5) and shorter in longer:
            return True

    # Semantic equivalences (curated whitelist)
    for group in EQUIVALENCES:
        if s1 in group and s2 in group:
            return True
        if s1_norm in group and s2_norm in group:
            return True

    return False


def _to_iso(v) -> str:
    """Format a date/datetime/string-date as a comparable ISO string.

    Datetimes whose time component is exactly midnight are formatted as a
    plain date so that 'CAST AS DATE' results on one side and 'DATE_TRUNC'
    results on the other do not fail the equality check on what is the same
    calendar point.
    """
    if isinstance(v, datetime.datetime):
        if v.hour == 0 and v.minute == 0 and v.second == 0 and v.microsecond == 0:
            return v.strftime('%Y-%m-%d')
        return v.strftime('%Y-%m-%d %H:%M:%S')
    if isinstance(v, datetime.date):
        return v.strftime('%Y-%m-%d')
    return str(v).strip()


# Date-like string detector: 'YYYY-MM-DD' optionally followed by ' HH:MM:SS'
# (and optional fractional seconds / 'Z' / +HH:MM TZ suffix). Case-insensitive
# on the 'T' separator and 'Z' suffix so it matches both DuckDB-style and
# ISO-style strings before / after the lowercase pass in _values_match.
_DATE_STR_RE = re.compile(
    r'^(\d{4}-\d{2}-\d{2})(?:[ tT](\d{2}:\d{2}:\d{2})(?:\.\d+)?(?:[zZ]|[+-]\d{2}:?\d{2})?)?\s*$'
)


def _normalize_date_string(s: str) -> str | None:
    """If s looks like a date or date+time, return a canonical comparable form:
       — 'YYYY-MM-DD' when the time component is missing OR is exactly midnight
       — 'YYYY-MM-DD HH:MM:SS' otherwise (microseconds and TZ stripped).
    Returns None if s does not look date-like.
    """
    m = _DATE_STR_RE.match(s)
    if not m:
        return None
    date_part, time_part = m.group(1), m.group(2)
    if time_part is None or time_part == '00:00:00':
        return date_part
    return f'{date_part} {time_part}'


# Pattern to detect "this string is really a number we want to compare numerically"
# (digits with optional sign, decimal point, leading/trailing spaces).
# Anything with letters or labels stays a string.
_NUMERIC_STR_RE = re.compile(r'^\s*-?\d+(?:\.\d+)?\s*$')


def _looks_numeric(v) -> bool:
    """True iff v is a real number or a numeric-only string (e.g. '5', '-3.14').
    Returns False for label-like strings even if they parse as float (e.g. '5 stars').
    """
    if isinstance(v, bool):
        return False
    if isinstance(v, (int, float)):
        return True
    if v is None:
        return False
    if isinstance(v, str):
        return bool(_NUMERIC_STR_RE.match(v))
    return False


def _extract_numerics(row: tuple) -> list[float]:
    """Extract all numeric values from a tuple, sorted.
    Dates are intentionally NOT extracted as numerics — they go through the
    string side as ISO-format text so a full-date comparison can happen.
    """
    nums = []
    for v in row:
        if isinstance(v, (datetime.date, datetime.datetime)):
            continue  # handled in _extract_strings as ISO text
        if _looks_numeric(v):
            try:
                nums.append(float(v))
            except (ValueError, TypeError):
                pass
    return sorted(nums)


def _extract_strings(row: tuple) -> list[str]:
    """Extract all non-numeric values from a tuple, lowercased.
    Dates and timestamps are formatted as ISO text (full precision) so that
    full-date comparison happens — not just month extraction. Midnight-only
    timestamps are emitted as plain dates so they line up with `CAST AS DATE`
    results on the other side.
    """
    strs = []
    for v in row:
        if v is None:
            continue
        # Dates → ISO date / datetime string for full-precision compare
        if isinstance(v, datetime.datetime):
            if v.hour == 0 and v.minute == 0 and v.second == 0 and v.microsecond == 0:
                strs.append(v.strftime('%Y-%m-%d').strip().lower())
            else:
                strs.append(v.strftime('%Y-%m-%d %H:%M:%S').strip().lower())
            continue
        if isinstance(v, datetime.date):
            strs.append(v.strftime('%Y-%m-%d').strip().lower())
            continue
        # Skip values that are clearly numeric — they belong on the numeric side
        if _looks_numeric(v):
            continue
        s = str(v).strip()
        if not s:
            continue
        # Date-like strings: normalize so 'YYYY-MM-DD 00:00:00' and 'YYYY-MM-DD'
        # collapse to the same canonical form before set-style row matching.
        d = _normalize_date_string(s.lower())
        if d is not None:
            strs.append(d)
            continue
        strs.append(s.lower())
    return strs


def _all_expected_values_found(exp_nums: list, exp_strs: list,
                                gen_nums: list, gen_strs: list) -> bool:
    """Check if all expected values exist in generated (superset OK)."""
    # Check strings (exact first, then semantic equivalence)
    gen_strs_remaining = list(gen_strs)
    for es in exp_strs:
        found = False
        for i, gs in enumerate(gen_strs_remaining):
            if es == gs:
                gen_strs_remaining.pop(i)
                found = True
                break
        if not found:
            for i, gs in enumerate(gen_strs_remaining):
                if _values_match(es, gs):
                    gen_strs_remaining.pop(i)
                    found = True
                    break
        if not found:
            return False

    # Check numerics
    gen_nums_remaining = list(gen_nums)
    for en in exp_nums:
        found = False
        for i, gn in enumerate(gen_nums_remaining):
            if math.isnan(en) and math.isnan(gn):
                gen_nums_remaining.pop(i)
                found = True
                break
            if math.isnan(en) or math.isnan(gn):
                continue
            if gn == 0 and en == 0:
                gen_nums_remaining.pop(i)
                found = True
                break
            if gn == 0:
                continue
            if abs(en - gn) / abs(gn) <= NUMERIC_TOLERANCE:
                gen_nums_remaining.pop(i)
                found = True
                break
            if abs(en) > NUMERIC_TOLERANCE and abs(gn) > NUMERIC_TOLERANCE:
                if abs(abs(en) - abs(gn)) / abs(gn) <= NUMERIC_TOLERANCE:
                    gen_nums_remaining.pop(i)
                    found = True
                    break
            if en != 0 and gn != 0:
                if abs(en - gn * 100) / abs(en) <= NUMERIC_TOLERANCE:
                    gen_nums_remaining.pop(i)
                    found = True
                    break
                if abs(gn - en * 100) / abs(gn) <= NUMERIC_TOLERANCE:
                    gen_nums_remaining.pop(i)
                    found = True
                    break
        if not found:
            return False
    return True


def _match_rows(expected_result: list, generated_result: list,
                count_matches: bool = False) -> tuple[bool, set]:
    """Try to match each expected row to a generated row (order-agnostic).

    If count_matches is False, returns early on first miss (strict mode).
    If True, exhausts all expected rows to count total matches (soft mode).
    """
    used = set()
    all_matched = True
    for exp_row in expected_result:
        exp_n = _extract_numerics(exp_row)
        exp_s = _extract_strings(exp_row)
        found = False
        for i, gen_row in enumerate(generated_result):
            if i in used:
                continue
            gen_n = _extract_numerics(gen_row)
            gen_s = _extract_strings(gen_row)
            if _all_expected_values_found(exp_n, exp_s, gen_n, gen_s):
                used.add(i)
                found = True
                break
        if not found:
            all_matched = False
            if not count_matches:
                return False, used
    return all_matched, used


def _rows_match_ordered(expected: list, generated: list) -> tuple[int, int]:
    """Compare row-by-row positionally. Returns (matches, total)."""
    total = min(len(expected), len(generated))
    matches = 0
    for exp_row, gen_row in zip(expected, generated):
        if len(exp_row) != len(gen_row):
            continue
        if all(_values_match(e, g) for e, g in zip(exp_row, gen_row)):
            matches += 1
    return matches, total


def compare_results(expected_result: list[tuple],
                    generated_result: list[tuple],
                    ordered: bool = False,
                    allow_superset_rows: bool = False) -> tuple[bool, str, float]:
    """Compare two query results with flexible matching.

    Args:
        expected_result: list of expected rows
        generated_result: list of generated rows
        ordered: if True, rows must match POSITIONALLY (use for "ORDER BY"
                 / "TOP N" questions where ranking matters). Default False
                 keeps the legacy order-agnostic behavior.
        allow_superset_rows: if True (legacy rule set v1), an unordered result that
                 contains every gold row plus additional rows passes. Default False
                 (rule set v1.1): row counts must match.

    Returns (match: bool, detail: str, soft_score: float in [0, 1]).
        - match: True iff all expected rows are found in generated.
        - soft_score: fraction of expected rows/values that matched (partial credit).
    """
    if expected_result is None or generated_result is None:
        return False, "One or both results are None", 0.0

    if len(expected_result) == 0 and len(generated_result) == 0:
        return True, "Both empty", 1.0

    # Single row: prefer column-aware (positional) match. Only fall back to
    # the order-agnostic flatten when row widths agree but column-by-column
    # didn't reach 100% — and only the flatten counts as a "soft" pass.
    if len(expected_result) == 1 and len(generated_result) == 1:
        exp = expected_result[0]
        gen = generated_result[0]

        if len(exp) == len(gen):
            match_count = sum(1 for e, g in zip(exp, gen) if _values_match(e, g))
            total = len(exp)
            if match_count == total:
                return True, "Column-by-column match", 1.0
            soft = match_count / total if total else 0.0
            # Try the order-agnostic flatten as a tie-breaker — but only if
            # it would change the verdict from soft<1 to PASS, and only for
            # questions where the agent explicitly didn't request ordering.
            if not ordered:
                exp_nums = _extract_numerics(exp)
                exp_strs = _extract_strings(exp)
                gen_nums = _extract_numerics(gen)
                gen_strs = _extract_strings(gen)
                if _all_expected_values_found(exp_nums, exp_strs, gen_nums, gen_strs):
                    return True, "All expected values found (column-flattened)", 1.0
            return False, f"Values differ: {match_count}/{total} matched", soft
        # Different widths: legacy flatten (degraded mode)
        exp_nums = _extract_numerics(exp)
        exp_strs = _extract_strings(exp)
        gen_nums = _extract_numerics(gen)
        gen_strs = _extract_strings(gen)
        if _all_expected_values_found(exp_nums, exp_strs, gen_nums, gen_strs):
            return True, "All expected values found", 1.0
        return False, "Single-row width mismatch", 0.0

    # ORDERED: positional row-by-row comparison
    if ordered:
        if len(expected_result) != len(generated_result):
            matches, total = _rows_match_ordered(expected_result, generated_result)
            soft = matches / len(expected_result) if expected_result else 0.0
            return False, (f"Ordered mismatch: expected {len(expected_result)} rows, "
                           f"got {len(generated_result)} ({matches}/{total} positional matches)"), soft
        matches, total = _rows_match_ordered(expected_result, generated_result)
        soft = matches / total if total else 0.0
        if matches == total:
            return True, f"All {total} rows matched in order", 1.0
        return False, f"Ordered mismatch: {matches}/{total} positional matches", soft

    # Same row count: try matching rows (order agnostic, default)
    if len(expected_result) == len(generated_result):
        matched, used = _match_rows(expected_result, generated_result, count_matches=True)
        if matched:
            return True, f"All {len(expected_result)} rows matched", 1.0

    # Generated is superset: check if all expected rows found (legacy rule, off by default)
    if allow_superset_rows and len(generated_result) >= len(expected_result):
        matched, used = _match_rows(expected_result, generated_result, count_matches=True)
        soft = len(used) / len(expected_result) if expected_result else 0.0
        if matched:
            return True, f"All expected rows found (generated has {len(generated_result)} rows vs expected {len(expected_result)})", 1.0
        return False, f"Mismatch: expected {len(expected_result)} rows, got {len(generated_result)} ({len(used)}/{len(expected_result)} rows matched)", soft

    # Row counts differ (or superset rows not accepted) — still compute partial credit
    _, used = _match_rows(expected_result, generated_result, count_matches=True)
    soft = len(used) / len(expected_result) if expected_result else 0.0
    return False, f"Mismatch: expected {len(expected_result)} rows, got {len(generated_result)} ({len(used)}/{len(expected_result)} rows matched)", soft
