"""
Build embedding caches for all three KG variants (14/24/32).

Reads output/knowledge_graph_{N}.json and produces output/embeddings_cache_{N}.json.
"""

import json
import os
import sys

# File lives at scripts/setup/ — repo root is two levels up.
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _REPO_ROOT)

from rag.embeddings import EmbeddingIndex


SIZES = (14, 24, 32)


def main():
    output_dir = os.path.join(_REPO_ROOT, "output")

    for size in SIZES:
        kg_path = os.path.join(output_dir, f"knowledge_graph_{size}.json")
        cache_path = os.path.join(output_dir, f"embeddings_cache_{size}.json")

        if not os.path.exists(kg_path):
            print(f"[OCG-{size}] ERR: {kg_path} missing. Run build_knowledge_graph.py --size {size} first.")
            continue

        with open(kg_path) as f:
            graph = json.load(f)

        print(f"[OCG-{size}] Building embedding index over {len(graph['nodes'])} nodes...")
        idx = EmbeddingIndex(backend="minilm", reranker=False)
        idx.build(graph["nodes"])
        idx.save(cache_path)
        print(f"[OCG-{size}] Saved cache -> {cache_path}")


if __name__ == "__main__":
    main()
