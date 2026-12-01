"""Rebuild the October 5 revision bridge against the reviewed Git baseline."""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

import pandas as pd

from .ledger import FUNDING_TYPES, load_backlog, load_edges
from .metrics import compute, to_json
from .stress import build_network, cascade
from .util import ROOT, load_config

BASELINE = "8776e7a91928ea7dfc0ab09bf4e96a4ff2ac8d08"
CUTOFF = "2026-10-05"
BILLION = 1e9


def baseline_file(path: str) -> bytes:
    return subprocess.check_output(["git", "show", f"{BASELINE}:{path}"], cwd=ROOT)


def describe(edges, backlog, cfg):
    result = compute(edges, backlog, cfg)
    metrics = to_json(result, edges, cfg)
    return {
        "readings": {key: val for key, val in metrics["ecosystem"].items() if key != "RANGE"},
        "coverage": metrics["coverage"]["named_share_weighted"],
        "pairs": [{k: p[k] for k in ("seller", "buyer", "funding_total", "funding_from_seller",
                                    "weighted_purchase", "provenance", "attributed_usd")}
                  for p in metrics["pairs"]],
    }


def revision():
    cfg = load_config()
    cfg["project"]["as_of"] = CUTOFF
    edges = load_edges()
    backlog = load_backlog()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for name in ("edges", "backlog"):
            (root / f"{name}.csv").write_bytes(baseline_file(f"ledger/{name}.csv"))
        original = load_edges(root / "edges.csv")
        old_backlog = load_backlog(root / "backlog.csv")

    archived = json.loads(baseline_file("site/data/metrics.json"))
    archived_coverage = archived["coverage"]
    previous = describe(original, old_backlog, cfg)
    for key, reading in previous["readings"].items():
        assert reading == archived["ecosystem"][key], f"Baseline changed for {key}"
    previous["coverage"] = archived_coverage["named_share_weighted"]
    previous["coverage_denominator"] = archived_coverage["backlog_total_high"]
    current = original.copy()
    applied = set()
    bridge = []

    def step(title, previous_treatment, revised_treatment, ids, use_backlog=old_backlog):
        nonlocal current
        applied.update(ids)
        current = pd.concat([current.loc[~current.edge_id.isin(ids)], edges.loc[edges.edge_id.isin(ids)]],
                            ignore_index=True)
        result = describe(current, use_backlog, cfg)
        bridge.append({"title": title, "previous": previous_treatment, "revised": revised_treatment, **result})

    def prefixed(*prefixes):
        return set(edges.loc[edges.edge_id.str.startswith(prefixes), "edge_id"])

    step("Amazon–OpenAI funding lifecycle", "$15B funded plus conditional $0–35B. $23.75B weighted.",
         "$15B plus funded $13.7B and $21.3B in the July 10-Q. $50B weighted.",
         prefixed("amazon__openai__"))
    step("Microsoft–OpenAI funded balance", "$13B treated as fully funded.",
         "$11.9B funded in 10-K. Preserve earlier funded observations and undisbursed remainder.",
         prefixed("microsoft__openai__"))
    step("OpenAI other funding", "SoftBank $64.6B. Additive Nvidia LOI and guarantee weighted at $38.75B.",
         "Nvidia $30B priced equity commitment. Remove $100B LOI and $105B guarantee from the current funding base. Use $60B SoftBank primary, $11B co-investors from 2025 and the $12B 2026 round residual.",
         prefixed("nvidia__openai__", "softbank__openai__", "others__openai__"))
    step("Anthropic funding and overlap", "$10B Amazon funded equity, $15B remaining facility, May and February residual balances.",
         "Plus $8B note cost and $16.5B Series E/F. Preserve both Amazon tranches and the facility. Clarify residual scope and leave $10B unresolved.",
         prefixed("amazon__anthropic__", "others__anthropic__", "financial_investors__anthropic__"))
    step("Purchase terms, dates and coverage base", "Announced AWS weights, Nscale treated as definitive, coverage on high backlog.",
         "AWS original plus conditional expansions. Nscale as conditional ceiling. Supply known-by dates, use the proportional denominator for coverage.",
         set(edges.edge_id) - applied, backlog)

    revised = describe(edges, backlog, cfg)
    assert bridge[-1]["readings"] == revised["readings"]
    revised["coverage_denominator"] = revised["readings"]["CENTRAL"]["backlog_total"]

    def scenario(title, explanation, edit):
        sample = edges.copy()
        edit(sample)
        result = describe(sample, backlog, cfg)
        return {"title": title, "treatment": explanation, **result}

    def activate(sample, ids):
        sample.loc[sample.edge_id.isin(ids), "analysis_exclusion"] = ""

    def funded_only(sample):
        mask = sample.edge_type.isin(FUNDING_TYPES) & ~sample.status.eq("definitive")
        sample.loc[mask, "analysis_exclusion"] = "Undisbursed or unverified funding"

    def independent_credit(sample):
        ids = prefixed("nvidia__openai__loan_or_guarantee", "microsoft__openai__unfunded_20260729",
                       "softbank__openai__cumulative_difference")
        activate(sample, ids)
        sample.loc[sample.edge_id.eq("nvidia__openai__equity_investment__20250922"), "observation_group"] = ""

    def round_overlap(sample):
        activate(sample, prefixed("others__anthropic__hyperscaler"))
        mask = sample.edge_id.eq("financial_investors__anthropic__equity_investment__20260212")
        for col in ("amount_usd_low", "amount_usd_high"):
            sample.loc[mask, col] -= 5 * BILLION

    def reported_anthropic_terms(sample):
        amounts = {"anthropic__amazon__cloud_capacity_contract__20260731": 110,
                   "anthropic__microsoft__cloud_capacity_contract__20251118": 31.4}
        for edge_id, value in amounts.items():
            sample.loc[sample.edge_id.eq(edge_id), ["amount_usd_low", "amount_usd_high"]] = round(
                value * BILLION)

    def contract_fraction(sample, fraction):
        mask = sample.edge_id.isin(prefixed("openai__microsoft__cloud_capacity",
                                           "openai__amazon__original", "openai__amazon__expansion",
                                           "anthropic__microsoft__cloud_capacity",
                                           "anthropic__amazon__cloud_capacity"))
        sample[["amount_usd_low", "amount_usd_high"]] = (
            sample[["amount_usd_low", "amount_usd_high"]].astype(float))
        sample.loc[mask, ["amount_usd_low", "amount_usd_high"]] *= fraction

    def nominal_contracts(sample):
        ids = prefixed("openai__amazon__original", "openai__amazon__expansion",
                       "anthropic__amazon__cloud_capacity")
        sample.loc[sample.edge_id.isin(ids), "status"] = "definitive"

    alternatives = [
        scenario("Funded and completed funding only",
                 "Remove committed and contingent funding from the buyer denominator. Completed round totals remain where individual subscriptions are undisclosed.", funded_only),
        scenario("Include contingent support and unresolved OpenAI overlap",
                 "Treat the full old Nvidia LOI as additional on the model weights, include the guarantee as economic support, and use the Microsoft undisbursed and SoftBank cumulative differences.", independent_credit),
        scenario("Alternative Anthropic overlap",
                 "Reserve $5B in Series G for Amazon’s April subscription and treat the other $10B of Series H as incremental.", round_overlap),
        scenario("Reported Anthropic purchase amendments",
                 "Use $110B AWS and $31.4B Azure from September 29 news reporting on the then-confidential filing. Hold the October weighting assumptions fixed.", reported_anthropic_terms),
        scenario("Use nominal contract values",
                 "Use the full announced AWS contract inputs before any reductions for delivery terms. Contract values remain distinct from buyer RPO.", nominal_contracts),
        scenario("Assume half the weighted value remains",
                 "Halve the weighted purchases of all four featured deals as a remaining-backlog sensitivity. This is an illustrative fraction.", lambda sample: contract_fraction(sample, 0.5)),
    ]

    shock = {"OpenAI": 0.5, "Anthropic": 0.5}
    old_net = build_network(original, old_backlog, cfg)
    new_net = build_network(edges, backlog, cfg)
    return {
        "cutoff": CUTOFF, "baseline_sha": BASELINE, "previous": previous,
        "bridge": bridge, "revised": revised, "sensitivities": alternatives,
        "stress": {name: {str(pass_): {key: value for key, value in
                     cascade(net, shock, pass_, 0.5).items()
                     if key in ("ecosystem_at_risk_share", "ecosystem_at_risk_usd")}
                     for pass_ in (0.6, 0.8)} for name, net in (("previous", old_net), ("revised", new_net))},
    }


def main():
    path = ROOT / "site/data/revision.json"
    path.write_text(json.dumps(revision(), indent=2) + "\n")
    print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
