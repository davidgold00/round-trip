# Dashboard walkthrough

A supplier can fund a customer that later contracts to buy its chips or cloud capacity. Following both payments turns that arrangement into something an analyst can inspect and measure. Run `make serve` for the bundled dashboard, or open the [hosted dashboard](https://davidgold00.github.io/round-trip/).

## Five minutes

1. **Headline.** The October 5, 2026 snapshot estimates $46.7 billion of $2.72 trillion in supplier-financed backlog, or 1.72%. The 1.39% to 18.22% range reflects financing and backlog assumptions. About 79% of the high-backlog coverage denominator lacks a named buyer. Open **Show sources** to see the reviewed relationships and use **Money flow** to follow payments in both directions.
2. **AI workflow.** Follow the recorded Microsoft → OpenAI case. OpenAI said Microsoft was investing $1 billion. Local Qwen triaged the text as relevant and proposed an equity investment. The number matched the source, but the amount-text field said “one billion” and the quote said “$1 billion”. The one repair repeated the mismatch. The proposal stayed pending. [Recorded evidence and checks](TRACE_EXAMPLE.md)
3. **Review & news.** Open the recorded review item to see the original quote, amount, checks and reconciliation. The earlier $1 billion and a later $13 billion cumulative disclosure need to be compared before any amount can be approved. An approval exports reviewed terms. Applying the export and rebuilding publishes the effect. The recorded example contributes $0.
4. **Development evaluation.** The same 15 saved passages yielded 3 correctly matched edges out of 9 Qwen proposals and 1 out of 12 rules proposals. There were 10 expected edges. Matching requires the payer, recipient and instrument to agree. Failed verification stays in the score. [Development scorecard](../eval/RESULTS-dev.md)
5. **Stress lab.** Choose the 50% lab funding shock and move pass-through from 60% to 80%. The comparison shows how an assumption about reduced purchases changes modeled backlog at risk.

After running `make setup` in the project environment, use these commands to inspect the exact recorded path from the terminal.

```bash
make demo
make explain ID=a_81cddd0804260229a87a
```

The replay uses a temporary SQLite queue and the three saved responses. Its trace includes the raw model output, verification, retry and reconciliation. To see what opens a fresh model call or commits a review decision, follow the code in the [implementation guide](04-deal-agent.md#implementation-map).

## Go deeper

| Question | Where to look |
|---|---|
| Which parts use AI and which use Python? | [System diagram](../README.md#how-the-system-works) and [implementation map](04-deal-agent.md#implementation-map) |
| What makes a proposal publishable? | [Human review and publication](04-deal-agent.md#human-review-and-publication) |
| How does a financing row change attributed backlog? | [Attribution and stress methodology](03-metrics-and-stress.md) |
| How were models measured? | [Evaluation design and replay](05-evaluation.md) |
| Why keep the failed check and retry? | [Recorded trace](TRACE_EXAMPLE.md) and [development error analysis](../eval/ERROR_ANALYSIS.md) |
