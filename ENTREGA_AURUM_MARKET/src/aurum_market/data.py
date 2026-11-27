"""Small utilities for batching."""


def batches(items, size):
    if size < 1:
        raise ValueError("Se requiere tamaño de lote positivo")
    for start in range(0, len(items), size):
        yield items[start : start + size]
