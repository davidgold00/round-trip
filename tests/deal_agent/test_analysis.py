"""Per-prediction analysis must agree exactly with the benchmark scorer."""
from pathlib import Path

from deal_agent import analysis
from deal_agent.config import ROOT, load
from deal_agent.entities import Resolver
from deal_agent.evaluate import score


def resolver():
    cfg = load()
    return Resolver.from_csv(ROOT / "ledger/nodes.csv", cfg["deal_agent"]["aliases"])


def gold(source, target, kind, amount=None):
    return {"source_entity": source, "target_entity": target, "deal_type": kind, "amount_usd": amount}


def prediction(source, target, kind, amount=None, confidence=0.8, passed=True):
    return {"deal": {**gold(source, target, kind, amount), "confidence": confidence},
            "verification": {"passed": passed, "errors": [] if passed else ["evidence_quote is not verbatim in source"]}}


def records():
    return [
        {"id": "a", "label_uncertain": False, "gold_relevant": True, "triaged_in": True,
         "expected": [gold("Amazon", "OpenAI", "equity_investment", 35e9), gold("Amazon", "OpenAI", "equity_investment", 15e9)],
         "predicted": [prediction("Amazon", "OpenAI", "equity_investment", 15e9, 0.95),
                       prediction("OpenAI", "Amazon", "equity_investment", 35e9, 0.4)]},
        {"id": "b", "label_uncertain": True, "gold_relevant": False, "triaged_in": True, "expected": [],
         "predicted": [prediction("Microsoft", "Nvidia", "other", None, 0.6, passed=False)]},
        {"id": "c", "label_uncertain": False, "gold_relevant": True, "triaged_in": False,
         "expected": [gold("Meta", "Nebius", "compute_purchase_commitment", 12e9)], "predicted": []},
    ]


def test_outcomes_match_scorer_counts():
    rows = analysis.outcomes(records(), resolver())
    counts = score(records(), resolver())["counts"]
    assert sum(r["kind"] == "tp" for r in rows) == counts["edge_tp"] == 1
    assert sum(r["kind"] == "fp" for r in rows) == counts["edge_fp"] == 2
    assert sum(r["kind"] == "fn" for r in rows) == counts["edge_fn"] == 2


def test_category_suggestions():
    resolve = resolver()
    data = {r["id"]: r for r in records()}
    categories = {}
    for row in analysis.outcomes(records(), resolve):
        if row["kind"] != "tp":
            categories[(row["id"], row["kind"])] = analysis.suggest_category(row, data[row["id"]], resolve)
    assert categories[("a", "fp")] == "wrong direction"
    assert categories[("b", "fp")] == "hallucinated deal on negative"
    assert categories[("c", "fn")] == "triage miss"


def test_reliability_and_thresholds():
    rows = analysis.outcomes(records(), resolver())
    bins = {b["bin"]: b for b in analysis.reliability(rows)}
    assert bins["[0.9, 1.0]"]["n"] == 1 and bins["[0.9, 1.0]"]["correct"] == 1
    assert bins["[0.0, 0.5)"]["correct"] == 0
    table = {t["threshold"]: t for t in analysis.precision_at(rows)}
    assert table[0.9]["kept"] == 1 and table[0.9]["precision"] == 1
    assert table[0.0]["kept"] == 3 and table[0.0]["gold"] == 3


def test_verification_categories():
    assert analysis.verification_category(["evidence_quote is not verbatim in source"]) == "quote not verbatim"
    assert analysis.verification_category(["amount_usd does not appear as an explicit USD amount"]) == "amount misread"
