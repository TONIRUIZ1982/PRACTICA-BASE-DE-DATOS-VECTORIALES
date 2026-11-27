"""Extract only authorized course inputs from the prepared ZIP."""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

ALLOW = frozenset(
    (
        "catalogo_productos.csv.gz",
        "catalogo_muestra.csv",
        "consultas_desarrollo.csv",
        "relevancias_desarrollo.csv",
        "consultas_evaluacion.csv",
        "consultas_filtradas.csv",
        "eventos_catalogo.csv",
        "altas_desarrollo.csv",
        "altas_evaluacion.csv",
        "manifest.json",
        "README_DATOS.md",
        "ATRIBUCION_DATOS.md",
    )
)


def extract(archive, destination):
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as source:
        entries = {}
        for member in source.infolist():
            name = Path(member.filename).name
            if (
                not member.is_dir()
                and name in ALLOW
                and "profesorado" not in member.filename.lower()
            ):
                if name in entries:
                    raise ValueError(f"Archivo repetido: {name}")
                entries[name] = member
        if set(entries) != ALLOW:
            raise ValueError("El ZIP no contiene los 12 archivos de alumnado esperados")
        for name, member in entries.items():
            contents = source.read(member)
            path = destination / name
            if path.exists() and path.read_bytes() != contents:
                raise ValueError(f"No se sobreescribe un archivo distinto: {path}")
            if not path.exists():
                path.write_bytes(contents)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    parser.add_argument("--dest", type=Path, default=Path("data/official"))
    args = parser.parse_args()
    extract(args.zip, args.dest)
    print(args.dest)
