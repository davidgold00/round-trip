"""Per-prediction outcomes for error analysis and confidence calibration.

Matching mirrors `evaluate.score`: directed pair and exact deal type, one-to-one
within a document, preferring the closest amount. The tests assert that these
per-prediction counts equal the scorer's counts.
"""
from __future__ import annotations

import math
from collections import defaultdict

from .evaluate import edge_key


def _amount_error(deal, target):
    a, b = deal["amount_usd"], target["amount_usd"]
    if a is None or b is None:
        return 0 if a is b else math.inf
    return abs(a - b)


def outcomes(records: list[dict], resolver) -> list[dict]:
    """One row per prediction (tp or fp) and one row per unmatched gold edge (fn)."""
    rows = []
    for record in records:
        gold_by, pred_by = defaultdict(list), defaultdict(list)
        for edge in record["expected"]:
            gold_by[edge_key(edge, resolver)].append(edge)
        for edge in record["predicted"]:
            pred_by[edge_key(edge["deal"], resolver)].append(edge)
        for key in sorted(gold_by.keys() | pred_by.keys(), key=str):
            available = list(pred_by[key])
            for target in gold_by[key]:
                if not available:
                    rows.append({"id": record["id"], "kind": "fn", "gold": target, "prediction": None,
                                 "triaged_in": record["triaged_in"], "uncertain": record["label_uncertain"]})
                    continue
                index = min(range(len(available)), key=lambda i: _amount_error(available[i]["deal"], target))
                chosen = available.pop(index)
                rows.append({"id": record["id"], "kind": "tp", "gold": target, "prediction": chosen,
                             "triaged_in": record["triaged_in"], "uncertain": record["label_uncertain"]})
            for extra in available:
                rows.append({"id": record["id"], "kind": "fp", "gold": None, "prediction": extra,
                             "triaged_in": record["triaged_in"], "uncertain": record["label_uncertain"]})
    return rows


def suggest_category(row: dict, record: dict, resolver) -> str:
    """Deterministic first pass. A reviewer may override it in the error-analysis notes."""
    if row["kind"] == "fn":
        if not record["triaged_in"]:
            return "triage miss"
        gold = row["gold"]
        pair = (resolver.resolve(gold["source_entity"]), resolver.resolve(gold["target_entity"]))
        for edge in record["predicted"]:
            deal = edge["deal"]
            predicted = (resolver.resolve(deal["source_entity"]), resolver.resolve(deal["target_entity"]))
            if predicted == pair:
                return "wrong deal_type"
            if predicted == pair[::-1]:
                return "wrong direction"
        return "missed edge"
    deal = row["prediction"]["deal"]
    pair = (resolver.resolve(deal["source_entity"]), resolver.resolve(deal["target_entity"]))
    if None in pair:
        return "missed entity alias or unknown entity"
    for gold in record["expected"]:
        expected = (resolver.resolve(gold["source_entity"]), resolver.resolve(gold["target_entity"]))
        if expected == pair:
            return "wrong deal_type"
        if expected == pair[::-1]:
            return "wrong direction"
    if not record["gold_relevant"]:
        return "hallucinated deal on negative"
    return "unsupported extra edge"


def verification_category(errors: list[str]) -> str:
    text = " ".join(errors)
    if "evidence_quote is not verbatim" in text:
        return "quote not verbatim"
    if "amount_usd does not appear" in text or "amount_text is missing" in text:
        return "amount misread"
    if "unknown " in text or "absent from document" in text:
        return "missed entity alias or unknown entity"
    if "same node" in text:
        return "self edge"
    if "source_url" in text:
        return "source url altered"
    return "other verification failure"


def reliability(rows: list[dict], bins=((0.0, 0.5), (0.5, 0.7), (0.7, 0.9), (0.9, 1.0001))) -> list[dict]:
    table = []
    scored = [r for r in rows if r["kind"] in {"tp", "fp"}]
    for low, high in bins:
        chosen = [r for r in scored if low <= r["prediction"]["deal"]["confidence"] < high]
        correct = sum(r["kind"] == "tp" for r in chosen)
        table.append({"bin": f"[{low:.1f}, {min(high, 1.0):.1f}{')' if high < 1 else ']'}",
                      "n": len(chosen), "correct": correct,
                      "accuracy": correct / len(chosen) if chosen else None,
                      "mean_confidence": (sum(r["prediction"]["deal"]["confidence"] for r in chosen) / len(chosen)) if chosen else None})
    return table


def precision_at(rows: list[dict], thresholds=(0.0, 0.5, 0.7, 0.9)) -> list[dict]:
    scored = [r for r in rows if r["kind"] in {"tp", "fp"}]
    gold = sum(r["kind"] in {"tp", "fn"} for r in rows)
    table = []
    for threshold in thresholds:
        kept = [r for r in scored if r["prediction"]["deal"]["confidence"] >= threshold]
        correct = sum(r["kind"] == "tp" for r in kept)
        table.append({"threshold": threshold, "kept": len(kept), "correct": correct,
                      "precision": correct / len(kept) if kept else None,
                      "recall": correct / gold if gold else None, "gold": gold})
    return table
