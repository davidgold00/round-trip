"""One-time, provenance-preserving addition of dev-only gold cases from cached filings.

Every text and evidence quote is cut by position from the cached primary filing,
so nothing is retyped. All additions join the dev split; the frozen test split is
not touched. Labels were written before any model had been run on this corpus.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from deal_agent.fetch import text_of
from deal_agent.trace import digest

ROOT = Path(__file__).resolve().parents[2]
GOLD = ROOT / "eval/gold"
VERIFIED_ON = "2026-11-10"
FULL = "Complete SEC filing text, as produced by the pipeline's own HTML text extractor (whitespace collapsed). Not an excerpt."
SECTION = "One contiguous, unedited section of the filing, as produced by the pipeline's own HTML text extractor (whitespace collapsed)."
SPAN = "Short contiguous verbatim span of the filing. Not a full document."


def edge(source, target, deal_type, amount, amount_text, quote, term=None):
    return {"source": source, "target": target, "deal_type": deal_type, "amount": amount,
            "amount_text": amount_text, "quote": quote, "term": term}


CASES = [
    # Full-length or full-section documents (item 7).
    {"id": "amazon_openai_8k_2026", "accession": "0001104659-26-021050", "company": "Amazon", "full": True,
     "scope": FULL, "full_length": True,
     "edges": [
         edge("Amazon", "OpenAI", "equity_investment", 35e9, "$35.0 billion",
              ("Amazon Sub agreed to purchase shares", "aggregate purchase price of $35.0 billion")),
         edge("Amazon", "OpenAI", "equity_investment", 15e9, "$15.0 billion",
              ("agreement to invest $15.0 billion in OpenAI", "current funding round")),
         edge("OpenAI", "Amazon", "cloud_services_contract", None, "",
              ("a commercial arrangement primarily for the provision of Amazon Web Services", "cloud services to OpenAI")),
     ],
     "ledger": {"0": "amazon__openai__equity_investment__20260227"}, "unlinked": [1, 2],
     "notes": "Item 1.01 states a $35.0B conditional commitment and a separate $15.0B agreement described as additional; do not sum. Item 8.01 states a commercial AWS arrangement with no dollar value in this filing."},
    {"id": "nebius_meta_6k_2026", "accession": "0001104659-26-027886", "company": "Nebius", "full": True,
     "scope": FULL, "full_length": True,
     "edges": [
         edge("Meta", "Nebius", "compute_purchase_commitment", 12e9, "$12 billion",
              ("These Orders have a total contract value of", "$12 billion"), "5 years"),
         edge("Meta", "Nebius", "compute_purchase_commitment", 15e9, "$15 billion",
              ("This Order has a potential total contract value of", "$15 billion"), "5 years"),
     ],
     "ledger": {"0": "meta__nebius__cloud_capacity_contract__20260316"}, "unlinked": [1],
     "notes": "Two obligations. 'Up to approximately $27 billion' is their stated total and is not a third edge. The $15B unsold-capacity order is conditional; the reviewed ledger classes it offtake_or_rpo, which the extraction taxonomy does not have."},
    {"id": "nebius_nvidia_warrant_6k_2026", "accession": "0001104659-26-026163", "company": "Nebius", "full": True,
     "scope": FULL, "full_length": True,
     "edges": [edge("Nvidia", "Nebius", "warrants_or_options", 2e9, "approximately $2 billion",
                    ("a pre-funded Class A ordinary shares purchase warrant", "approximately $2 billion"))],
     "ledger_id": "nvidia__nebius__warrants__20260311",
     "notes": "Nvidia is the purchaser paying gross proceeds for a pre-funded warrant, so money flows Nvidia to Nebius. The $0.0001 exercise price and share count are not the deal value."},
    {"id": "amd_meta_8k_2026", "accession": "0000002488-26-000045", "company": "AMD", "full": True,
     "scope": FULL, "full_length": True,
     "edges": [
         edge("AMD", "Meta", "warrants_or_options", None, "",
              ("AMD issued to Meta a performance-based warrant", "160 million shares of common stock of AMD")),
         edge("Meta", "AMD", "chip_purchase", None, "",
              ("Meta agreed to a binding commitment under the Agreement to purchase", "certain AMD Instinct GPU products")),
     ],
     "unlinked": [0, 1],
     "notes": "No deal dollar amount is disclosed. The $0.01 exercise price and $600 stock-price threshold are not deal values. Gigawatts are capacity, not USD."},
    {"id": "broadcom_google_anthropic_8k_2026", "accession": "0001193125-26-144028", "company": "Broadcom", "full": True,
     "scope": FULL, "full_length": True, "uncertain": True,
     "edges": [
         edge("Alphabet", "Broadcom", "chip_purchase", None, "",
              ("a Long Term Agreement for Broadcom to develop and supply custom Tensor Processing Units", "generations of TPUs")),
         edge("Anthropic", "Broadcom", "chip_purchase", None, "",
              ("Anthropic, beginning in 2027, will access through Broadcom", "committed by Anthropic")),
     ],
     "ledger": {"1": "anthropic__broadcom__purchase_commitment__20260406"}, "unlinked": [0],
     "notes": "Three-party collaboration with no disclosed dollar value. Anthropic accesses 'compute capacity' through Broadcom, so chip_purchase (the ledger's purchase_commitment) versus compute_purchase_commitment is a judgement call. The contractual payer is not spelled out."},
    {"id": "microsoft_openai_subsequent_10q_2025", "accession": "0001193125-25-256321", "company": "Microsoft",
     "span": ("SUBSEQUENT EVENT On October 28, 2025", "equity method investments and other income (expense), net."),
     "scope": SECTION, "full_length": True,
     "edges": [
         edge("OpenAI", "Microsoft", "cloud_services_contract", 250e9, "$ 250 billion",
              ("OpenAI has contracted to purchase an incremental", "Azure services")),
         edge("Microsoft", "OpenAI", "equity_investment", 13e9, "$ 13 billion",
              ("our $ 13 billion of total funding commitments to OpenAI", "equity method of accounting")),
     ],
     "ledger": {"0": "openai__microsoft__cloud_capacity_contract__20251029", "1": "microsoft__openai__equity_investment__20251029"},
     "notes": "Subsequent-events note. $13B is cumulative total funding commitments carried under the equity method, not a new investment. The 27 percent stake has no dollar value."},
    {"id": "nscale_related_party_s1_2026", "accession": "0001193125-26-395475", "company": "Nscale",
     "span": ("Transactions with Aker On July 31, 2025", None), "until": "Shareholders’ Agreement We are party to",
     "scope": SECTION + " Longer than one chunk, so chunking and merging are exercised. Untracked Aker, Arkon and Sandton transactions carry dollar figures and must not become edges.",
     "full_length": True, "uncertain": True,
     "edges": [
         edge("Nvidia", "Nscale", "compute_purchase_commitment", 1.2e9, "$1.2 billion",
              ("Under the NVIDIA MSA and related order forms", "for an aggregate amount of $1.2 billion")),
         edge("Nvidia", "Nscale", "warrants_or_options", 60e6, "$60,000,000",
              ("NVIDIA received warrants to acquire up to 9,476,700", "aggregate value of $60,000,000")),
         edge("Nvidia", "Nscale", "debt_or_loan", 860340000.0, "$860,340,000",
              ("NVIDIA agreed to guarantee up to $860,340,000", "facility in Ward County, Texas")),
         edge("Nvidia", "Nscale", "equity_investment", 300e6, "$300,000,000",
              ("SAFE, with a principal amount of $300,000,000", "Series C-3 preferred shares in the Company")),
         edge("Nvidia", "Nscale", "equity_investment", 477399382.46, "$477,399,382.46",
              ("NVIDIA subscribed for 23,410,920 Series C-4 preferred shares", "$477,399,382.46")),
         edge("Nvidia", "Nscale", "debt_or_loan", 1e9, "$1.0 billion",
              ("a further $1.0 billion of unsecured convertible loan notes or Non-Voting Shares", "issued in the NVIDIA Sale")),
     ],
     "unlinked": [0, 1, 2, 3, 4, 5],
     "notes": "Uncertain on purpose. The warrant is issued to Nvidia in consideration for Nvidia's guarantee, and the guarantee fits debt_or_loan only loosely. The SAFE conversion is a conversion of earlier funding, not obviously a new investment. The final $1.0B may be notes or shares."},

    # Confusable types, no-dollar deals, deals after 2026-06 (item 8).
    {"id": "amd_openai_10k_2026", "accession": "0000002488-26-000018", "company": "AMD",
     "span": ("In October 2025, we entered into a product purchase agreement with OpenAI OpCo", "exercisable through October 5, 2030."),
     "scope": SPAN,
     "edges": [
         edge("OpenAI", "AMD", "chip_purchase", None, "",
              ("a product purchase agreement with OpenAI OpCo", "6 gigawatts of AMD GPUs")),
         edge("AMD", "OpenAI", "warrants_or_options", None, "",
              ("we issued to OpenAI a warrant to purchase", "an exercise price of $0.01 per share")),
     ],
     "ledger": {"1": "amd__openai__warrants__20260204"}, "unlinked": [0],
     "notes": "Two directions from one arrangement, no disclosed deal dollars. Exercise price is not a deal value."},
    {"id": "amd_warrants_10q_2026", "accession": "0000002488-26-000076", "company": "AMD",
     "span": ("Warrants In October 2025 and February 2026", "exercisable through February 23, 2031."),
     "scope": SPAN,
     "edges": [
         edge("AMD", "OpenAI", "warrants_or_options", None, "",
              ("the Company issued warrants to OpenAI OpCo, LLC", "Meta Platforms, Inc. (Meta)")),
         edge("AMD", "Meta", "warrants_or_options", None, "",
              ("the Company issued warrants to OpenAI OpCo, LLC", "Meta Platforms, Inc. (Meta)")),
     ],
     "ledger": {"1": "amd__meta__warrants__20260506"}, "unlinked": [0],
     "notes": "Two warrant recipients in one sentence, no deal dollars. The $ 0.01 exercise price is a trap."},
    {"id": "coreweave_nvidia_equity_10q_2026", "accession": "0001769628-26-000366", "company": "CoreWeave",
     "span": ("In January 2026, we entered into a securities purchase agreement with NVIDIA Corporation", "aggregate gross proceeds of $1.0 billion."),
     "scope": SPAN,
     "edges": [edge("Nvidia", "CoreWeave", "equity_investment", 2e9, "$2.0 billion",
                    ("we entered into a securities purchase agreement with NVIDIA Corporation", "aggregate gross proceeds of $2.0 billion"))],
     "ledger_id": "nvidia__coreweave__equity_investment__20260131",
     "notes": "$87.20 is a per-share price. The April 2026 $1.0B placement in the same span names no purchaser, so it is not an Nvidia edge."},
    {"id": "coreweave_customer_commitments_10q_2026", "accession": "0001769628-26-000366", "company": "CoreWeave",
     "span": ("In May 2025, we entered into a master services agreement with OpenAI OpCo", "expect Meta to be a significant customer in future periods."),
     "scope": SPAN,
     "edges": [
         edge("OpenAI", "CoreWeave", "compute_purchase_commitment", 6.5e9, "$6.5 billion",
              ("OpenAI committed to pay us up to approximately $6.5 billion", "through May 31, 2031")),
         edge("Meta", "CoreWeave", "compute_purchase_commitment", 21e9, "$21.0 billion",
              ("Meta Platforms, Inc.", "committed to pay us up to approximately $21.0 billion")),
     ],
     "ledger": {"0": "openai__coreweave__cloud_capacity_contract__20260812", "1": "meta__coreweave__cloud_capacity_contract__20260812"},
     "notes": "Two buyers disclosed in adjacent sentences; both figures are maximums. Disclosed after June 2026."},
    {"id": "nvidia_investments_10q_2025", "accession": "0001045810-25-000230", "company": "Nvidia",
     "span": ("We expect to continue investing in strategic partnerships.", "if at all."),
     "scope": SPAN, "uncertain": True,
     "edges": [
         edge("Nvidia", "Anthropic", "equity_investment", 10e9, "$10 billion",
              ("we entered into an agreement, subject to certain closing conditions, to invest up to", "in Anthropic")),
         edge("Nvidia", "OpenAI", "equity_investment", None, "",
              ("we entered into a letter of intent with an opportunity to invest in OpenAI", "invest in OpenAI")),
     ],
     "ledger": {"0": "nvidia__anthropic__equity_investment__20251119"}, "unlinked": [1],
     "notes": "Neither sentence names the legal instrument, so equity_investment is provisional. The $5B Intel commitment involves an untracked company and is a distractor."},
    {"id": "nvidia_openai_guarantee_10q_2026", "accession": "0001045810-26-000075", "company": "Nvidia",
     "span": ("SB Energy Corp. guarantees", None), "until": "In exchange for the guarantees",
     "scope": SPAN, "uncertain": True,
     "edges": [edge("Nvidia", "OpenAI", "debt_or_loan", 105e9, "$ 105 billion",
                    ("we entered into guarantees, capped at a total of $ 105 billion", "an affiliate of OpenAI Group PBC"))],
     "ledger_id": "nvidia__openai__loan_or_guarantee__20260826",
     "notes": "Credit support given to a third-party lessor (untracked SB Energy) on behalf of an OpenAI affiliate. debt_or_loan is the closest type; other is defensible. $105B is a cap, not funded cash. Disclosed after June 2026."},
    {"id": "amazon_anthropic_financing_10q_2026", "accession": "0001018724-26-000026", "company": "Amazon",
     "span": ("In Q2 2026, we invested $ 5.0 billion in Anthropic Series G", "which reduced the amount available under the facility to $ 15.0 billion."),
     "scope": SPAN, "uncertain": True,
     "edges": [
         edge("Amazon", "Anthropic", "equity_investment", 5e9, "$ 5.0 billion",
              ("we invested $ 5.0 billion in Anthropic Series G", "nonvoting preferred stock")),
         edge("Amazon", "Anthropic", "equity_investment", 5e9, "$ 5.0 billion",
              ("investing $ 5.0 billion in Anthropic Series H", "nonvoting preferred stock")),
         edge("Amazon", "Anthropic", "gpu_backed_financing", 20e9, "$ 20.0 billion",
              ("a financing arrangement to make available to Anthropic", "not to exceed $ 20.0 billion")),
         edge("Anthropic", "Amazon", "cloud_services_contract", None, "",
              ("We also amended our commercial arrangement primarily for the provision of AWS cloud services", "AWS cloud services")),
     ],
     "unlinked": [0, 1, 2, 3],
     "notes": "Facility is tied to compute delivery milestones and drawn as convertible notes, so gpu_backed_financing (the ledger's vendor_financing) versus debt_or_loan is confusable. The $15.0B is the remaining availability, not a separate deal. Disclosed after June 2026."},
    {"id": "aws_commitment_expansions_10q_2026", "accession": "0001018724-26-000026", "company": "Amazon",
     "span": ("In Q1 2026, AWS and OpenAI Group PBC", None), "until": "Accounting Pronouncements Not Yet Adopted",
     "scope": SPAN, "uncertain": True,
     "edges": [
         edge("OpenAI", "Amazon", "compute_purchase_commitment", 100e9, "$ 100.0 billion",
              ("an expansion of the existing $ 38.0 billion", "by $ 100.0 billion over 8.0 years")),
         edge("Anthropic", "Amazon", "compute_purchase_commitment", 100e9, "$ 100.0 billion",
              ("AWS and Anthropic announced an expansion", "$ 100.0 billion over 10.0 years")),
     ],
     "ledger": {"0": "openai__amazon__cloud_capacity_contract__20260731", "1": "anthropic__amazon__cloud_capacity_contract__20260731"},
     "notes": "Incremental amounts, with 'more than' on the Anthropic figure. compute_purchase_commitment versus cloud_services_contract is confusable; both map to the same ledger type. The $38.0B is the prior commitment and must not be added. Disclosed after June 2026."},
    {"id": "nebius_commercial_424b5_2025", "accession": "0001104659-25-110025", "company": "Nebius",
     "span": ("Commercial Agreement with Meta Platforms In November 2025", "commenced in early November 2025."),
     "scope": SPAN,
     "edges": [
         edge("Meta", "Nebius", "compute_purchase_commitment", 2.9e9, "approximately $2.9 billion",
              ("The total contract value is approximately $2.9 billion", "approximately $2.9 billion")),
         edge("Microsoft", "Nebius", "compute_purchase_commitment", 17.4e9, "about $17.4 billion",
              ("the total contract value is about $17.4 billion through 2031", "through 2031")),
     ],
     "ledger": {"0": "meta__nebius__cloud_capacity_contract__20251112"}, "unlinked": [1],
     "notes": "The $19.4B is an optional expansion total and not a separate Microsoft obligation."},
    {"id": "nscale_nvidia_convertible_s1_2026", "accession": "0001193125-26-395475", "company": "Nscale",
     "span": ("On September 15, 2026, we entered into a Subscription Agreement for subscriptions in an aggregate principal amount of a minimum of $3.1 billion", "automatically upon completion of this offering."),
     "scope": SPAN, "uncertain": True,
     "edges": [edge("Nvidia", "Nscale", "debt_or_loan", 1e9, "$1.0 billion",
                    ("a further $1.0 billion of unsecured convertible loan notes or Non-Voting Shares", "issued to NVIDIA"))],
     "ledger_id": "nvidia__nscale__convertible_or_debt__20260915",
     "notes": "The $3.1B is the whole subscription and $2.1B goes to unnamed subscribers. The instrument is notes or non-voting shares as applicable, so the type is provisional."},
    {"id": "coreweave_nvidia_msa_proxy_2026", "accession": "0001769628-26-000191", "company": "CoreWeave",
     "span": ("Master Services Agreement In April 2023, we entered into a Master Services Agreement", "and related order forms."),
     "scope": SPAN, "uncertain": True,
     "edges": [edge("Nvidia", "CoreWeave", "cloud_services_contract", None, "",
                    ("we entered into a Master Services Agreement", "order forms submitted to us by NVIDIA"))],
     "ledger_id": "nvidia__coreweave__cloud_capacity_contract__20260422",
     "notes": "Amounts are payments in two separate periods and no single deal figure is stated, so amount_usd is null. cloud_services_contract versus compute_purchase_commitment is confusable."},

    # Hard negatives (item 8): tracked companies and dollars, no deal between them.
    {"id": "neg_alphabet_peers_proxy_2026", "accession": "0001308179-26-000342", "company": "Alphabet",
     "span": ("Each year, we review our peer group", "International Business Machines Corporation Nvidia"),
     "scope": SPAN, "hard_negative": True,
     "notes": "Executive-compensation peer list. Dollar thresholds are selection criteria; no transaction is described."},
    {"id": "neg_broadcom_peers_proxy_2024", "accession": "0001140361-24-009541", "company": "Broadcom",
     "span": ("Fiscal 2023 Compensation Peer Group Accenture plc", "available at such date, except as noted in footnote 2."),
     "scope": SPAN, "hard_negative": True,
     "notes": "Compensation peer table with revenue and market-capitalization percentiles. No deal between any listed companies."},
    {"id": "neg_amd_vmware_peers_proxy_2025", "accession": "0001193125-25-067170", "company": "AMD",
     "span": ("VMWare, Inc. was acquired by Broadcom Inc. on November 22, 2023.", "$176.5 billion"),
     "scope": SPAN, "hard_negative": True,
     "notes": "VMware is untracked and the acquisition is a peer-group footnote. AMD and Broadcom have no deal here; the dollars are peer medians and AMD's own figures."},
    {"id": "neg_nscale_warrant_inputs_s1_2026", "accession": "0001193125-26-395475", "company": "Nscale",
     "span": ("The following table provides quantitative information regarding certain significant inputs within the level 3 fair value measurement for the NVIDIA Non-Default Warrants", "Dividend yield \u2014 %"),
     "scope": SPAN, "hard_negative": True,
     "notes": "Fair-value model inputs only. The $ 9.57 is an equity value per share used in valuation, and the table describes no transaction."},
    {"id": "neg_nscale_stargate_uk_s1_2026", "accession": "0001193125-26-395475", "company": "Nscale",
     "span": ("On September 16, 2025, we announced a UK AI infrastructure commitment", "withdrew from the Stargate UK partnership."),
     "scope": SPAN, "hard_negative": True,
     "notes": "'Commitment' here is a partnership announcement among Nscale, Nvidia, Microsoft and OpenAI, with no payer, payee or amount, and OpenAI later withdrew."},
    {"id": "neg_amazon_carrying_value_10q_2026", "accession": "0001018724-26-000026", "company": "Amazon",
     "span": ("As of December 31, 2025 and June 30, 2026, equity investments in private companies", "on our consolidated statements of operations."),
     "scope": SPAN, "hard_negative": True, "uncertain": True,
     "notes": "Combined carrying value of holdings, not a transaction, and not attributable per investee. Uncertain because the passage does confirm that Amazon holds preferred stock in both companies, so a no-amount equity edge is arguable."},
]


def cut(text: str, start: str, end: str | None, until: str | None = None) -> str:
    i = text.find(start)
    if i < 0:
        raise ValueError(f"start not found: {start!r}")
    if until is not None:
        j = text.find(until, i)
        if j < 0:
            raise ValueError(f"until marker not found: {until!r}")
        return text[i:j].rstrip()
    j = text.find(end, i)
    if j < 0:
        raise ValueError(f"end not found: {end!r}")
    return text[i:j + len(end)]


def main():
    manifest_path, splits_path = GOLD / "manifest.json", GOLD / "splits.json"
    manifest = json.loads(manifest_path.read_text())
    splits = json.loads(splits_path.read_text())
    if {d["id"] for d in manifest["documents"]} & {c["id"] for c in CASES}:
        raise SystemExit("Cases already added; this is a one-time script.")
    index = pd.read_csv(ROOT / "data/interim/filings_index.csv").fillna("")
    for case in CASES:
        row = index[index.accession_no == case["accession"]].iloc[0]
        source = text_of((ROOT / row.local_path).read_bytes())
        text = source if case.get("full") else cut(source, *case["span"], case.get("until"))
        name = f"texts/{case['id']}.txt"
        (GOLD / name).write_text(text, encoding="utf-8")
        date = str(row.filing_date)[:10]
        document = {
            "id": case["id"], "company": case["company"], "published_date": date,
            "doc_type": str(row.form), "source_url": str(row.doc_url), "accession_no": case["accession"],
            "text_file": name, "sha256": digest(text), "relevant": bool(case.get("edges")),
            "label_uncertain": bool(case.get("uncertain")), "source_verified_on": VERIFIED_ON,
            "source_scope": case["scope"], "added_after_split_freeze": True,
            "deal_announced_after_2026_06": date > "2026-06-30" and bool(case.get("edges")),
        }
        for flag in ("hard_negative", "full_length"):
            if case.get(flag):
                document[flag] = True
        if case.get("ledger_id"):
            document["ledger_edge_id"] = case["ledger_id"]
        if case.get("ledger"):
            document["ledger_edge_ids"] = case["ledger"]
        if case.get("unlinked"):
            document["ledger_unlinked"] = case["unlinked"]
        expected = []
        for item in case.get("edges", []):
            quote = cut(text, *item["quote"])
            expected.append({
                "source_entity": item["source"], "target_entity": item["target"],
                "deal_type": item["deal_type"], "consideration_type": "unknown",
                "amount_usd": item["amount"], "amount_text": item["amount_text"],
                "term_or_duration": item["term"], "announced_date": date,
                "source_url": str(row.doc_url), "evidence_quote": quote, "confidence": 1.0,
                "rationale": "Gold label from primary filing text; see label_notes for uncertainties.",
            })
        document["expected_edges"] = expected
        document["label_notes"] = case["notes"]
        manifest["documents"].append(document)
        splits["dev_ids"].append(case["id"])
    splits["dev_ids"] = sorted(splits["dev_ids"])
    positives = sum(d["relevant"] for d in manifest["documents"])
    uncertain = sum(d["label_uncertain"] for d in manifest["documents"])
    manifest["scope"] = (f"{len(manifest['documents'])} source-backed documents: {positives} positive, "
                         f"{len(manifest['documents']) - positives} negative, {uncertain} with uncertain labels. "
                         "Includes complete filings and long sections. Many documents share sources; these are not independent observations.")
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    splits_path.write_text(json.dumps(splits, indent=2) + "\n")
    print(json.dumps({"documents": len(manifest["documents"]), "dev": len(splits["dev_ids"]),
                      "test": len(splits["test_ids"]), "positives": positives, "uncertain": uncertain}))


if __name__ == "__main__":
    sys.exit(main())
