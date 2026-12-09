"""
Embedding computation and vector search for knowledge graph nodes.

Supports two backends:
  - 'minilm': sentence-transformers all-MiniLM-L6-v2 (384-dim, local, free)
  - 'openai': OpenAI text-embedding-3-small (1536-dim, API, paid)

Optional cross-encoder re-ranking:
  When enabled via RERANKER_ENABLED=1 env var or EmbeddingIndex(reranker=True),
  search() does two stages:
    1. Bi-encoder (fast) → top 50 candidates
    2. Cross-encoder (precise) → re-score top 50 → return top K
  Uses cross-encoder/ms-marco-MiniLM-L-6-v2 from sentence-transformers (free, local).

Usage:
    index = EmbeddingIndex(backend='minilm')                    # default
    index = EmbeddingIndex(backend='minilm', reranker=True)     # with cross-encoder
"""

import json
import logging
import os
import numpy as np

logger = logging.getLogger(__name__)

BACKENDS = {
    'minilm': {'model': 'all-MiniLM-L6-v2', 'dim': 384},
    'openai': {'model': 'text-embedding-3-small', 'dim': 1536},
    # Qwen3 is instruction-asymmetric: queries carry an instruct prefix, documents do not.
    # Winner of the 2026-08-20 retrieval tournament (scripts/seed_bench.py): R@25 77.4 vs
    # minilm's 71.1 on OCG-120 with concept queries, no reranker needed.
    'qwen3': {'model': 'Qwen/Qwen3-Embedding-0.6B', 'dim': 1024,
              'query_prefix': 'Instruct: Given a web search query, retrieve relevant '
                              'passages that answer the query\nQuery: '},
}


def _build_table_columns_map(nodes):
    """Pre-compute column names per table for table embeddings."""
    table_cols = {}
    for n in nodes:
        if n['type'] == 'column':
            t = n['table']
            if t not in table_cols:
                table_cols[t] = []
            table_cols[t].append(n['name'])
    return table_cols

# Module-level caches, populated during build()
_table_columns_map = {}
_table_desc_map = {}


def _node_to_text(node):
    """Convert a knowledge graph node to a text representation for embedding."""
    ntype = node['type']

    if ntype == 'table':
        cols = _table_columns_map.get(node['name'], [])
        cols_str = ', '.join(cols) if cols else ''
        return f"{node['name']} | {node.get('description', '')} | columns: {cols_str} | grain: {node.get('grain', '')}"

    elif ntype == 'column':
        vals = node.get('popular_values', [])
        # SEED_DOC_STYLE=natural renders the column as a sentence with its table's context.
        # Cross-encoders and instruction-tuned embedders are trained on natural passages;
        # the pipe format measurably costs both of them (seed_bench: +4-7pt recall, +4-5pt
        # reranker AUC from this change alone).
        if os.environ.get('SEED_DOC_STYLE', '').lower() == 'natural':
            vals_str = f" Example values: {', '.join(str(v) for v in vals[:4])}." if vals else ''
            tdesc = _table_desc_map.get(node['table'], '')
            return (f"The column {node['name']} in table {node['table']} ({tdesc}). "
                    f"{node.get('description', '')}.{vals_str}")
        vals_str = ', '.join(str(v) for v in vals[:5]) if vals else ''
        return f"{node['table']}.{node['name']} | {node.get('description', '')} | values: {vals_str}"

    elif ntype == 'metric':
        cols = ', '.join(node.get('columns', []))
        notes = node.get('notes', '') or ''
        parts = [
            node['name'],
            node.get('description', ''),
            f"formula: {node.get('calculation', '')}",
            f"filter: {node.get('filters', '')}",
        ]
        if cols:
            parts.append(f"columns: {cols}")
        if notes:
            parts.append(f"notes: {notes[:120]}")
        return ' | '.join(parts)

    return node.get('name', '')


import threading

RERANKER_MODEL = os.environ.get('RERANKER_MODEL', 'cross-encoder/ms-marco-MiniLM-L-6-v2')
RERANKER_TOP_N = 50   # bi-encoder retrieves this many before re-ranking
_reranker_lock = threading.Lock()  # PyTorch cross-encoder is not thread-safe

# Normalization mode for cross-encoder raw logits:
#   "sigmoid" — absolute probability-like score; raw>0 → relevant (>0.5)  [default]
#   "minmax"  — relative scaling over top-N (legacy)
RERANKER_NORM = os.environ.get('RERANKER_NORM', 'sigmoid').lower()


class EmbeddingIndex:
    """Vector index for knowledge graph nodes. Supports minilm and openai backends.

    Optional cross-encoder re-ranking: set reranker=True or RERANKER_ENABLED=1.
    """

    def __init__(self, backend='minilm', reranker=None):
        self.backend = backend
        self.node_ids = []
        self.node_texts = []
        self.embeddings = None
        self.node_lookup = {}
        self._model = None
        self._cross_encoder = None

        # Reranker: explicit arg > env var > default ON.
        if reranker is None:
            reranker = os.environ.get('RERANKER_ENABLED', '1').lower() in ('1', 'true', 'on')
        self.reranker = reranker

        # OCG_EMBED_DEVICE=cpu forces torch off MPS: detached (nohup) runs on
        # macOS can abort inside Metal shader compilation; unset = default.
        device = os.environ.get('OCG_EMBED_DEVICE') or None

        if backend in ('minilm', 'qwen3'):
            from sentence_transformers import SentenceTransformer
            model_name = BACKENDS[backend]['model']
            logger.info("Loading embedding model: %s...", model_name)
            self._model = SentenceTransformer(model_name, device=device)
        elif backend == 'openai':
            logger.info("Using OpenAI embedding: %s", BACKENDS['openai']['model'])
        else:
            raise ValueError(f"Unknown backend: {backend}. Use 'minilm' or 'openai'.")

        if self.reranker:
            from sentence_transformers import CrossEncoder
            logger.info("Loading cross-encoder re-ranker: %s...", RERANKER_MODEL)
            self._cross_encoder = CrossEncoder(RERANKER_MODEL, device=device)
            logger.info("  Re-ranker ready (top-%d -> re-rank)", RERANKER_TOP_N)

    def _embed_texts(self, texts, is_query=False):
        """Embed a list of texts using the selected backend.

        `is_query` applies the backend's query-side prefix where the model family is
        asymmetric (qwen3). Documents are embedded bare; getting this wrong is not
        cosmetic — asymmetric models measurably degrade without their prefixes.
        """
        prefix = BACKENDS.get(self.backend, {}).get('query_prefix') if is_query else None
        if prefix:
            texts = [prefix + t for t in texts]
        if self.backend in ('minilm', 'qwen3'):
            # Serialise encode(): the HF Rust tokenizer inside SentenceTransformer is not
            # thread-safe and raises "Already borrowed" when several eval workers search
            # concurrently (seen as a question-level Crash). Outputs are unchanged.
            with _reranker_lock:
                embs = self._model.encode(
                    texts, show_progress_bar=len(texts) > 10,
                    normalize_embeddings=True, batch_size=64,
                )
            return embs

        elif self.backend == 'openai':
            from openai import OpenAI
            client = OpenAI(api_key=os.environ.get('OPENAI_API_KEY', ''))
            model = BACKENDS['openai']['model']

            # OpenAI batch limit is 2048, process in chunks
            all_embs = []
            for i in range(0, len(texts), 2000):
                chunk = texts[i:i+2000]
                response = client.embeddings.create(model=model, input=chunk)
                chunk_embs = [d.embedding for d in response.data]
                all_embs.extend(chunk_embs)

            embs = np.array(all_embs, dtype=np.float32)
            # Normalize
            norms = np.linalg.norm(embs, axis=1, keepdims=True)
            norms[norms == 0] = 1
            embs = embs / norms
            return embs

    def build(self, nodes):
        """Compute embeddings for all nodes."""
        global _table_columns_map
        _table_columns_map = _build_table_columns_map(nodes)
        _table_desc_map.update({n['name']: (n.get('description') or '')[:90]
                                for n in nodes if n['type'] == 'table'})

        self.node_ids = [n['id'] for n in nodes]
        self.node_texts = [_node_to_text(n) for n in nodes]
        self.node_lookup = {n['id']: n for n in nodes}

        logger.info("Embedding %d nodes with %s...", len(nodes), self.backend)
        self.embeddings = self._embed_texts(self.node_texts)
        logger.info("  Embeddings shape: %s", self.embeddings.shape)

    def search(self, query, top_k=15):
        """
        Semantic search: find most similar nodes to query text.

        Without re-ranker: single-stage bi-encoder cosine similarity.
        With re-ranker: two-stage — bi-encoder retrieves top N candidates,
        cross-encoder re-scores them for precise ranking.

        Returns:
            List of (node_id, similarity_score) tuples, sorted by score desc.
        """
        if self.reranker and self._cross_encoder is not None:
            return self._search_with_reranker(query, top_k)

        query_emb = self._embed_texts([query], is_query=True)[0]

        # Cosine similarity (embeddings are normalized, so dot product = cosine)
        similarities = self.embeddings @ query_emb
        top_indices = np.argsort(similarities)[::-1][:top_k]

        results = []
        for idx in top_indices:
            results.append((self.node_ids[idx], float(similarities[idx])))
        return results

    def _search_with_reranker(self, query, top_k):
        """Two-stage search: bi-encoder → cross-encoder re-ranking.

        Stage 1: bi-encoder retrieves RERANKER_TOP_N candidates (fast, ~5ms)
        Stage 2: cross-encoder scores each (query, document) pair (precise, ~100ms)

        Cross-encoder scores are normalized to 0-1 range (sigmoid) so that
        downstream score cutoffs (e.g., MIN_SCHEMA_SCORE=0.30) work correctly.
        Raw cross-encoder scores are on an arbitrary logit scale (-10 to +5)
        which would break cutoffs calibrated for bi-encoder's 0-1 cosine range.
        """
        # Stage 1: fast bi-encoder retrieval (wide net)
        query_emb = self._embed_texts([query], is_query=True)[0]
        similarities = self.embeddings @ query_emb
        n_candidates = min(RERANKER_TOP_N, len(self.node_ids))
        top_indices = np.argsort(similarities)[::-1][:n_candidates]

        # Build (query, document) pairs for cross-encoder
        pairs = []
        candidate_ids = []
        for idx in top_indices:
            pairs.append((query, self.node_texts[idx]))
            candidate_ids.append(self.node_ids[idx])

        # Stage 2: cross-encoder re-scoring (thread-safe via lock)
        with _reranker_lock:
            cross_scores = self._cross_encoder.predict(pairs)

        # Normalize raw cross-encoder logits to [0,1]. Two schemes, switchable
        # via RERANKER_NORM env var so we can A/B test on the same benchmark:
        #
        #   "minmax"  (default/legacy) — relative scaling over the top-N batch.
        #             Best match=1.0, worst=0.0. Threshold means "top X% rank".
        #             Problem: loses absolute relevance signal; a poor batch
        #             still yields a 1.0 at its peak.
        #
        #   "sigmoid" — σ(raw) maps MS-MARCO logits to probability-like scale.
        #             raw=0 → 0.5 (model's relevance boundary); raw>0 → relevant.
        #             Threshold has absolute meaning across queries.
        raw = np.array(cross_scores, dtype=np.float64)
        if RERANKER_NORM == 'sigmoid':
            normalized = 1.0 / (1.0 + np.exp(-raw))
        else:
            mn, mx = raw.min(), raw.max()
            if mx - mn > 1e-9:
                normalized = (raw - mn) / (mx - mn)
            else:
                normalized = np.ones_like(raw) * 0.5

        # Sort by normalized score and return top_k
        scored = list(zip(candidate_ids, normalized))
        scored.sort(key=lambda x: -x[1])

        return [(node_id, float(score)) for node_id, score in scored[:top_k]]

    def save(self, path):
        """Save embeddings to disk."""
        data = {
            'backend': self.backend,
            'doc_style': os.environ.get('SEED_DOC_STYLE', ''),
            'node_ids': self.node_ids,
            'node_texts': self.node_texts,
            'embeddings': self.embeddings.tolist(),
        }
        with open(path, 'w') as f:
            json.dump(data, f)
        logger.info("Saved %s embeddings to %s", self.backend, path)

    def load(self, path, nodes):
        """Load pre-computed embeddings from disk."""
        with open(path) as f:
            data = json.load(f)

        saved_backend = data.get('backend', 'minilm')
        want_style = os.environ.get('SEED_DOC_STYLE', '')
        if saved_backend != self.backend or data.get('doc_style', '') != want_style:
            logger.warning("Cache is %s/style=%r, requested %s/style=%r. Rebuilding...",
                           saved_backend, data.get('doc_style', ''), self.backend, want_style)
            self.build(nodes)
            self.save(path)
            return

        self.node_ids = data['node_ids']
        self.node_texts = data['node_texts']
        self.embeddings = np.array(data['embeddings'], dtype=np.float32)
        self.node_lookup = {n['id']: n for n in nodes}
        logger.info("Loaded %d %s embeddings from %s", len(self.node_ids), self.backend, path)
