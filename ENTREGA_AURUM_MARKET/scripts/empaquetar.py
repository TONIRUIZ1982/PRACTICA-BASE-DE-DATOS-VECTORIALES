"""Build and verify a local delivery ZIP from an explicit directory allowlist."""

from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

TOP_FILES = {
    "README.md",
    "ATRIBUCION_DATOS.md",
    ".env.example",
    ".gitignore",
    "compose.yaml",
    "requirements-official.txt",
    "pytest.ini",
    "ruff.toml",
}
DIRECTORIES = {"src", "scripts", "tests", "docs", "evidencias", "resultados"}
EXCLUDED = {"__pycache__", ".pytest_cache", ".ruff_cache", ".venv", ".cache"}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def collect(root):
    files = [root / name for name in sorted(TOP_FILES)]
    if any(not path.is_file() for path in files):
        raise ValueError("Falta un archivo obligatorio de la entrega")
    for name in sorted(DIRECTORIES):
        directory = root / name
        if not directory.is_dir():
            raise ValueError(f"Falta directorio: {directory}")
        files.extend(
            p
            for p in directory.rglob("*")
            if p.is_file()
            and not (set(p.relative_to(root).parts) & EXCLUDED)
            and p.suffix != ".pyc"
            and p.name != ".env"
        )
    if any(
        path.is_symlink() or not path.resolve().is_relative_to(root.resolve()) for path in files
    ):
        raise ValueError("No se empaquetan enlaces a archivos externos")
    return sorted(files, key=lambda p: p.relative_to(root).as_posix())


def package(root, output):
    root, output = root.resolve(), output.resolve()
    if output.suffix != ".zip" or output.is_relative_to(root):
        raise ValueError(
            "Usa un ZIP fuera de la carpeta de entrega, dentro de tu carpeta de trabajo"
        )
    files = collect(root)
    manifest = root / "SHA256_ENTREGA.txt"
    manifest.write_text(
        "".join(f"{digest(p.read_bytes())}  {p.relative_to(root).as_posix()}\n" for p in files),
        encoding="utf-8",
    )
    files.append(manifest)
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_suffix(".zip.part")
    with zipfile.ZipFile(
        partial, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as archive:
        for path in files:
            archive.write(path, f"{root.name}/{path.relative_to(root).as_posix()}")
    with zipfile.ZipFile(partial) as archive:
        if archive.testzip() is not None or len(archive.namelist()) != len(files):
            raise AssertionError("ZIP corrupto o incompleto")
        for path in files:
            name = f"{root.name}/{path.relative_to(root).as_posix()}"
            if archive.read(name) != path.read_bytes():
                raise AssertionError(f"ZIP diferente de la carpeta: {name}")
    partial.replace(output)
    return {
        "files": len(files),
        "zip": output.name,
        "bytes": output.stat().st_size,
        "sha256": digest(output.read_bytes()),
        "all_files_match": True,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(package(Path(__file__).resolve().parents[1], args.output), indent=2))
