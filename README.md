# Round-Trip AI

Round-Trip AI traces how much AI infrastructure backlog comes from customers their suppliers helped finance. When a supplier funds a customer that also buys its chips or cloud capacity, following both payments makes the dependence visible. This matters when assessing how exposed supplier demand is to a change in customer funding.

The October 5, 2026 snapshot attributes **$46.7 billion of $2.72 trillion** in disclosed backlog to that relationship, or **1.72%** centrally. Different financing and backlog assumptions span **1.39% to 18.22%**. Customer identity is the main measurement gap. Only **20.7%** of the high-backlog coverage denominator is attributable to named customers. The dashboard shows the sources and assumptions behind each figure.

## Open the dashboard

- [Dashboard](https://davidgold00.github.io/round-trip/) shows the headline, the financing network, the reviewed ledger, and the interactive stress lab.
- [AI workflow](https://davidgold00.github.io/round-trip/#how) follows a real Qwen run from source disclosure through structured extraction, a failed evidence check, repair, and review.
- [Dashboard walkthrough](docs/WALKTHROUGH.md) connects that run to what changes the published numbers and how to reproduce the work.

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
    R --> Q
    Q --> H["Reviewer confirms payment roles, terms and evidence"]
    H --> P["Apply an audited promotion to the ledger"]
    P --> D["Recompute exposure, stress and the dashboard"]
```

The model proposes evidence to read and relationships to verify. The review boundary is what makes those proposals usable for research. A copied quote can still support the wrong payer, instrument, or amount basis. A later filing can restate a commitment the ledger already tracks. The workflow gives a reviewer the source, quote, failed checks and potential matches before publication.

Read the [implementation map](docs/04-deal-agent.md#implementation-map), [recorded trace](docs/TRACE_EXAMPLE.md), and [development results](eval/RESULTS-dev.md). The [research docs](docs/README.md) cover the financial methods and design decisions.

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
| Inspect the combined filing, news and agent review inbox | `python -m deal_agent inbox` |
| Propose deals from bundled sources using Ollama | `python -m deal_agent run --source news` |
| Compare rules and prompt variants on development data | `make agent-bench AGENT_BENCH_ARGS="--models qwen2.5:7b-instruct --prompt-versions v1 roles span"` |
| Rebuild from the reviewed ledger | `python -m deal_agent publish` |
| Run the test suite | `make test` |

Live inference uses a downloaded model over loopback. Start [Ollama](https://ollama.com/download) and run `ollama pull qwen2.5:7b-instruct` before the live commands. The [agent guide](docs/04-deal-agent.md) includes a one-source run and the approval, application and publication commands. The [evaluation guide](docs/05-evaluation.md) explains the corpora, the original rules comparison and how to replay the published 15-passage model run.

For new public sources, copy `.env.example` to `.env`, set your SEC contact and run `make refresh`. The manual [refresh workflow](.github/workflows/refresh.yml) takes the same contact from the `SEC_USER_AGENT` repository secret. Its schedule is disabled.

## Read the results

- **Exposure** weights named customer commitments by the supplier's share of their documented funding. Evidence tiers, conditionality and backlog assumptions change the range. [Metrics methodology](docs/03-metrics-and-stress.md)
- **Stress lab** propagates a hypothetical funding shock through purchase commitments. Change pass-through to see how strongly the modeled result depends on how customers respond to a funding shortfall. [Stress methodology](docs/03-metrics-and-stress.md#stress-test)
- **Source coverage** determines which relationships can be measured. Oracle and Broadcom disclose backlog without naming the relevant buyers. Nvidia and AMD lack a comparable product-backlog denominator in this snapshot. [Source and ledger guide](docs/02-data-and-ledger.md)
