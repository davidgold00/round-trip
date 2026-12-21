# Revision matching challenge

The goal is exact single-prior-record retrieval, not new-edge extraction.
Each packet has the same canonical directed parties, type and current
excerpt for both methods. The original matcher receives the prior records
through its normal pending-deal input. The challenger additionally uses a
transcribed earlier contract identifier; it matches that identifier or the
earlier event date against the same source excerpt. Fields and excerpts
were manually prepared from the linked primary documents, not model output.
Amounts that are not relevant or not individually known are null; no amount
is treated as a commitment change. Publication dates govern eligibility.
When the precise event day is not known, the filing date is explicitly
marked as a proxy and cannot serve as prior-date match evidence.

The packets are a purposive, new-family challenge set, not a representative
sample or independently scored blind holdout. No source URL in
`challenge.json` occurs in the two existing gold manifests. Contract family,
not the filing itself, is the unit for distinguishing development and
challenge material; decisions within a family are correlated. The Meta
walkthrough is excluded because the earlier project already examined its
later disclosure. The proposed rules and +20 percentage-point recall / at
least 95% precision numerical thresholds were established before scoring;
examples were collected in the same work session, including earlier
discovery, and the results are exploratory.

A positive is a case where one specific earlier record can be identified from
the sources. A negative is a separate order or a disclosure that does not
identify one exact prior record. Null is not proof of no relationship; it
requires review. Neither matcher gets the label file. Exact single-link
accuracy is the only scored endpoint; type hints, dollar effects, and human
review time are not scored. The original matcher already returns related IDs
that may be useful to a human, even if it does not select an exact match.

## Label rationales

| Case | Gold | Source rationale |
|---|---|---|
| fermi-amendment | fermi-base | October amendment explicitly references the named lease disclosed in August. |
| fermi-termination | fermi-base | November termination concerns that same lease; October amendment and termination published together, so no ordering within the filing is assumed. |
| riot-option | riot-base | April amendment exercises a portion of the option in the named earlier AMD lease. |
| apld-building2 | apld-02 | Parent lease for Building 2 explicitly named; separate Building 3 lease is a distractor. |
| apld-building3 | apld-03 | Assignment identifies the Building 3 lease separately from Building 2. |
| cipher-restatement | cipher-original | November amendment and restatement explicitly refers to the prior Fluidstack lease. |
| cipher-later-amendment | cipher-restated | September 2026 amendment refers to the same Barber Lake lease as the prior restated lease; it changes terms, not simply a new customer agreement. |
| wulf-new-contract | null | CB-5 is a third lease, not a revision of CB-3 or CB-4. |
| wulf-multi-contract-ambiguous | null | The excerpt reports an aggregate adjustment to two leases, without specifying which IDs. A single-link target is not warranted. |
| sharon-restated-basis | sharon-nvidia-base | Later disclosure explicitly describes the previously disclosed NVIDIA compute collaboration, without disclosing a clean fixed total. |

All excerpts are short spans of the linked public filings. Summaries are
separate curator notes. Entity names are canonicalized at the parent-company
level in both methods, with specific buildings/subsidiaries retained in the
summaries and identifiers. A parent-level match is not sufficient to
determine legal obligor or counterparty.

## Files

- [walkthrough.json](walkthrough.json): known Meta / CoreWeave example.
- [challenge.json](challenge.json): as-of packets with source links.
- [gold.json](gold.json): exact link labels, kept separate from inputs.
- [results.json](results.json): deterministic scored output.
- [walkthrough.html](walkthrough.html) and [challenge.html](challenge.html):
  saved offline HTML report files. Download or open locally to see the cards.
