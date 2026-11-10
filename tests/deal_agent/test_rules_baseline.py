"""The original rules extractor must reproduce the committed baseline report."""
import json

from deal_agent.config import ROOT, load
from deal_agent.evaluate import evaluate
from deal_agent.pipeline import Pipeline
from deal_agent.provider import make_provider
from deal_agent.rules import Rules
from deal_agent.store import Store
from deal_agent.trace import Trace


def test_rules_baseline_matches_committed_report(tmp_path):
    committed = json.loads((ROOT / "eval/baselines/rules.json").read_text())
    cfg = load()
    trace = Trace(tmp_path / "traces", cfg["deal_agent"]["model"])
    store = Store(tmp_path / "eval.sqlite3")
    try:
        pipeline = Rules(Pipeline(cfg, store, trace, make_provider(cfg["deal_agent"], trace)))
        report = evaluate(pipeline, ROOT / "eval/gold", tmp_path / "rules.md", extractor="rules")
    finally:
        store.close()
    assert report["status"] == "complete"
    assert report["scored_documents"] == committed["scored_documents"]
    assert report["metrics"]["counts"] == committed["metrics"]["counts"]
    assert report["metrics"]["edge_precision"] == committed["metrics"]["edge_precision"]
    assert report["metrics"]["edge_recall"] == committed["metrics"]["edge_recall"]
