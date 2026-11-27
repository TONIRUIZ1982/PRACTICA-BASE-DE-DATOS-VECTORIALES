"""Ranking, index fidelity, and duplicate metrics."""

import math

ESCI_GRADES = {"E": 3, "S": 2, "C": 1, "I": 0}


def ranking_metrics(ids, qrels, k=10):
    levels = [ESCI_GRADES.get(qrels.get(pid), 0) for pid in ids[:k]]
    relevant = {pid for pid, label in qrels.items() if label in {"E", "S"}}
    if len(set(ids[:k])) != len(ids[:k]):
        raise ValueError("IDs repetidos en ranking")

    def dcg(grades):
        return sum((2**grade - 1) / math.log2(i + 2) for i, grade in enumerate(grades))

    ideal = dcg(sorted((ESCI_GRADES[v] for v in qrels.values()), reverse=True)[:k])
    return {
        f"ndcg@{k}": dcg(levels) / ideal if ideal else 0.0,
        f"recall@{k}": len(relevant.intersection(ids[:k])) / len(relevant) if relevant else 0.0,
        f"mrr@{k}": next((1 / (i + 1) for i, pid in enumerate(ids[:k]) if pid in relevant), 0.0),
        "judged_relevant": len(relevant),
        "unjudged_returned": sum(pid not in qrels for pid in ids[:k]),
        "returned": len(ids[:k]),
    }


def ann_recall(exact, approx, k=10):
    oracle = set(exact[:k])
    if not oracle:
        raise ValueError("Se requiere oráculo no vacío")
    return len(oracle.intersection(approx[:k])) / len(oracle)


def duplicate_metrics(expected, predicted):
    pairs = list(zip(expected, predicted, strict=True))
    tp = sum(a and b for a, b in pairs)
    fp = sum(not a and b for a, b in pairs)
    fn = sum(a and not b for a, b in pairs)
    tn = sum(not a and not b for a, b in pairs)
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "recall": tp / (tp + fn) if tp + fn else 0.0,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
    }
