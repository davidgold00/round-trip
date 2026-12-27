"""Read-only, bounded context research. No ledger, queue, or dashboard writes."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlparse
from .entities import Resolver
from .config import load, path_for
from .verify import dollars
from .models import Deal, Extraction, parse_json

BUDGET = 10_000
# Research-only filer registry (not a change to canonical ledger nodes).
FILER_ALIASES = {"1878848": "IREN Limited", "2021728": "Cerebras Systems Inc.",
                 "1769628": "CoreWeave, Inc."}


def issuer(source):
    """Fail closed if the SEC URL CIK, verified inline facts and registry disagree."""
    u = urlparse(source["url"])
    m = re.fullmatch(r"/Archives/edgar/data/(\d+)/\d{18}/[^/]+\.htm", u.path)
    if u.scheme != "https" or u.netloc != "www.sec.gov" or not m:
        return None
    cik = source["cik"].lstrip("0")
    if m[1].lstrip("0") != cik or FILER_ALIASES.get(cik) != source["name"]:
        return None
    return source["name"]


def legal_company(source):
    """Only explicit standalone parent definition; group terms do not imply parent."""
    name = issuer(source)
    if not name:
        return None
    definition = source["definition"].replace("“", '"').replace("”", '"')
    explicit = (re.search(r"\bCompany\s*:\s*" + re.escape(name) + r"\.", definition)
                or re.search(re.escape(name) + r'\s*\(the "Company"(?: or "[^"]+")?\)', definition))
    return name if explicit else None


def window(case, contextual):
    rows = case["paragraphs"]
    anchor = case["anchor"]
    if len({r["index"] for r in rows}) != len(rows):
        raise ValueError("Duplicate paragraph index")
    if contextual:
        rows = sorted((r for r in rows if abs(r["index"]-anchor) <= 1), key=lambda r:r["index"])
        prefix = "Verified filer definition: " + case["source"]["definition"] + "\n"
    else:
        # Existing 10k chunk may include adjacent paragraphs already; give it all
        # provided contiguous evidence and issuer metadata, not an artificial handicap.
        rows = sorted(rows, key=lambda r:r["index"])
        prefix = ""
    text = "\n".join(r["text"] for r in rows)
    if len(prefix)+len(text) > BUDGET:
        raise ValueError("Packet exceeds common input budget; refuse truncation")
    return prefix, text


def admitted(text, company, resolver, keywords, minimum):
    entities = resolver.mentioned(text)
    resolved = resolver.resolve(company or "")
    if resolved:
        entities.add(resolved)
    return len(entities) >= minimum and any(re.search(r"(?<!\w)"+re.escape(k)+r"(?!\w)", text,re.I) for k in keywords)


def proof(case):
    """Narrow, deterministic evidence patterns; not a substitute for an extractor."""
    source = case["source"]
    parent = legal_company(source)
    if not parent:
        return None
    _, text = window(case, True)
    if re.search(r"\b(?:subsidiar(?:y|ies)|the Group|administrative agent)\b", text, re.I):
        return None
    # Two supported patterns; capture exact amounts and local evidence.
    patterns = [
        (r"the Company entered into a securities purchase agreement[^.]*?with (NVIDIA Corporation)[^.]*?\.\s*Pursuant to the Securities Purchase Agreement, the Company agreed to sell[^.]*?investment rights[^.]*?gross proceeds of up to approximately (\$\s*[\d.]+ billion)", "warrants_or_options", "conditional ceiling"),
        (r"secured promissory note of approximately (\$\s*[\d.]+ billion)[^.;]*?funded by (OpenAI)", "debt_or_loan", "funded principal"),
        (r"pursuant to the MRA with (OpenAI), we received the (\$\s*[\d.]+ billion) Working Capital Loan", "debt_or_loan", "funded principal"),
    ]
    found=[]
    for pattern,kind,basis in patterns:
        for match in re.finditer(pattern,text,re.I):
            money=next(x for x in match.groups() if x.startswith("$"))
            party=next(x for x in match.groups() if not x.startswith("$"))
            values=dollars(money)
            if len(values)!=1:continue
            party="Nvidia" if party.casefold()=="nvidia corporation" else "OpenAI"
            found.append({"relationship":[party,parent,kind,int(next(iter(values)))],
                          "basis":basis,"quote":match[0],"url":source["url"]})
    return found[0] if len(found)==1 else None


def verify_claim(case, claim):
    """Exact role/type/amount/basis/source/quote; unsupported combinations abstain."""
    actual=proof(case)
    return bool(actual and claim==actual)


def run(challenge, gold):
    cfg=load(); agent=cfg["deal_agent"]
    resolver=Resolver.from_csv(path_for(cfg,"nodes_file"),agent["aliases"])
    research=Resolver(list(resolver.nodes.values())+
       [{"node":n,"ticker":""} for n in FILER_ALIASES.values() if n!="CoreWeave, Inc."],agent["aliases"])
    out=[]
    for case in challenge:
        source=case["source"]; id=case["id"]
        _, text=window(case,False)
        context, evidence=window(case,True)
        name=issuer(source)
        baseline=admitted(text,name,resolver,agent["keywords"],agent["min_entities"])
        expanded=admitted(text,name,research,agent["keywords"],agent["min_entities"])
        challenger=admitted(context+evidence,name,research,agent["keywords"],agent["min_entities"])
        candidate=proof(case) if challenger else None
        label=gold[id]["relationship"]
        out.append({"id":id,"positive":label is not None,"baseline_admitted":baseline,
                    "registry_only_admitted":expanded,"context_admitted":challenger,
                    "baseline_chars":len(text),"context_chars":len(context+evidence),
                    "candidate":candidate,"correct_exact":bool(candidate and candidate["relationship"]==label)})
    pos=sum(r["positive"] for r in out)
    preds=sum(r["candidate"] is not None for r in out)
    correct=sum(r["correct_exact"] for r in out)
    return {"scope":"exploratory curated excerpts, single annotator, no model inference",
            "rows":out,"positive_packets":pos,"baseline_positive_admitted":sum(r["positive"] and r["baseline_admitted"] for r in out),
            "registry_only_positive_admitted":sum(r["positive"] and r["registry_only_admitted"] for r in out),
            "context_positive_admitted":sum(r["positive"] and r["context_admitted"] for r in out),
            "narrow_rule_exact":correct,"rule_proposals":preds,
            "rule_precision":correct/preds if preds else None,"rule_recall":correct/pos if pos else None,
            "model_gate":"not evaluated; no independent full-filing holdout or local model available"}


def verify_snapshot(case, raw):
    """Check exact original bytes, inline filing metadata and paragraph coordinates."""
    from bs4 import BeautifulSoup
    source=case["source"]
    if not issuer(source) or hashlib.sha256(raw).hexdigest()!=source["sha256"]:
        return False
    soup=BeautifulSoup(raw,"html.parser")
    facts={x.get("name").lower():x.get_text(strip=True) for x in
           soup.find_all(attrs={"name":re.compile("EntityCentralIndexKey|EntityRegistrantName",re.I)})}
    if facts.get("dei:entitycentralindexkey")!=source["cik"] or facts.get("dei:entityregistrantname")!=source["name"]:
        return False
    paragraphs=[re.sub(r"\s+"," ",p.get_text(" ",strip=True)) for p in soup.find_all(["p","div"]) if not p.find(["p","div"])]
    try:
        return (paragraphs[source["definition_index"]]==source["definition"] and
                all(paragraphs[r["index"]]==r["text"] for r in case["paragraphs"]))
    except (IndexError,KeyError):
        return False


def model_verify(case, deal: Deal):
    """Model may suggest; the strict narrow proof owns admission, never the ledger."""
    p=proof(case)
    if not p:
        return False
    rel=[deal.source_entity,deal.target_entity,deal.deal_type.value,deal.amount_usd]
    from .verify import whitespace
    _, evidence=window(case,True)
    return (rel==p["relationship"] and deal.source_url==p["url"] and
            whitespace(deal.evidence_quote) in whitespace(evidence) and
            whitespace(p["quote"]) in whitespace(deal.evidence_quote) and
            deal.amount_usd in dollars(deal.amount_text) and
            whitespace(deal.amount_text) in whitespace(deal.evidence_quote))


def compare_local(challenge,gold,trace_dir):
    """Separate live optional model run; at most one structured call per packet/arm."""
    from .provider import Ollama
    from .trace import Trace
    cfg=load()["deal_agent"]
    provider=Ollama(cfg,Trace(trace_dir,cfg["model"]))
    diagnostics=run(challenge,gold)
    schema=Extraction.model_json_schema()
    result={}
    for arm,key in [("baseline","baseline_admitted"),("registry_only","registry_only_admitted"),("context","context_admitted")]:
        rows=[]
        for case,diag in zip(challenge,diagnostics["rows"]):
            prefix,evidence=window(case,arm=="context")
            text=prefix+evidence
            if not diag[key]:
                rows.append({"id":case["id"],"status":"not_admitted","accepted":[]})
                continue
            prompt=("Extract amount-bearing investment rights or funded principal only; "
                    "do not report unrelated amounts, loans to subsidiaries, capacity, or unnamed parties. "
                    "Use exact legal roles and verbatim quote. If ambiguous, return no edges. "
                    "Only use source URL below. Schema: "+json.dumps(schema)+"\nFiler: "+
                    case["source"]["name"]+"\nURL: "+case["source"]["url"]+"\n"+text)
            try:
                response=provider.generate(prompt,schema,"context_probe."+arm)
                deals=parse_json(response,Extraction).edges
                accepted=[d.model_dump(mode="json") for d in deals if model_verify(case,d)]
                rows.append({"id":case["id"],"status":"ok","accepted":accepted,"prompt_chars":len(prompt)})
            except (ValueError,RuntimeError) as e:
                rows.append({"id":case["id"],"status":"unavailable_or_invalid","accepted":[],"error":str(e)})
        result[arm]=rows
    return {"scope":"exploratory diagnostic only; independent extraction gate not tested",
            "model":provider.model,"arms":result,"trace":provider.trace.run_id}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--challenge",type=Path,default=Path("eval/context/challenge.json"))
    p.add_argument("--gold",type=Path,default=Path("eval/context/gold.json"))
    p.add_argument("--local-model-traces",type=Path,help="Optional actual loopback inference; write trace only to this directory")
    p.add_argument("--source-dir",type=Path,help="Verify cached original HTML named <accession>.htm before replay")
    a=p.parse_args()
    challenge=json.loads(a.challenge.read_text()); gold=json.loads(a.gold.read_text())
    if a.source_dir:
        for case in challenge:
            accession=urlparse(case["source"]["url"]).path.split("/")[-2]
            raw=(a.source_dir/(accession+".htm")).read_bytes()
            if not verify_snapshot(case,raw):
                raise SystemExit("Source integrity failed: "+case["id"])
    result=compare_local(challenge,gold,a.local_model_traces) if a.local_model_traces else run(challenge,gold)
    print(json.dumps(result,indent=2))


if __name__=="__main__":main()
