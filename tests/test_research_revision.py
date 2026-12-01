import json

import pytest

from src.ledger import FUNDING_TYPES, load_backlog, load_edges, select_edges, tcv, weighted_amount
from src.metrics import compute, structure, to_json
from src.util import ROOT, load_config


def amazon_funding(cutoff):
    cfg = load_config()
    edges = select_edges(load_edges(), cutoff, cfg["tiers"]["headline_allowed"])
    pair = tcv(edges.loc[edges.source_node.eq("Amazon") & edges.target_node.eq("OpenAI")
                         & edges.edge_type.isin(FUNDING_TYPES)], cfg)
    return pair, weighted_amount(pair, "central", cfg).sum()


def test_amazon_additional_commitment_replaced_only_after_public_filing():
    before, weighted = amazon_funding("2026-07-30")
    assert sorted(before.amount_usd_high) == [15e9, 35e9]
    assert weighted == 23.75e9
    after, weighted = amazon_funding("2026-07-31")
    assert sorted(after.amount_usd_high) == [13.7e9, 15e9, 21.3e9]
    assert weighted == 50e9
    assert after.loc[after.amount_usd_high.eq(21.3e9), "effective_date"].item() == "2026-07-31"


def test_disclosure_date_governs_eligibility_for_edges_and_backlog():
    cfg = load_config()
    cfg["project"]["as_of"] = "2026-07-30"
    edges = load_edges()
    active = select_edges(edges, cfg["project"]["as_of"], ["T1", "T2"])
    assert not active.edge_id.str.contains("amazon__openai__funded").any()
    assert not active.edge_id.str.contains("microsoft__openai__investment_2019").any()
    assert active.loc[active.observation_group.eq("microsoft-openai-investment"),
                      "amount_usd_high"].tolist() == [11.9e9]
    result = compute(edges, load_backlog(), cfg)
    assert not result.backlog.basis.eq("contracted_backlog").any()


def test_release_export_has_reproducible_pair_arithmetic_and_coverage():
    cfg, edges, backlog = load_config(), load_edges(), load_backlog()
    payload = to_json(compute(edges, backlog, cfg), edges, cfg)
    central = payload["ecosystem"]["CENTRAL"]
    assert payload["coverage"]["backlog_total_central"] == central["backlog_total"]
    assert central["backlog_at_risk"] == pytest.approx(sum(p["attributed_usd"] for p in payload["pairs"]))
    assert len(payload["pairs"]) == 4
    for pair in payload["pairs"]:
        assert pair["funding_from_seller"] / pair["funding_total"] == pytest.approx(pair["provenance"])
        assert pair["weighted_purchase"] * pair["provenance"] == pytest.approx(pair["attributed_usd"])
    assert {s["supplier"] for s in payload["suppliers"]}.isdisjoint({"Nvidia", "AMD"})
    assert next(s for s in payload["suppliers"] if s["supplier"] == "Nebius")["coverage_before_caps"] > 1
    committed = json.loads((ROOT / "site/data/metrics.json").read_text())
    assert committed["pairs"] == payload["pairs"]


def test_public_export_omits_local_pending_agent_data(tmp_path, monkeypatch):
    from src import site_data

    monkeypatch.setattr(site_data, "SITE_DATA", tmp_path)
    payload = site_data.build()
    assert list(tmp_path.iterdir()) == [tmp_path / "ledger.json"]
    old_commitment = next(e for e in payload["edges"] if e["edge_id"] ==
                          "amazon__openai__equity_investment__20260227")
    assert not old_commitment["analysis_eligible"]
    assert old_commitment["weighted_central"] == 0


def test_cycle_export_has_a_canonical_start_and_order():
    edges, cfg = load_edges(), load_config()
    original = structure(edges, cfg)["cycles"]
    assert structure(edges.sample(frac=1, random_state=7), cfg)["cycles"] == original
    assert all(cycle["nodes"][0] == min(cycle["nodes"]) for cycle in original)
