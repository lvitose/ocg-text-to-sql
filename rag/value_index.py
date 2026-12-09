"""
Popular value matching index.

Two backends, selected via VALUE_INDEX_MODE env var:

  "exact"  (default, legacy) — inverted hash + Levenshtein fallback.
           Good for exact/near-exact token match; fails on word-order
           differences (e.g. "attempted delivery" vs "delivery_attempted").

  "lsh"    (experimental) — MinHash LSH over character trigrams.
           Robust to word-order swaps, compound words, minor typos.
           Per-query O(1) bucket lookup, exact Jaccard on <100 candidates.

The `match(query)` signature is identical across modes so downstream
callers (seed builders, tools) don't care which mode is active.
"""

import os


VALUE_INDEX_MODE = os.environ.get("VALUE_INDEX_MODE", "exact").lower()

# Noise-reduction knobs for the exact backend.
# Default defensive values chosen after empirical review — common English words
# like "high", "call", "earn", "cart", "sales" were matching unrelated cell
# values, and fuzzy distance 2 was catching "margin" <-> "Martin" etc.
VALUE_QUERY_MIN_TOKEN_LEN = int(os.environ.get("VALUE_QUERY_MIN_TOKEN_LEN", "5"))
VALUE_FUZZY_THRESHOLD     = int(os.environ.get("VALUE_FUZZY_THRESHOLD", "1"))    # was 2
VALUE_FUZZY_MIN_LEN       = int(os.environ.get("VALUE_FUZZY_MIN_LEN", "7"))      # was 4
# Common English words likely to produce false matches against stored cell
# values (status/type labels, categories). Keep conservative — only words
# almost always appearing as question-filler, NOT words that might be the
# actual thing the user is asking about.
VALUE_STOPWORDS = set(os.environ.get("VALUE_STOPWORDS", ",".join([
    # pure grammar/filler
    "the", "and", "for", "not", "but", "with", "from", "into", "that",
    "this", "these", "those", "some", "any", "only", "also", "than",
    # question words
    "what", "which", "how", "who", "when", "where", "why",
    # quantifier/aggregation words (rarely cell values)
    "total", "sum", "count", "avg", "average", "show", "list", "find",
    "each", "every", "most", "least", "have", "has",
    # comparison words (generic, match random status values)
    "high", "low", "best", "top", "many", "more", "less", "over", "under",
    # 4-char noise observed in pilot output
    "call", "cart", "earn", "page", "view",
    # meta-return phrases
    "return", "returns", "rounded",
    # business-common English words with multiple meanings — match random
    # status/category cells more often than meaningful business values.
    # Specific identifiers (brand names, payment methods, statuses, codes)
    # still match via exact lookup on bigrams or longer phrases.
    "sale", "sales", "event", "events", "brand", "brands",
    "product", "products", "revenue", "order", "orders",
    "customer", "customers", "shipping", "payment",
])).split(","))
LSH_SHINGLE_SIZE = int(os.environ.get("LSH_SHINGLE_SIZE", "3"))
LSH_NUM_PERM     = int(os.environ.get("LSH_NUM_PERM", "128"))
LSH_THRESHOLD    = float(os.environ.get("LSH_THRESHOLD", "0.4"))  # permissive bucket membership
LSH_MIN_JACCARD  = float(os.environ.get("LSH_MIN_JACCARD", "0.5"))  # exact-Jaccard filter — 0.5 rejects spurious shingle overlaps
LSH_SHORT_QUERY_LEN    = int(os.environ.get("LSH_SHORT_QUERY_LEN", "6"))
LSH_SHORT_MIN_JACCARD  = float(os.environ.get("LSH_SHORT_MIN_JACCARD", "0.65"))  # short tokens need higher Jaccard
LSH_MAX_PER_COLUMN     = int(os.environ.get("LSH_MAX_PER_COLUMN", "2"))  # cap matches per column (avoids utm_campaign explosion)


# =============================================================================
# Exact / fuzzy backend (legacy)
# =============================================================================


def _edit_distance(s1, s2):
    """Simple Levenshtein distance."""
    if len(s1) < len(s2):
        return _edit_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)

    prev_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        curr_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = prev_row[j + 1] + 1
            deletions = curr_row[j] + 1
            substitutions = prev_row[j] + (c1 != c2)
            curr_row.append(min(insertions, deletions, substitutions))
        prev_row = curr_row
    return prev_row[-1]


def _skip_value(val_str):
    """Skip pure numbers and sentinels."""
    if not val_str or val_str == 'nan' or val_str == 'none':
        return True
    try:
        float(val_str)
        return True
    except ValueError:
        return False


class _ExactValueIndex:
    def __init__(self):
        self.index = {}
        self.all_keys = []

    def build(self, nodes):
        for node in nodes:
            if node['type'] != 'column':
                continue
            for val in node.get('popular_values', []):
                val_str = str(val).lower().strip()
                if _skip_value(val_str):
                    continue

                self.index.setdefault(val_str, []).append((node['id'], str(val)))
                if '_' in val_str:
                    spaced = val_str.replace('_', ' ')
                    self.index.setdefault(spaced, []).append((node['id'], str(val)))

        self.all_keys = list(self.index.keys())

    def match(self, query_text, fuzzy_threshold=None):
        # Honour env-configured defaults when caller doesn't override.
        if fuzzy_threshold is None:
            fuzzy_threshold = VALUE_FUZZY_THRESHOLD

        # Strip common trailing/leading punctuation — without this "credit card?"
        # would miss the "credit card" key and fall through to fuzzy (possibly dropped).
        import re as _re
        q_clean = _re.sub(r"[^\w\s-]", " ", query_text.lower())
        raw_tokens = q_clean.split()
        # Drop stopwords and tokens shorter than the configured minimum length —
        # these are the main source of noise in value_matches.
        tokens = [t for t in raw_tokens
                  if len(t) >= VALUE_QUERY_MIN_TOKEN_LEN and t not in VALUE_STOPWORDS]
        # Bigrams are built from the ORIGINAL token stream (not filtered) so that
        # meaningful two-word phrases survive even if one part is a stopword,
        # e.g. "credit card" remains intact.
        bigrams = [f"{raw_tokens[i]} {raw_tokens[i+1]}" for i in range(len(raw_tokens) - 1)
                   if len(f"{raw_tokens[i]} {raw_tokens[i+1]}") >= VALUE_QUERY_MIN_TOKEN_LEN]
        all_terms = tokens + bigrams

        results = []
        seen = set()

        for term in all_terms:
            if term in self.index:
                for node_id, orig_val in self.index[term]:
                    if (node_id, orig_val) not in seen:
                        results.append((node_id, 1.0, orig_val))
                        seen.add((node_id, orig_val))
                continue

            # Fuzzy only for sufficiently long tokens — short tokens produce too
            # many coincidental matches (e.g. "margin" -> "Martin" at edit_dist=1).
            if len(term) >= VALUE_FUZZY_MIN_LEN and fuzzy_threshold > 0:
                for key in self.all_keys:
                    if abs(len(key) - len(term)) > fuzzy_threshold:
                        continue
                    dist = _edit_distance(term, key)
                    if dist <= fuzzy_threshold:
                        score = 1.0 - (dist * 0.2)
                        for node_id, orig_val in self.index[key]:
                            if (node_id, orig_val) not in seen:
                                results.append((node_id, score, orig_val))
                                seen.add((node_id, orig_val))

        return results


# =============================================================================
# LSH backend (MinHash over character trigrams)
# =============================================================================


def _shingles(s, n=3):
    """Character n-grams. For short strings, return the string itself as one shingle."""
    s = s.lower().strip()
    if len(s) < n:
        return {s} if s else set()
    return {s[i:i+n] for i in range(len(s) - n + 1)}


class _LSHValueIndex:
    """MinHash LSH over character trigrams of popular values.

    Each popular value becomes a shingle-set; MinHash signature is hashed
    into LSH buckets. Query tokens/bigrams are shingled the same way and
    looked up; candidates are re-scored with exact Jaccard.
    """

    def __init__(self):
        self.lsh = None                    # datasketch MinHashLSH
        self.value_shingles = {}           # key -> shingle set (for exact Jaccard)
        self.value_to_nodes = {}           # key -> [(node_id, original_value)]
        self.keys = []
        self._minhash_cls = None

    def build(self, nodes):
        from datasketch import MinHash, MinHashLSH
        self._minhash_cls = MinHash
        self.lsh = MinHashLSH(threshold=LSH_THRESHOLD, num_perm=LSH_NUM_PERM)

        inserted = 0
        for node in nodes:
            if node['type'] != 'column':
                continue
            for val in node.get('popular_values', []):
                val_str = str(val).lower().strip()
                if _skip_value(val_str):
                    continue

                # Dedup identical string across columns — point key to all nodes
                key = val_str
                if key not in self.value_shingles:
                    shingles = _shingles(val_str, n=LSH_SHINGLE_SIZE)
                    if not shingles:
                        continue
                    m = MinHash(num_perm=LSH_NUM_PERM)
                    for sh in shingles:
                        m.update(sh.encode('utf-8'))
                    self.value_shingles[key] = shingles
                    self.value_to_nodes[key] = []
                    # Unique LSH key per stored value (one insert per string)
                    self.lsh.insert(key, m)
                    inserted += 1

                self.value_to_nodes[key].append((node['id'], str(val)))

        self.keys = list(self.value_shingles.keys())
        print(f"LSH value index: {inserted} unique strings, {sum(len(v) for v in self.value_to_nodes.values())} (col, value) entries")

    def _minhash(self, q_shingles):
        m = self._minhash_cls(num_perm=LSH_NUM_PERM)
        for sh in q_shingles:
            m.update(sh.encode('utf-8'))
        return m

    @staticmethod
    def _jaccard(a, b):
        if not a or not b:
            return 0.0
        inter = len(a & b)
        union = len(a | b)
        return inter / union if union else 0.0

    def match(self, query_text, fuzzy_threshold=2, min_jaccard=None):
        """Return list of (node_id, score, matched_value). Score = exact Jaccard.

        Apply stricter Jaccard for short query tokens (high false-positive rate
        for 3-char shingle overlap), and cap matches per column to avoid
        explosion on columns with many similar values (e.g., utm_campaign_001..046).
        """
        default_min = LSH_MIN_JACCARD if min_jaccard is None else min_jaccard
        tokens = query_text.lower().split()
        bigrams = [f"{tokens[i]} {tokens[i+1]}" for i in range(len(tokens) - 1)]
        probes = tokens + bigrams + [query_text.lower()]

        best = {}  # (node_id, orig_val) -> max Jaccard

        for probe in probes:
            if len(probe) < LSH_SHINGLE_SIZE:
                continue
            # Short probes get stricter threshold
            probe_min = LSH_SHORT_MIN_JACCARD if len(probe) <= LSH_SHORT_QUERY_LEN else default_min

            q_shingles = _shingles(probe, n=LSH_SHINGLE_SIZE)
            if not q_shingles:
                continue
            m_q = self._minhash(q_shingles)
            candidates = self.lsh.query(m_q)

            for cand_key in candidates:
                jac = self._jaccard(q_shingles, self.value_shingles[cand_key])
                if jac < probe_min:
                    continue
                for (node_id, orig_val) in self.value_to_nodes[cand_key]:
                    key = (node_id, orig_val)
                    if key not in best or jac > best[key]:
                        best[key] = float(jac)

        # Cap per column: keep at most LSH_MAX_PER_COLUMN highest-scored matches per node_id.
        # Avoids utm_campaign_001..046 polluting the seed.
        per_col = {}
        for (node_id, orig_val), score in best.items():
            per_col.setdefault(node_id, []).append((score, orig_val))
        capped = []
        for node_id, items in per_col.items():
            items.sort(reverse=True)  # highest score first
            for score, orig_val in items[:LSH_MAX_PER_COLUMN]:
                capped.append((node_id, score, orig_val))

        capped.sort(key=lambda r: -r[1])
        return capped


# =============================================================================
# Dispatcher — transparent API
# =============================================================================


class ValueIndex:
    """Public facade. Delegates to backend chosen by VALUE_INDEX_MODE env var."""

    def __init__(self):
        if VALUE_INDEX_MODE == "lsh":
            self._backend = _LSHValueIndex()
        else:
            self._backend = _ExactValueIndex()
        self._mode = VALUE_INDEX_MODE

    @property
    def mode(self):
        return self._mode

    # Expose 'index' and 'all_keys' attrs for legacy diagnostic scripts;
    # they only make sense in "exact" mode.
    @property
    def index(self):
        return getattr(self._backend, 'index', {})

    @property
    def all_keys(self):
        return getattr(self._backend, 'all_keys', [])

    def build(self, nodes):
        self._backend.build(nodes)
        n_cols = sum(1 for n in nodes if n['type'] == 'column')
        if self._mode == "exact":
            print(f"Value index (exact): {len(self._backend.all_keys)} unique values from {n_cols} columns")

    def match(self, query_text, fuzzy_threshold=2):
        return self._backend.match(query_text, fuzzy_threshold=fuzzy_threshold)
