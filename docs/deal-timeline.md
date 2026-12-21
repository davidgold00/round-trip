# Deal disclosure timeline

**Decision:** Before adding a newly extracted commitment, determine whether it
revises a prior commitment, represents a genuinely separate order, or is not
resolvable from the evidence. The timeline is a read-only review tool. It never
writes to the ledger or recomputes the published exposure.

## Worked example: a plausible $6.8B mistake

| Earlier disclosure | Later disclosure |
|---|---|
| [September 30, 2025 8-K](https://www.sec.gov/Archives/edgar/data/1769628/000176962825000050/crwv-20250925.htm) | [April 9, 2026 8-K](https://www.sec.gov/Archives/edgar/data/1769628/000176962826000154/crwv-20260331.htm) |
| Meta order dated September 25: up to $14.2B and an option to expand. | Meta order dated March 31: approximately $21B, combining new capacity and an earlier option exercise. |

The later document gives no breakdown between those components, nor does the
quoted sentence identify the exact previous order. Subtracting $14.2B from
$21B would assume a replacement that is not evidenced. Adding both numbers
without checking the order forms is also unsafe. The review card shows both
disclosures, flags the missing exact link, and leaves the incremental amount
unset. The existing financial estimate is unchanged.

## Replay result: better link retrieval, limited evidence

On ten source-backed decisions from six contract families outside the existing
release and expanded extraction corpora (14 different source URLs), the
timeline proposed five exact prior-record links versus one for the existing
matcher. There were eight decisions with a specific prior record and two
with no defensible single link.

| Metric | Existing matcher | Timeline |
|---|---:|---:|
| Correct exact links | 1/8 | 5/8 |
| Recall of exact links | 12.5% | 62.5% |
| Precision among proposed links | 1/1 | 5/5 |
| Incorrect proposed links | 0 | 0 |
| No proposed link | 9/10 | 5/10 |

The **50 percentage-point recall gain** clears the preset +20-point numerical
target, with no false links in this small sample. Five correct links are not
enough to establish 95% precision on future filings (a two-sided exact 95%
interval for 5/5 is approximately 48% to 100%). The sample deliberately
contains material amendments and confusing disclosures, is not randomly
sampled, and labels were assigned by one curator. Some examples were
encountered during source discovery before the rule was frozen. Treat this as
a new-family challenge replay, **not a blind independent holdout**. Independent
labeling and a larger untouched set remain prerequisites for relying on its proposals without this review safeguard.
Neither method was tested on raw complete filing extraction or timed human
review.

The missed cases are useful: a Building 3 assignment, a later renamed lease,
and a restated compute-value basis did not yield a unique explicit reference.
Two TeraWulf cases did not warrant one exact prior link: one was a separate
building lease, the other an aggregate amendment without individual IDs.
Neither was forced into the ledger. See [case labels and sources](../eval/timeline/README.md)
and [machine-readable results](../eval/timeline/results.json).

## Try the review workflow

Open the [live timeline](https://davidgold00.github.io/round-trip/guide/timeline.html)
or [all ten challenge cases](https://davidgold00.github.io/round-trip/guide/timeline-challenge.html).
Both are part of the dashboard's AI workflow. They show saved evidence without
requiring Ollama, credentials or a local installation. With `make serve`, the
same pages are available in the offline dashboard. Run `make timeline` to
recalculate the challenge score.


From a checkout with the existing project environment installed:

```sh
python -m deal_agent.timeline eval/timeline/walkthrough.json --html /tmp/deal-timeline.html
python -m deal_agent.timeline eval/timeline/challenge.json \
  --gold eval/timeline/gold.json --html /tmp/deal-challenge.html
```

Open the resulting HTML in any browser. The earlier source cards stay on the
left and the new disclosure on the right, with a proposed prior match (if
any), primary-source links, and comparison to the original matcher. The
design also works without a local language model or an API key.

For a new candidate, construct the same packet from the existing extraction
and verified historical records. Include a short exact source excerpt,
canonical directed parties, instrument type, public disclosure date, known
event date (or a clearly flagged disclosure-date proxy) and earlier contract
references transcribed from those records. The example packets show the
format. Only earlier public disclosures are eligible. A unique date or
contract label plus evidence of revision can suggest a link; ambiguity
means no proposed link. The reviewer checks the actual filing, contract
identity, conditions, scope and amount before deciding what to record.

A matching contract name is a lead, not proof that the financial amount
changed. This tool does not assign incremental amounts, approve a candidate,
or publish. The existing language-model extraction can supply a candidate
to this workflow, but the tested improvement here is deterministic
reconciliation of prepared evidence, not an incremental LLM gain. Measure
agent-assisted review separately against the identical timeline without AI
using independently adjudicated decisions and elapsed review time.
