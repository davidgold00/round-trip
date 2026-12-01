"""Compare rules and local Ollama configurations on the same development passages.
Create a fresh evaluation store and recording for each model and prompt pair.
Pass the resulting reports to the comparison writer.
"""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import re
import tempfile
from datetime import datetime, timezone

import requests

from .config import PROMPT_VERSIONS, prompt_templates
from .evaluate import evaluate
from .io import atomic_write
from .pipeline import Pipeline
from .provider import make_provider
from .rules import Rules
from .store import Store
from .trace import Trace, digest

METRICS = ("triage_precision", "triage_recall", "edge_precision", "edge_recall",
           "amount_accuracy", "numeric_amount_accuracy", "verification_pass_rate")
FRACTIONS = {
    "triage_precision": ("triage_tp", ("triage_tp", "triage_fp")),
    "triage_recall": ("triage_tp", ("triage_tp", "triage_fn")),
    "edge_precision": ("edge_tp", ("edge_tp", "edge_fp")),
    "edge_recall": ("edge_tp", ("edge_tp", "edge_fn")),
    "amount_accuracy": ("amounts_correct", ("amounts_scored",)),
    "numeric_amount_accuracy": ("numeric_amounts_correct", ("numeric_amounts_scored",)),
    "verification_pass_rate": ("verification_passed", ("predictions",)),
}


def metric_cell(metrics, metric):
    """A percentage is always shown with the counts behind it."""
    value = (metrics or {}).get(metric)
    counts = (metrics or {}).get("counts", {})
    numerator, denominators = FRACTIONS[metric]
    if value is None:
        if metrics and all(key in counts for key in denominators) and not sum(counts[key] for key in denominators):
            return "n/a (0/0)"
        return "Not measured"
    if numerator in counts:
        return f"{value:.1%} ({counts[numerator]}/{sum(counts[key] for key in denominators)})"
    return f"{value:.1%}"


def preflight(agent, models):
    session = requests.Session()
    session.trust_env = False
    for model in models:
        if not model or ":cloud" in model.lower() or "-cloud" in model.lower():
            raise ValueError("Benchmark accepts downloaded local Ollama models only")
    try:
        response = session.get(agent["ollama_url"].rstrip("/") + "/api/tags", timeout=5)
        response.raise_for_status()
        available = {m["name"] for m in response.json()["models"]}
    except (requests.RequestException, ValueError, KeyError) as exc:
        raise RuntimeError("Ollama is not ready. Start the Ollama app or run `ollama serve`, "
                           f"then run `ollama pull {models[0]}` and retry `make agent-bench`.") from exc
    missing = [m for m in models if m not in available and m + ":latest" not in available]
    if missing:
        raise RuntimeError("Missing local models. Run: " + "; ".join(f"ollama pull {m}" for m in missing))


def comparison(reports, output):
    """Refuse unlike corpora or label policies; keep failed runs visibly unmeasured."""
    keys = {(r["manifest_sha256"], r["exclude_uncertain"], r.get("split")) for r in reports}
    if len(keys) != 1:
        raise ValueError("Cannot compare different gold corpora or uncertainty policies")
    columns = ["Rules baseline" if r["extractor"] == "rules" else
               f"Local LLM: {r['model']} ({r.get('prompt_version', 'v1')})" for r in reports]
    if not any(r["extractor"] == "llm" for r in reports):
        columns.append("Local LLM")
    lines = ["# Deal extraction evaluation", "", "## Rules baseline versus local LLM", "",
             f"Gold manifest SHA-256: `{reports[0]['manifest_sha256']}`.",
             f"Split: {reports[0].get('split') or 'all documents'}. Excluded uncertain documents: {reports[0]['exclude_uncertain']}.",
             f"Scored inputs: {reports[0].get('scored_documents', 'see detailed report')} documents.", "",
             "| Metric | " + " | ".join(columns) + " |",
             "|---|" + "---:|" * len(columns)]
    for metric in METRICS:
        values = [metric_cell(report.get("metrics"), metric) for report in reports]
        values += ["Not measured"] * (len(columns) - len(values))
        lines.append(f"| {metric} | " + " | ".join(values) + " |")
    for label, key in (("median seconds per document", "median_seconds_per_document"),
                       ("total wall seconds", "total_wall_seconds")):
        values = [str((report.get("timing") or {}).get(key, "Not measured")) for report in reports]
        values += ["Not measured"] * (len(columns) - len(values))
        lines.append(f"| {label} | " + " | ".join(values) + " |")
    lines += ["", "All predictions are scored, including failed verification. Directed pair/type matching is one-to-one per document.",
              "Amount accuracy is conditional on matched edges; report its sample count alongside the percentage.",
              "This is a small curated corpus, not a representative accuracy estimate. Synthetic playback never produces model metrics.", ""]
    for column, report in zip(columns, reports):
        lines += [f"### {column}", "", f"Status: {report['status']}. Counts: `{json.dumps((report.get('metrics') or {}).get('counts', {}), sort_keys=True)}`.",
                  f"Run: `{report['run_id']}`. Provider: `{report.get('provider_mode', 'ollama')}`."
                  + (f" Cassette: `{report['cassette']}` (SHA-256 `{report['cassette_sha256']}`)." if report.get("cassette") else ""), ""]
    atomic_write(output, "\n".join(lines).rstrip() + "\n")
    atomic_write(output.with_suffix(".json"), json.dumps({"reports": reports}, indent=2) + "\n")


def benchmark(cfg, *, models=None, prompt_versions=None, exclude_uncertain=False, output=None, split="dev", resume=None):
    models = models or [cfg["deal_agent"]["model"]]
    if len(set(models)) != len(models):
        raise ValueError("Choose distinct models for comparison")
    prompt_versions = prompt_versions or [cfg["deal_agent"].get("prompt_version", "v1")]
    if len(set(prompt_versions)) != len(prompt_versions) or any(v not in PROMPT_VERSIONS for v in prompt_versions):
        raise ValueError("Choose distinct supported prompt versions")
    if split != "dev":
        raise ValueError("Benchmark comparisons use the development split")
    preflight(cfg["deal_agent"], models)
    root = cfg["_root"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    if resume:
        if not re.fullmatch(r"[0-9]{8}T[0-9]{12}Z", resume) or not (root / "eval/results" / resume).is_dir():
            raise ValueError("Supply an existing development benchmark directory name")
        stamp = resume
    directory = root / "eval/results" / stamp
    reports = []
    for extractor, model, version in [("rules", models[0], "v1"), *[("llm", m, v) for m in models for v in prompt_versions]]:
        current = deepcopy(cfg)
        current["deal_agent"]["model"] = model
        current["deal_agent"]["prompt_version"] = version
        name = "rules" if extractor == "rules" else re.sub(r"[^A-Za-z0-9_.-]", "_", model) + "-" + version
        cassette = root / "eval/cassettes" / stamp / f"{name}.json"
        report_path = directory / f"{name}.json"
        if resume and report_path.exists():
            old = json.loads(report_path.read_text())
            if (old["split"] != split or old["exclude_uncertain"] != exclude_uncertain
                    or old["manifest_sha256"] != digest((root/"eval/gold/manifest.json").read_bytes())
                    or old["status"] != "complete" or (extractor == "llm" and
                    (old["cassette_sha256"] != digest(cassette.read_bytes())
                     or old["prompt_hashes"] != {f"{stage}.txt": digest(template) for stage, template in
                        prompt_templates(version).items()}))):
                raise ValueError(f"Cannot reuse a different or incomplete benchmark: {name}")
            reports.append(old)
            continue
        prior = json.loads(cassette.read_text()) if resume and cassette.exists() else {}
        trace_dir = directory / "traces"
        if prior:
            trace_dir = trace_dir / datetime.now(timezone.utc).strftime("resume-%H%M%S%f")
        trace = Trace(trace_dir, model, run_id=prior.get("run_id"))
        with tempfile.TemporaryDirectory(prefix="roundtrip-bench-") as td:
            store = Store(Path(td) / "queue.sqlite3")
            try:
                provider = make_provider(current["deal_agent"], trace,
                                         ("resume" if prior else "record") if extractor == "llm" else "ollama",
                                         cassette if extractor == "llm" else None)
                pipeline = Pipeline(current, store, trace, provider)
                if extractor == "rules":
                    pipeline = Rules(pipeline)
                report = evaluate(pipeline, root / "eval/gold", directory / f"{name}.md",
                                  extractor=extractor, exclude_uncertain=exclude_uncertain, split=split)
                if extractor == "llm" and cassette.is_file():
                    report["cassette"] = str(cassette.relative_to(root))
                    report["cassette_sha256"] = digest(cassette.read_bytes())
                atomic_write(report_path, json.dumps(report, indent=2) + "\n")
                reports.append(report)
            finally:
                store.close()
    output = output or directory / "comparison.md"
    comparison(reports, output)
    for report in reports:
        metrics = report.get("metrics") or {}
        value = metrics.get("edge_precision")
        recall = metrics.get("edge_recall")
        print(f"{report['extractor']} {report['model']}: " +
              (f"edge precision {value:.1%}, recall {recall:.1%}" if value is not None else "Not measured"))
    print(f"Combined report: {output}")
    print(f"Committable live cassettes: {root / 'eval/cassettes' / stamp}")
    return 1 if any(r["status"] != "complete" or r["label_failures"] for r in reports) else 0
