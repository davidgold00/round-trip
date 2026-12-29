import copy
import json
from pathlib import Path
import pytest
from deal_agent.context_probe import issuer,legal_company,window,proof,verify_claim,run

CHALLENGE=json.loads(Path("eval/context/challenge.json").read_text())
GOLD=json.loads(Path("eval/context/gold.json").read_text())
def case(id):return copy.deepcopy(next(c for c in CHALLENGE if c["id"]==id))

def test_url_cik_mismatch():
    c=case("iren_nvidia_rights")
    c["source"]["cik"]="0001769628"
    assert issuer(c["source"]) is None
    assert proof(c) is None

def test_group_definition_not_legal_parent():
    assert legal_company(case("coreweave_lease")["source"]) is None
    assert proof(case("iren_cloud_group")) is None
    assert proof(case("coreweave_subsidiary")) is None
    assert proof(case("iren_subsidiary")) is None

def test_conditional_ceiling_and_exact_verifier():
    c=case("iren_nvidia_rights")
    p=proof(c)
    assert p["basis"]=="conditional ceiling"
    assert verify_claim(c,p)
    for k,v in [("basis","funded"),("url","https://example.org"),("relationship",["IREN Limited","Nvidia","warrants_or_options",2100000000]),("quote","invented")]:
        bad=copy.deepcopy(p);bad[k]=v
        assert not verify_claim(c,bad)

def test_context_bound_and_budget():
    c=case("iren_nvidia_rights")
    c["paragraphs"].append({"index":9999,"text":"irrelevant"})
    assert "irrelevant" not in window(c,True)[1]
    c["paragraphs"][0]["text"]="x"*10001
    with pytest.raises(ValueError):window(c,True)

def test_same_registry_control_and_frozen_results():
    r=run(CHALLENGE,GOLD)
    assert r["positive_packets"]==3
    assert r["baseline_positive_admitted"]==0
    assert r["registry_only_positive_admitted"]==r["context_positive_admitted"]==3
    assert r["narrow_rule_exact"]==3
    assert r["rule_proposals"]==3
    assert r["model_gate"].startswith("not evaluated")
