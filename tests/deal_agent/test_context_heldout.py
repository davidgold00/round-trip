import hashlib
import json
from pathlib import Path

from eval.context.heldout.replay import ROOT, score


def test_frozen_implementation_unchanged():
    assert hashlib.sha256(Path("deal_agent/context_probe.py").read_bytes()).hexdigest() == (
        "f9c9791500af7fa277c33bc716c1d0f6248f44ee7e17fe0574e24e24c911d37e"
    )


def test_additional_family_replay():
    result=score()
    assert result==json.loads((ROOT/"results.json").read_text())
    assert result["packets"]==12 and result["source_urls"]==10
    for arm in result["arms"].values():
        assert arm["exact"]=={"tp":0,"fp":0,"fn":2,"recall":0.0,"precision":None}
        assert arm["admission"]==arm["exact"]


def test_no_source_overlap_with_original_context():
    initial=json.loads(Path("eval/context/challenge.json").read_text())
    heldout=json.loads((ROOT/"challenge.json").read_text())
    assert {r["source"]["url"] for r in initial}.isdisjoint({r["source"]["url"] for r in heldout})
