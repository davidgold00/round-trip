# Round-Trip AI

Round-Trip AI traces how much AI infrastructure backlog comes from customers their suppliers helped finance. When a supplier funds a customer that also buys its chips or cloud capacity, following both payments makes the dependence visible. This matters when assessing how exposed supplier demand is to a change in customer funding.

Microsoft and Amazon account for all **$51.89B** of modeled proportional attribution in the revised October 5, 2026 snapshot. That is **1.91%** of **$2.718T** in tracked backlog across eight suppliers. This model can assign **19.66%** of that backlog to named buyers. [Financial audit and revision bridge](docs/FINANCIAL_AUDIT.md)

**What the estimate means.** For each measurable buyer–supplier pair, the model multiplies the weighted purchase commitment by the share of the buyer's documented financing attributed to that supplier, subject to backlog caps. [Calculation details](docs/03-metrics-and-stress.md#attribution) It does not trace how individual dollars were spent. The 19.66% figure is named-buyer coverage, not a confidence level; backlog outside that coverage is unmeasured, not necessarily unexposed.

## Start here: one project, one branch

All published research, the extraction agent, evidence checks, timeline, reproducible evaluations and dashboard are in `main`.

| Explore | What it shows |
|---|---|
| [Live research dashboard](https://davidgold00.github.io/round-trip/) | Exposure, source-backed deal ledger, financing network and stress tests |
| [AI workflow](https://davidgold00.github.io/round-trip/#how) | Recorded Qwen extraction, failed evidence check, repair and human review |
| [Deal disclosure timeline](https://davidgold00.github.io/round-trip/guide/timeline.html) | Compare earlier and newer SEC disclosures without assuming incremental exposure |
| [Timeline challenge replay](https://davidgold00.github.io/round-trip/guide/timeline-challenge.html) | Ten real-filing decisions with exact excerpts and links |
| [Local agent and reviewer guide](docs/04-deal-agent.md) | Run fresh model inference, inspect candidates, approve and rebuild |
| [Evaluation and limitations](docs/05-evaluation.md) | Development results, comparisons and reproducibility |

The public dashboard shows saved model responses and read-only evidence; fresh model inference and review run locally with Ollama. [Dashboard walkthrough](docs/WALKTHROUGH.md)

To open the bundled dashboard offline, serve it with Python 3.12 and Make. This step uses the standard library and committed data.

```bash
make serve
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). Use `make serve PORT=8766` if the default port is occupied. The hosted dashboard serves the static `site/` directory from `main`.

## How the system works

```mermaid
flowchart TD
    S["SEC filings, company releases and stored news"] --> A["Cache and chunk source text"]
    S --> R["Filing rules and news tags"]
    A --> T["Keyword filter and local model triage"]
    T --> X["Local model returns a structured deal"]
    X --> V{"Python checks quote, amount, entities and URL"}
    V -->|Failure| B["One model repair and deterministic recheck"]
    V -->|Pass| C["Compare against existing deals"]
    B --> C
    C --> Q["Pending review"]
    Q --> L["Read-only timeline when a prior deal may overlap"]
    L --> H
    R --> Q
    Q --> H["Reviewer confirms payment roles, terms and evidence"]
    H --> P["Apply an audited promotion to the ledger"]
    P --> D["Recompute exposure, stress and the dashboard"]
```

The model proposes evidence to read and relationships to verify. The review boundary is what makes those proposals usable for research. A copied quote can still support the wrong payer, instrument, or amount basis. A later filing can restate a commitment the ledger already tracks. The workflow gives a reviewer the source, quote, failed checks and potential matches before publication.

**What the AI adds.** On a 15-passage development set, the local Qwen model recovered 3 of 10 expected relationships versus 1 of 10 for the original rules. Only 3 of its 9 proposed relationships matched the expected set. That's evidence for a complementary way to find leads, not an accuracy estimate on unseen filings. The published exposure still comes from the reviewed ledger, not model output. [Development scorecard](eval/RESULTS-dev.md)

**Reconciliation adds a separate safeguard.** The timeline compares dates, contract identifiers and directed parties against earlier public disclosures. On a curated ten-case challenge, it retrieved 5 of 8 exact prior links versus 1 of 8 for the existing matcher, with no false links among the five proposals. This is not an independent holdout, proof of 95% future precision, or an incremental LLM gain. The published ledger is unchanged. [Timeline method and results](docs/deal-timeline.md)

**Research extension: issuer context and coverage.** A [separate diagnostic](https://github.com/davidgold00/round-trip/pull/3) tested explicit issuer identity and adjacent source evidence. The current publisher-aware filter admitted none of three positive curated packets; expanding a research registry admitted all three, with no incremental admission gain from context. A frozen scope stress test of 12 additional financing families missed both positives, which were outside the registry (0% recall; precision undefined because no proposals were made). This exposes a coverage limitation, not a demonstrated context-extraction gain. The local model was unavailable for this evaluation; the +20 percentage point recall and 90% precision gate remains untested. Main extraction logic, ledger and exposure are unchanged.

Read the [implementation map](docs/04-deal-agent.md#implementation-map), [recorded trace](docs/TRACE_EXAMPLE.md), and [development results](eval/RESULTS-dev.md). The [research docs](docs/README.md) cover the financial methods and design decisions.

### Separate context diagnostic

[Issuer context and legal-role diagnostic](docs/context-extraction.md) tests a research-only registry and bounded filing evidence. Registry expansion explains the observed admission gain; no independent model extraction gain has been demonstrated. No ledger or published results changed.

## Run the agent

Set up the pinned dependencies once. Install Node.js to include the JavaScript/Python stress parity tests.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
make setup
```

| Task | Command |
|---|---|
| Replay three real Qwen responses offline in a temporary queue | `make demo` |
| Read the raw responses, checks, retry and final status | `make explain ID=a_81cddd0804260229a87a` |
| Replay disclosure matching on real filings | `make timeline` |
| Inspect the combined filing, news and agent review inbox | `python -m deal_agent inbox` |
| Propose deals from bundled sources using Ollama | `python -m deal_agent run --source news` |
| Compare rules and prompt variants on development data | `make agent-bench AGENT_BENCH_ARGS="--models qwen2.5:7b-instruct --prompt-versions v1 roles span"` |
| Rebuild from the reviewed ledger | `python -m deal_agent publish` |
| Run the test suite | `make test` |

Live inference uses a downloaded model over loopback. Start [Ollama](https://ollama.com/download) and run `ollama pull qwen2.5:7b-instruct` before the live commands. The [agent guide](docs/04-deal-agent.md) includes a one-source run and the approval, application and publication commands. The [evaluation guide](docs/05-evaluation.md) explains the corpora, the original rules comparison and how to replay the published 15-passage model run.

For new public sources, copy `.env.example` to `.env`, set your SEC contact and run `make refresh`. The manual [refresh workflow](.github/workflows/refresh.yml) takes the same contact from the `SEC_USER_AGENT` repository secret. Its schedule is disabled.

## Read the results

- **Exposure** weights named customer commitments by the supplier's share of their documented funding. Direct funding, proportional attribution and funding-linked demand answer three different questions. [Metrics methodology](docs/03-metrics-and-stress.md)
- **Stress test** holds the 50% funding shock fixed while you vary the share that cuts purchases. [Stress methodology](docs/03-metrics-and-stress.md#stress-test)
- **Source coverage** determines which relationships can be measured. Oracle and Broadcom lack quantified buyer allocations in the reviewed sources. Nvidia and AMD lack a comparable product-backlog denominator in this snapshot. [Source and ledger guide](docs/02-data-and-ledger.md)
