"""Pinned local E5 encoder. No catalogue contents leave this process."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from pathlib import Path
from urllib.request import urlretrieve

import numpy as np

MODEL = "intfloat/multilingual-e5-small"
REVISION = "ccc66d3bcd826f577e26b9a4072cc5fe3a7ad6a3"
WEIGHTS = "model_qint8_avx512_vnni.onnx"
TOKENIZER = "tokenizer.json"
MAX_TOKENS = 96
DIM = 384


def model_files(directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    for name in (TOKENIZER, WEIGHTS):
        path = directory / name
        if not path.is_file():
            partial = path.with_suffix(path.suffix + ".part")
            urlretrieve(f"https://huggingface.co/{MODEL}/resolve/{REVISION}/onnx/{name}", partial)
            partial.replace(path)
    return directory


class Encoder:
    def __init__(self, directory: Path, threads: int = 0, max_tokens: int = MAX_TOKENS):
        if type(max_tokens) is not int or not 8 <= max_tokens <= 512:
            raise ValueError("max_tokens debe ser entero entre 8 y 512")
        self.max_tokens = max_tokens
        import onnxruntime as ort
        from tokenizers import Tokenizer

        model_files(directory)
        self.tokenizer = Tokenizer.from_file(str(directory / TOKENIZER))
        self.tokenizer.enable_truncation(max_length=self.max_tokens)
        self.tokenizer.enable_padding(pad_id=self.tokenizer.token_to_id("<pad>"), pad_token="<pad>")
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads or min(6, max(1, (os.cpu_count() or 4) // 2))
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(directory / WEIGHTS), sess_options=options, providers=["CPUExecutionProvider"]
        )
        self.inputs = [v.name for v in self.session.get_inputs()]
        self.threads = options.intra_op_num_threads

    def encode(self, values, prefix="query", batch=24):
        texts = [f"{prefix}: {text.strip() or '[sin texto]'}" for text in values]
        if not texts:
            return np.zeros((0, DIM), dtype=np.float32)
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        result = np.empty((len(texts), DIM), dtype=np.float32)
        for start in range(0, len(order), batch):
            idx = order[start : start + batch]
            tokens = self.tokenizer.encode_batch([texts[i] for i in idx])
            ids = np.asarray([t.ids for t in tokens], dtype=np.int64)
            mask = np.asarray([t.attention_mask for t in tokens], dtype=np.int64)
            inputs = {
                "input_ids": ids,
                "attention_mask": mask,
                "token_type_ids": np.zeros_like(ids),
            }
            states = self.session.run(None, {key: inputs[key] for key in self.inputs})[0]
            pooled = (states * mask[:, :, None]).sum(1) / mask.sum(1, keepdims=True)
            result[idx] = pooled / np.linalg.norm(pooled, axis=1, keepdims=True)
        if not np.isfinite(result).all():
            raise ValueError("Embeddings no finitos")
        return result


def encode_catalogue(encoder, products, cache, tag):
    cache.mkdir(parents=True, exist_ok=True)
    texts = [represented(row) for row in products]
    key = hashlib.sha256(
        json.dumps([REVISION, encoder.max_tokens, tag, texts], ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    path = cache / f"{key}.npy"
    if path.exists():
        value = np.load(path, allow_pickle=False)
        if value.shape != (len(texts), DIM) or not np.isfinite(value).all():
            raise ValueError("Caché de embeddings inválida")
        return value
    started = time.perf_counter()
    items = []
    for start in range(0, len(texts), 480):
        items.append(encoder.encode(texts[start : start + 480], "passage"))
        print(
            f"E5 {min(start + 480, len(texts))}/{len(texts)} "
            f"({time.perf_counter() - started:.1f}s)",
            flush=True,
        )
    vectors = np.concatenate(items)
    partial = path.with_suffix(".part")
    with partial.open("wb") as stream:
        np.save(stream, vectors, allow_pickle=False)
    partial.replace(path)
    return vectors


def represented(row):
    return " ".join(
        (row["title"], row.get("brand", ""), row.get("color", ""), row.get("text", "")[:360])
    ).strip()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, default=Path(".cache/e5-small"))
    model_files(parser.parse_args().model_dir)
