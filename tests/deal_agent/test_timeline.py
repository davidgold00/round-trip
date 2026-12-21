import copy
import json
from pathlib import Path
import pytest
from deal_agent.timeline import as_of, baseline, evaluate, propose, report, validate

ROOT = Path(__file__).resolve().parents[2]
CASES = json.loads((ROOT / "eval/timeline/challenge.json").read_text())
GOLD = json.loads((ROOT / "eval/timeline/gold.json").read_text())
DEMO = json.loads((ROOT / "eval/timeline/walkthrough.json").read_text())


def test_scope_and_explicit_label():
    c = copy.deepcopy(next(c for c in CASES if c["id"] == "apld-building2"))
    assert propose(c)["match_id"] == "apld-02"
    assert baseline(c)["match_id"] is None
    c["current"]["source_entity"], c["current"]["target_entity"] = c["current"]["target_entity"], c["current"]["source_entity"]
    assert propose(c)["match_id"] is None
    c = copy.deepcopy(next(c for c in CASES if c["id"] == "apld-building2"))
    c["prior"][0]["deal_type"] = "chip_purchase"
    assert propose(c)["match_id"] is None


def test_no_later_or_same_day_disclosure():
    c = copy.deepcopy(CASES[0])
    for d in ("2026-11-12", "2026-11-13"):
        c["prior"][0]["published_date"] = d
        assert as_of(c)[1] == []
        assert propose(c)["match_id"] is None
        assert baseline(c)["match_id"] is None


def test_reference_date_ambiguity_and_conflict():
    c = copy.deepcopy(next(c for c in CASES if c["id"] == "apld-building2"))
    c["current"]["evidence_quote"] = "They amended the contract dated May 28, 2025."
    assert propose(c)["match_id"] is None
    c["current"]["evidence_quote"] = "They amended ELN-02 dated May 28, 2025."
    assert propose(c)["match_id"] == "apld-02"
    c["prior"][0]["announced_date"] = "2025-05-27"
    assert propose(c)["match_id"] is None


def test_no_inferred_increment_on_mixed_scope():
    result = propose(DEMO[0])
    assert result["match_id"] is None
    assert "no incremental amount" in result["amount_treatment"]
    assert "incremental_amount" not in result
    assert "No incremental $6.8B inference" in report(DEMO)


def test_unidentified_aggregate_and_new_order_abstain():
    for c in CASES:
        if GOLD[c["id"]] is None:
            assert propose(c)["match_id"] is None


def test_html_is_escaped_and_source_scheme_validated():
    c = copy.deepcopy(CASES[0])
    c["current"]["summary"] = "<script>alert('hello')</script>"
    assert "<script>" not in report([c])
    assert "&lt;script&gt;" in report([c])
    c["current"]["source_url"] = "javascript:alert(1)"
    with pytest.raises(ValueError):
        report([c])


def test_gold_not_available_to_matchers():
    c = copy.deepcopy(CASES)
    score = evaluate(c, GOLD)
    assert score == json.loads((ROOT / "eval/timeline/results.json").read_text())
    assert score["cases"] == len(c)
    assert c == CASES
    with pytest.raises(ValueError):
        evaluate(c, {**GOLD, "missing-case": None})


def test_report_does_not_overwrite_existing_data(tmp_path):
    from deal_agent.timeline import write_report
    path = tmp_path / "existing.html"
    path.write_text("existing")
    with pytest.raises(FileExistsError):
        write_report(path, "different")
    assert path.read_text() == "existing"
    with pytest.raises(ValueError):
        write_report(tmp_path / "edges.csv", "anything")
    write_report(path, "existing")


def test_source_packets_have_no_direct_overlap_with_old_corpora():
    paths = ["eval/gold/manifest.json", "eval/evidence/release-gold/manifest.json"]
    old = {d["source_url"] for path in paths for d in json.loads((ROOT / path).read_text())["documents"]}
    sources = {e["source_url"] for c in CASES for e in [*c["prior"], c["current"]]}
    assert not sources & old
    assert len(sources) == 14


def test_dashboard_exposes_both_timeline_pages():
    from html.parser import HTMLParser
    from deal_agent.guide import assets

    class Page(HTMLParser):
        def __init__(self, body):
            super().__init__()
            self.ids = set()
            self.hrefs = set()
            self.feed(body)

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if "id" in attrs:
                assert attrs["id"] not in self.ids
                self.ids.add(attrs["id"])
            if tag == "a" and "href" in attrs:
                self.hrefs.add(attrs["href"])

    index = Page((ROOT / "site/index.html").read_text())
    assert "guide/timeline.html" in index.hrefs
    assert "panel-how" in index.ids
    bodies = assets()
    demo = Page(bodies["site/guide/timeline.html"])
    challenge = Page(bodies["site/guide/timeline-challenge.html"])
    assert "timeline-challenge.html" in demo.hrefs
    assert "../index.html#how" in demo.hrefs
    assert "timeline.html" in challenge.hrefs
    for c in CASES:
        case_id = "case-" + c["id"]
        assert case_id in challenge.ids
        assert "#" + case_id in challenge.hrefs
        assert c["current"]["source_url"] in challenge.hrefs
    assert "not an independent holdout" in bodies["site/guide/timeline.html"]
    assert "No human speed trial" in bodies["site/guide/timeline.html"]


def test_saved_standalone_reports_match_generator():
    for name, cases in (("walkthrough", DEMO), ("challenge", CASES)):
        assert (ROOT / f"eval/timeline/{name}.html").read_text() == report(cases)
