# Context-aware deal extraction: research diagnostic

## Decision

Keep the published ledger, exposure and existing extractor unchanged. A bounded
context adapter is available for research, but the promotion gate has **not been
evaluated**. The current filter already adds the filer from metadata; an issuer
need not be named twice. Adding a verified research-only filer registry, rather
than context itself, explains the admission gain in this diagnostic.

| Curated evidence packets | Existing registry and filter | Expanded research registry, same filter | Context adapter |
|---|---:|---:|---:|
| Eligible target positives admitted | 0/3 | 3/3 | 3/3 |
| Negative packets admitted | 0/5 | 2/5 | 2/5 |

The narrow deterministic verifier returned three correct relationship-and-amount
proposals and no false proposals. Two are repeated evidence for one loan, so there
are only two distinct positive deal families. The rules were implemented after
viewing these source excerpts. These are regression checks, **not** an independent
holdout, an LLM performance result, or evidence of improved extraction precision.

## What is new

SEC URL CIK, inline CIK and registered entity name are checked against a separate
research registry. Standalone explicit legal-parent definitions may resolve
"the Company"; terms that include subsidiaries are not used to infer parent
liability. Evidence is adjacent to the anchor (at most one paragraph on either
side); both arms have a 10,000-character evidence budget. Unnamed financing
parties, administrative agents, subsidiaries, group-level services, and
unsupported relationship/amount combinations abstain. For this narrow probe,
only funded principal and investment-rights ceilings are accepted; a maximum
exercise proceeds figure is not treated as cash already funded. An optional
local model can propose a strict structured extraction, but the verifier requires
an exact source URL, directed identity, instrument, amount and verbatim supporting
quote. No candidate is written to the queue, ledger or dashboard.

## Run

From the repository root, install the pinned dependencies in a local environment.

    python -m deal_agent.context_probe

Compare the output with [saved results](../eval/context/results.json).
[Challenge](../eval/context/challenge.json) contains four real SEC source URLs,
verified original HTML SHA-256, inline CIK/name, defined-term and paragraph
coordinates; [gold](../eval/context/gold.json) records single-annotator diagnostic
labels. Original full HTML is not redistributed. Source retrieval on Dec 27,
2026 returned HTTP 200 for all four URLs; verify_snapshot checks the exact
downloaded bytes, filing metadata and packet text. Source files are public SEC
filings and may later change. No new canonical nodes are published. To check the original bytes before replay, save each source as its 18-digit accession plus .htm under a local directory and use `--source-dir PATH`.

Optional actual local inference (requires a local Ollama model; no cloud fallback):

    python -m deal_agent.context_probe --local-model-traces eval/context/traces

The comparison permits at most one call per admitted packet per arm. Actual
calls and input lengths differ with admission; the returned records and trace
must be inspected. This is not a comparable measured inference-cost result yet.
No installed/running local model was available for this study. Do not report
scripted responses as model accuracy.

## Next evaluation before any production change

Freeze independent new filing families before tuning, with reviewers blinded to
model outputs and explicit labels for legal counterparties, direction,
instrument, amount and basis. Include negatives with third-party agents, parent
versus subsidiary, indirect affiliates, conditional ceilings, repeated
commitments, and relevant claims beyond the current watchlist. Use whole-filing
chunking with the production 10,000-char/1,200-overlap settings and the same
registry in baseline and challenger; separately report each registry-expansion
effect. Fix a common per-document token and call budget including retries.
Report actual model recall, precision, abstentions, unsupported amounts,
latency/tokens and family-cluster uncertainty; require at least +20 percentage
points of exact directed relationship recall and 90% precision without a material
increase in the inference budget. Require human confirmation of all material
terms. The eight hand-curated excerpts do not satisfy that gate.

## Additional unseen-family check (same frozen method)

After fixing the implementation at commit `9e15c75`, a second, separately
locked [protocol](../eval/context/heldout/PROTOCOL.md) selected 12 distinct
financing families from ten additional real SEC filings. Two packets support
exact named-party historical principal; ten are abstention traps. All ten
original HTML files returned HTTP 200 and their SHA-256, inline CIK, registered
name and paragraph coordinates were verified without changing the runtime registry.

| Same 10,000-character budget | Admission TP / FP / FN | Exact TP / FP / FN | Exact recall | Exact precision |
|---|---:|---:|---:|---:|
| Existing registry/filter | 0 / 0 / 2 | 0 / 0 / 2 | 0% | Undefined |
| Research registry only | 0 / 0 / 2 | 0 / 0 / 2 | 0% | Undefined |
| Context adapter | 0 / 0 / 2 | 0 / 0 / 2 | 0% | Undefined |

All three arms abstain, which misses both supported cases. No extra context gain
is demonstrated; zero proposals cannot establish 90% precision. The targeted,
single-reviewer set contains mostly out-of-registry issuers and both positives are outside the frozen registry. It is a stress test of admission coverage, not a fair within-registry context comparison or a robust estimate of extraction accuracy. It is distinct from the curated development packets, but is not
independent human annotation. The exact result uses the *same narrow proof*
after each arm's admission, not a run of the original LLM. No model inference
was run for this follow-up. The base resolver remains frozen.

Reproduce with:

    python -m eval.context.heldout.replay

For the authoritative source check, add `--source-dir PATH` with each original
filing named by its 18-digit accession plus .htm. The stored [freeze manifest](../eval/context/heldout/freeze.json)
binds the source packet, annotation and protocol; [replay output](../eval/context/heldout/results.json)
contains all per-case outcomes. The independent full-filing model promotion
criterion remains unmet and untested.
