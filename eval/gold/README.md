# Source-backed benchmark corpus

The manifest records provenance, SHA-256, expected edges, uncertainty and optional
reviewed-ledger ids. There are 49 documents: 35 positive and 14 negative, with 14
uncertain document labels. The source URL is attribution, not extra model input.

## Frozen dev/test split

`splits.json` freezes 10 test documents (40% of the 25 documents at the freeze)
and assigns everything else to dev. It was made before any model run, and sources
that overlap stay on one side. `tests/deal_agent/test_splits.py` fails if the
test membership, labels or text change. Tune only on dev. Test is scored once per
final configuration; `test_score_log.jsonl` enforces this. New documents join dev
only, so test is now a smaller share of the corpus than at the freeze.

## Additions on 2026-11-10 (dev only)

24 documents were cut by position from cached primary filings by
`add_dev_cases.py`, so no text or quote was retyped. Labels were written before any
model had been run on this corpus. Seven are complete filings or whole sections
(`full_length: true`); one is 17,079 characters and spans two chunks. Others cover
confusable deal types, deals with no dollar amount and disclosures after June 2026.
Six are hard negatives. Real hard negatives were scarce: across 617 cached filings,
sentences naming two tracked companies and a dollar figure almost always describe
a real deal, so most new negatives are proxy peer tables and valuation tables.
Saved text has whitespace collapsed, matching production input for filings.

## Original notes
Labels apply only to the saved text. Blank lines separate non-adjacent spans;
editorial attribution in the Amazon supplements is explicitly marked.

Eight cases were added in item 5: five positives and three harder negatives.
The negatives mention dollar figures and two tracked companies, but describe
separate merger challenges or government penalties, with no deal between those
companies. Three positive cases cover two deals announced after 2026-06:
AMD/Anthropic (2026-07-22) and Nscale/Anthropic (2026-08-25, disclosed in the
2026-09-18 S-1). This is a date split relative to v1 development examples, not
proof of held-out model-training data. Cases sharing a release or S-1 are
correlated. Do not quote independent-sample confidence intervals for this set.

The original set used short excerpts. The expanded set also includes longer
filing sections. These curated examples do not establish full-document accuracy. Chunking has deterministic
coverage and is also tested on source text with deliberately small windows;
that does not substitute for a full-document model benchmark.

Announced date uses the cited source's public disclosure date, which can differ
from contract execution. USD figures preserve explicit caps or instrument values,
not cash paid. Null means no precise USD value in the span. Consideration remains
unknown unless explicitly stated. Only directed pair/type and amount are scored.
Generic cloud-services and compute-capacity types are distinct in edge scoring.

The Amazon 2023 and 2024 instrument corrections include separately attributed SEC
supplements in the input itself. `label_review` records the adjudication evidence.
Microsoft 2023, Nvidia/OpenAI 2025 and the two Oracle arrangements remain uncertain.
The short Nscale/Nvidia warrant span also leaves the financial-support direction
uncertain: warrant issuance and financing direction are different conventions.
Run both inclusive and `--exclude-uncertain` comparisons before relying on scores.

```bash
python -m deal_agent eval --validate-only
python -m deal_agent eval --extractor rules
make agent-bench
```

Validation is offline. Evaluation uses a temporary database and never enqueues to
production. Synthetic cassettes test execution only and never report model metrics.
