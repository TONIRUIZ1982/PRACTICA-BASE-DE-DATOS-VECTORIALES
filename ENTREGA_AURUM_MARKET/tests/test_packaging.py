import hashlib
import runpy
import zipfile
from pathlib import Path

import pytest

PACKAGER = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/empaquetar.py"))


@pytest.fixture
def source(tmp_path):
    root = tmp_path / "delivery"
    root.mkdir()
    for name in PACKAGER["TOP_FILES"]:
        (root / name).write_text("test fixture", encoding="utf-8")
    for directory in PACKAGER["DIRECTORIES"]:
        (root / directory).mkdir()
    for relative in [
        ".cache/model.onnx",
        ".venv/python.exe",
        "data/official/private.csv",
        "src/__pycache__/cached.pyc",
        "src/.env",
        "src/code.py",
    ]:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture", encoding="utf-8")
    return root


def test_zip_matches_manifest_and_excludes_local_state(source, tmp_path):
    output = tmp_path / "delivery.zip"
    report = PACKAGER["package"](source, output)
    assert report["all_files_match"]
    with zipfile.ZipFile(output) as archive:
        names = archive.namelist()
        assert "delivery/src/code.py" in names
        assert not any(
            part in name
            for name in names
            for part in [".cache/", ".venv/", "data/", "__pycache__", "src/.env"]
        )
        for line in archive.read("delivery/SHA256_ENTREGA.txt").decode().splitlines():
            sha, name = line.split(maxsplit=1)
            assert hashlib.sha256(archive.read("delivery/" + name)).hexdigest() == sha


def test_refuses_zip_inside_source(source):
    with pytest.raises(ValueError, match="fuera"):
        PACKAGER["package"](source, source / "recursive.zip")
