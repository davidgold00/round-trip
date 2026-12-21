"""Read-only evidence timeline and conservative revision matching.

Run with an explicit review packet. This module never opens the live ledger,
calls a model, writes to the review queue, or computes an additive amount.
"""
from __future__ import annotations

import argparse
import calendar
import html
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from .reconcile import reconcile
from .models import LEGACY_TYPE

CHANGE = re.compile(r"\b(amend(?:ed|ment|ments|ing|s)?|restat(?:ed|ement|es)|"
                    r"terminat(?:ed|ion|es)|cancel(?:led|lation|ed)|"
                    r"exercis(?:e|ed|es|ing)\b.{0,65}\boption|option\b.{0,65}\bexercis(?:e|ed|es|ing)|"
                    r"previously (?:announced|disclosed)|reaffirm(?:ed|s)?|"
                    r"extend(?:ed|s|ing)?|expan(?:ded|ds|sion)|increas(?:ed|es)|revis(?:ed|ion)|"
                    r"suspend(?:ed|s)|replac(?:ed|es)|supersed(?:ed|es))\b", re.I)


def norm(s):
    return " ".join(re.findall(r"[a-z0-9]+", s.casefold()))


def mentions(text, label):
    label = norm(label)
    return len(label.split()) >= 2 and f" {label} " in f" {norm(text)} "


def mentions_date(text, day):
    d = date.fromisoformat(day)
    variants = (d.isoformat(), f"{calendar.month_name[d.month]} {d.day}, {d.year}",
                f"{calendar.month_abbr[d.month]} {d.day}, {d.year}")
    return any(mentions(text, v) for v in variants)


def relation(text):
    t = text.casefold()
    if re.search(r"\bterminat(?:ed|ion|es)\b|\bcancell?ed\b", t):
        return "termination"
    if "option" in t and re.search(r"\bexercis(?:e|ed|es|ing)\b", t):
        return "option exercise / possible mixed scope"
    if re.search(r"\bamend(?:ed|ment|ments|ing|s)?\b|\brevis(?:ed|ion)\b", t):
        return "amendment"
    if re.search(r"\brestat(?:ed|ement|es)\b|\bpreviously (?:announced|disclosed)\b|\breaffirm(?:ed|s)?\b", t):
        return "restatement candidate"
    return "other change"


def validate(event):
    for k in ("id", "source_entity", "target_entity", "deal_type", "announced_date",
              "published_date", "source_url", "evidence_quote", "summary"):
        if not isinstance(event.get(k), str) or not event[k].strip():
            raise ValueError(f"Missing or invalid {k}")
    if event.get("date_basis", "event") not in {"event", "disclosure"}:
        raise ValueError("Unknown date basis")
    if not isinstance(event.get("contract_label", ""), str):
        raise ValueError("Contract label must be text")
    announced = date.fromisoformat(event["announced_date"])
    published = date.fromisoformat(event["published_date"])
    if announced > published:
        raise ValueError("Publication precedes event")
    if event["deal_type"] not in LEGACY_TYPE:
        raise ValueError("Unsupported commitment type")
    url = urlsplit(event["source_url"])
    if url.scheme != "https" or not url.hostname or url.username or url.password:
        raise ValueError("Expected a public HTTPS source")
    value = event.get("amount_usd")
    if value is not None and (not isinstance(value, (float, int)) or isinstance(value, bool)
                              or not 0 <= value < float("inf")):
        raise ValueError("Invalid disclosed amount")


def same_pair_kind(a, b):
    return (norm(a["source_entity"]), norm(a["target_entity"]), a["deal_type"]) == (
        norm(b["source_entity"]), norm(b["target_entity"]), b["deal_type"])


def as_of(case):
    current = case["current"]
    validate(current)
    ids = {current["id"]}
    earlier = []
    for row in case["prior"]:
        validate(row)
        if row["id"] in ids:
            raise ValueError("Duplicate event IDs")
        ids.add(row["id"])
        # Same-day disclosures are not ordered within the day: exclude them.
        if (row["published_date"] < current["published_date"]
                and row["announced_date"] <= current["announced_date"]):
            earlier.append(row)
    return current, earlier


def propose(case):
    current, earlier = as_of(case)
    eligible = [p for p in earlier if same_pair_kind(p, current)]
    text = current["evidence_quote"]
    labels = [p for p in eligible if mentions(text, p.get("contract_label", ""))]
    dates = [p for p in eligible if p.get("date_basis", "event") == "event" and mentions_date(text, p["announced_date"])]
    # A specific label beats a shared contract date only if they agree.
    if labels and dates:
        matches = [p for p in labels if p in dates]
    else:
        matches = labels or dates
    candidate = None
    if CHANGE.search(text) and len(matches) == 1:
        candidate = matches[0]["id"]
        reason = "Explicit prior label or date, same directed pair and type"
    elif matches:
        reason = "Reference not unique or no explicit change language"
    elif labels or dates:
        reason = "Conflicting references; review required"
    else:
        reason = "No explicit prior commitment reference; do not infer identity"
    return {"match_id": candidate, "relation": relation(text) if candidate else "unresolved",
            "reason": reason, "related_ids": sorted(p["id"] for p in eligible),
            "amount_treatment": "REVIEW ONLY: no incremental amount or aggregate inferred"}


class Canonical:
    """Packets use canonical entity names supplied to both matchers."""
    def resolve(self, value):
        return norm(value) or None


def baseline(case):
    current, earlier = as_of(case)
    pending = [{"id": p["id"], "deal": p} for p in earlier]
    # Exact existing reconciliation logic on identical structured events and
    # identical disclosure excerpts, including its related-ID fallback.
    return reconcile(current, [], pending, Canonical())


def evaluate(cases, gold):
    if len(cases) != len(gold) or {c["id"] for c in cases} != set(gold):
        raise ValueError("Gold must cover exactly the input cases")
    details = []
    for c in cases:
        truth = gold[c["id"]]
        if truth is not None and truth not in {p["id"] for p in as_of(c)[1]}:
            raise ValueError("Gold references an unavailable prior disclosure")
        b, n = baseline(c), propose(c)
        details.append({"id": c["id"], "family": c["family"], "gold": truth,
                        "baseline": b["match_id"], "timeline": n["match_id"]})
    scores = {}
    positive = sum(d["gold"] is not None for d in details)
    for method in ("baseline", "timeline"):
        tp = sum(d[method] is not None and d[method] == d["gold"] for d in details)
        fp = sum(d[method] is not None and d[method] != d["gold"] for d in details)
        scores[method] = {"correct_links": tp, "false_links": fp,
                          "missed_links": positive - tp,
                          "abstentions": sum(d[method] is None for d in details),
                          "recall": tp / positive if positive else None,
                          "precision": tp / (tp + fp) if tp + fp else None}
    b, n = scores["baseline"], scores["timeline"]
    gap = None if n["recall"] is None else n["recall"] - b["recall"]
    return {"cases": len(cases), "families": len({c["family"] for c in cases}),
            "positive_cases": positive, "scores": scores, "recall_gain": gap,
            "numerical_gate_met": gap is not None and gap >= .20
                    and n["precision"] is not None and n["precision"] >= .95,
            "cases_detail": details}


def case_sections(cases):
    """Render review cards for both the standalone report and dashboard guide."""
    e = html.escape
    blocks = []
    for c in cases:
        current, prior = as_of(c)
        p = propose(c)
        b = baseline(c)
        cards = []
        for row in sorted(prior, key=lambda x: x["published_date"]):
            label = "Proposed match" if row["id"] == p["match_id"] else "Prior record"
            cards.append(card(row, label))
        blocks.append(f'<section class="timeline-case" id="case-{e(c["id"], quote=True)}"><h2>{e(c["family"])} · {e(c["id"])}</h2>'
                      f'<p class="status">{e(p["relation"].title())}: {e(p["reason"])}</p>'
                      f'<p>Existing matcher: {e(b["classification"])} · {e(str(b.get("match_id") or "no link"))}</p>'
                      f'<div class="columns"><div><h3>Earlier disclosures</h3>{"".join(cards) or "<p>None available</p>"}</div>'
                      f'<div><h3>New disclosure</h3>{card(current, "Current evidence")}</div></div>'
                      f'<footer>{e(p["amount_treatment"])}</footer></section>')
    return "".join(blocks)


def report(cases):
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Round-Trip · Deal timeline</title><style>'
            'body{font:16px/1.55 system-ui,sans-serif;background:#f3f5f7;color:#172935;margin:0}'
            'main{max-width:1080px;margin:0 auto;padding:28px}h1{font-size:32px;margin-bottom:6px}'
            'section{background:white;border:1px solid #d4dce1;border-radius:12px;padding:20px;margin:20px 0}'
            'h2{font-size:21px;margin:0}h3{font-size:15px;color:#475969;text-transform:uppercase;letter-spacing:.06em}'
            '.columns{display:grid;grid-template-columns:1fr 1fr;gap:18px}article{padding:14px;border:1px solid #d4dce1;border-radius:8px;margin-bottom:10px;overflow-wrap:anywhere}'
            '.match{border-left:5px solid #226c65}.status{color:#155c56;font-weight:700}small{color:#485a68}footer{background:#faf2d8;padding:12px;border-radius:6px}'
            'a{color:#135c89}blockquote{margin:12px 0;font-style:italic}@media(max-width:680px){.columns{grid-template-columns:1fr}main{padding:14px}}'
            '</style><main><h1>Deal disclosure timeline</h1><p>Read-only evidence comparison. Proposed links require review. Amounts can overlap; no financial estimate is changed.</p>'
            + case_sections(cases) + '</main></html>\n')


def card(row, label):
    e = html.escape
    return (f'<article class="{"match" if label == "Proposed match" else ""}"><small>{e(label)} · {e(row["id"])}</small>'
            f'<p><strong>{e(row["source_entity"])} → {e(row["target_entity"])}</strong><br>'
            f'{e("Event" if row.get("date_basis","event") == "event" else "Disclosure-date proxy")}: {e(row["announced_date"])} · disclosed: {e(row["published_date"])}</p>'
            f'<p>{e(row["summary"])}</p><blockquote>{e(row["evidence_quote"])}</blockquote>'
            f'<a href="{e(row["source_url"], quote=True)}" rel="noreferrer">Primary source</a></article>')


def write_report(path, content):
    # Do not overwrite unrelated files, even if an output path was mistyped.
    if path.suffix.lower() != ".html":
        raise ValueError("Report output must have an .html extension")
    if path.exists():
        if path.read_text(encoding="utf-8") != content:
            raise FileExistsError("Refusing to overwrite a different report; choose a new path")
        return
    with path.open("x", encoding="utf-8") as out:
        out.write(content)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("packet", type=Path)
    p.add_argument("--gold", type=Path)
    p.add_argument("--html", type=Path)
    args = p.parse_args()
    cases = json.loads(args.packet.read_text())
    if args.gold:
        print(json.dumps(evaluate(cases, json.loads(args.gold.read_text())), indent=2))
    else:
        print(json.dumps([{"id": c["id"], **propose(c)} for c in cases], indent=2))
    if args.html:
        write_report(args.html, report(cases))


if __name__ == "__main__":
    main()
