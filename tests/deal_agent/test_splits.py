"""The test split is frozen. Editing it after the freeze must fail here."""
import json
from pathlib import Path

import pytest

from deal_agent import splits
from deal_agent.config import ROOT

GOLD = ROOT / "eval/gold"
# Copied by hand from eval/gold/splits.json when the split was frozen, so editing
# both the manifest and the splits file together still fails this test.
FROZEN_TEST_SHA256 = "28dd06d237ea924f4981e52b59742641b370c470c5a608cd8ac8e2aa7816470a"
FROZEN_TEST_IDS = (
    "amd_anthropic_chips_2026", "amd_anthropic_equity_2026", "coreweave_openai_2025",
    "microsoft_openai_2019", "microsoft_openai_2023", "negative_frontier_forum",
    "negative_ftc_privacy_penalties", "negative_triton_users", "nvidia_coreweave_2025",
    "oracle_openai_2024",
)


def manifest():
    return json.loads((GOLD / "manifest.json").read_text())


def frozen():
    return json.loads((GOLD / "splits.json").read_text())


def test_test_split_is_unchanged_since_the_freeze():
    assert tuple(sorted(frozen()["test_ids"])) == FROZEN_TEST_IDS
    assert frozen()["test_manifest_sha256"] == FROZEN_TEST_SHA256
    assert splits.test_subset_sha256(manifest(), FROZEN_TEST_IDS, GOLD) == FROZEN_TEST_SHA256


def test_every_document_is_in_exactly_one_split():
    splits.verify(manifest(), GOLD, frozen())


def test_freeze_met_the_required_share_and_strata():
    data = frozen()
    assert data["test_fraction_at_freeze"] >= 0.40
    for name in ("dev", "test"):
        strata = data["strata_at_freeze"][name]
        for key in ("certain_positive", "uncertain", "hard_negative", "easy_negative"):
            assert strata[key] > 0, (name, key)


def tamper_setup(tmp_path):
    data = manifest()
    (tmp_path / "texts").mkdir()
    for document in data["documents"]:
        (tmp_path / document["text_file"]).write_bytes((GOLD / document["text_file"]).read_bytes())
    return data


def test_editing_a_test_label_or_text_is_detected(tmp_path):
    data = tamper_setup(tmp_path)
    assert splits.test_subset_sha256(data, FROZEN_TEST_IDS, tmp_path) == FROZEN_TEST_SHA256
    target = next(d for d in data["documents"] if d["id"] == "oracle_openai_2024")
    target["label_uncertain"] = False
    assert splits.test_subset_sha256(data, FROZEN_TEST_IDS, tmp_path) != FROZEN_TEST_SHA256
    target["label_uncertain"] = True
    (tmp_path / target["text_file"]).write_text("changed")
    with pytest.raises(ValueError, match="changed after the freeze"):
        splits.verify(data, tmp_path, frozen())


def test_unassigned_document_is_refused(tmp_path):
    data = tamper_setup(tmp_path)
    data["documents"].append({**data["documents"][0], "id": "not_assigned"})
    with pytest.raises(ValueError, match="exactly one split"):
        splits.verify(data, tmp_path, frozen())


def test_select_returns_only_the_requested_split():
    data = manifest()
    assert {d["id"] for d in splits.select(data, GOLD, "test")} == set(FROZEN_TEST_IDS)
    assert not {d["id"] for d in splits.select(data, GOLD, "dev")} & set(FROZEN_TEST_IDS)


def test_a_configuration_is_scored_on_test_once(tmp_path):
    report = {"run_id": "r1", "extractor": "llm", "model": "m", "prompt_version": "v1",
              "cassette_sha256": "abc", "provider_mode": "record"}
    splits.guard_test_scoring(tmp_path, "key", "record", None)
    splits.record_test_score(tmp_path, "key", report)
    with pytest.raises(ValueError, match="already scored"):
        splits.guard_test_scoring(tmp_path, "key", "record", None)
    with pytest.raises(ValueError, match="already scored"):
        splits.guard_test_scoring(tmp_path, "key", "replay", "different")
    splits.guard_test_scoring(tmp_path, "key", "replay", "abc")
    splits.guard_test_scoring(tmp_path, "other", "record", None)


def test_changed_prompt_or_aliases_is_a_new_configuration():
    base = splits.fingerprint("llm", "m", {"a": "1"}, {"s": 1}, {"X": []})
    assert base != splits.fingerprint("llm", "m", {"a": "2"}, {"s": 1}, {"X": []})
    assert base != splits.fingerprint("llm", "m", {"a": "1"}, {"s": 1}, {"X": ["Y"]})
    assert splits.fingerprint("rules", "x", {}, {}, {}) == splits.fingerprint("rules", "y", {"a": "1"}, {"s": 2}, {"X": []})
