"""Search the original snapshot with the selected configuration."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aurum_market.embeddings import Encoder
from aurum_market.official import lexical_index, product, rank_live, rows
from aurum_market.store import Store


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("query")
    parser.add_argument("--brand")
    parser.add_argument("--top", type=int, default=10)
    parser.add_argument("--data", type=Path, default=Path("data/official"))
    parser.add_argument("--model-dir", type=Path, default=Path(".cache/e5-small"))
    args = parser.parse_args()
    if not args.query.strip() or not 1 <= args.top <= 100:
        parser.error("Consulta no vacía y top entre 1 y 100")
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    store = Store(cfg["engine_url"], cfg["collection"], scope="official")
    try:
        store.client.info()
        if not store.client.collection_exists(store.name):
            raise RuntimeError("Primero hay que generar la colección del archivo de configuración")
        if store.count() == 0:
            print("[]")
            return
        products, index = [], None
        if cfg["retrieval"] == "hybrid" and args.brand is None:
            products = [product(row) for row in rows(args.data / "catalogo_productos.csv.gz")]
            index = lexical_index(products)
        vector = Encoder(args.model_dir).encode([args.query])[0]
        output = rank_live(
            store, products, index, args.query, vector, cfg["retrieval"], args.top, args.brand
        )
        print(json.dumps(output, ensure_ascii=True))
    except Exception as error:
        parser.exit(1, f"No se pudo completar la búsqueda: {error}\n")
    finally:
        store.close()


if __name__ == "__main__":
    main()
