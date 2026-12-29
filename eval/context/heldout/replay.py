"""Replay the pre-labelled new-family set with the frozen implementation."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlparse
from deal_agent.context_probe import run, proof, BUDGET


ROOT = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_integrity(case, raw):
    """Verify even out-of-registry issuers; never extend the runtime registry."""
    from bs4 import BeautifulSoup
    source=case["source"]
    url=urlparse(source["url"])
    if url.scheme!="https" or url.netloc!="www.sec.gov" or (
        url.path.split("/")[-3].lstrip("0")!=source["cik"].lstrip("0")
    ) or sha(raw)!=source["sha256"]:
        return False
    soup=BeautifulSoup(raw,"html.parser")
    facts={x.get("name").lower():x.get_text(strip=True) for x in soup.find_all(
        attrs={"name":re.compile("EntityCentralIndexKey|EntityRegistrantName",re.I)})}
    if facts.get("dei:entitycentralindexkey")!=source["cik"] or facts.get("dei:entityregistrantname")!=source["name"]:
        return False
    paragraphs=[re.sub(r"\s+"," ",p.get_text(" ",strip=True)) for p in
                soup.find_all(["p","div"]) if not p.find(["p","div"])]
    try:
        return paragraphs[source["definition_index"]]==source["definition"] and all(
            paragraphs[r["index"]]==r["text"] for r in case["paragraphs"])
    except (IndexError,KeyError):
        return False


def score():
    manifest=json.loads((ROOT/"freeze.json").read_text())
    for name,digest in manifest.items():
        if sha((ROOT/name).read_bytes())!=digest:
            raise ValueError("Frozen annotation changed: "+name)
    challenge=json.loads((ROOT/"challenge.json").read_text())
    gold=json.loads((ROOT/"gold.json").read_text())
    assert len({c["id"] for c in challenge})==len(challenge)==len(gold)
    diagnostics=run(challenge,gold)
    positives=sum(g["relationship"] is not None for g in gold.values())
    def metrics(tp,fp,fn):
        return {"tp":tp,"fp":fp,"fn":fn,"recall":tp/(tp+fn) if tp+fn else None,
                "precision":tp/(tp+fp) if tp+fp else None}
    by_arm={}
    for arm,key in [("existing","baseline_admitted"),("registry_only","registry_only_admitted"),("context","context_admitted")]:
        rows=[]
        for case,diag in zip(challenge,diagnostics["rows"]):
            target=gold[case["id"]]; admitted=diag[key]
            candidate=proof(case) if admitted else None
            correct=bool(candidate and candidate["relationship"]==target["relationship"] and
                         candidate["basis"]==target["basis"])
            rows.append({"id":case["id"],"positive":target["relationship"] is not None,
                         "admitted":admitted,"candidate":candidate,"exact":correct})
        adm_tp=sum(r["admitted"] and r["positive"] for r in rows)
        adm_fp=sum(r["admitted"] and not r["positive"] for r in rows)
        exact_tp=sum(r["exact"] for r in rows)
        exact_fp=sum(r["candidate"] is not None and not r["exact"] for r in rows)
        by_arm[arm]={"admission":metrics(adm_tp,adm_fp,positives-adm_tp),
                     "exact":metrics(exact_tp,exact_fp,positives-exact_tp),"rows":rows}
    return {"packets":len(challenge),"source_urls":len({c["source"]["url"] for c in challenge}),
            "positive_packets":positives,"negative_packets":len(challenge)-positives,
            "evidence_budget_chars_per_packet":BUDGET,"gold_sha256":manifest["gold.json"],
            "arms":by_arm,"model_inference":"not run","scope":"unseen-family targeted single-reviewer diagnostic; not independent human or model validation"}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-dir",type=Path,help="Original SEC files named <accession>.htm")
    args=parser.parse_args()
    if args.source_dir:
        for case in json.loads((ROOT/"challenge.json").read_text()):
            accession=urlparse(case["source"]["url"]).path.split("/")[-2]
            if not source_integrity(case,(args.source_dir/(accession+".htm")).read_bytes()):
                raise SystemExit("Source integrity failed: "+case["id"])
    print(json.dumps(score(),indent=2))


if __name__=="__main__":main()
