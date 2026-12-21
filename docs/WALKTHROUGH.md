# Dashboard walkthrough

A supplier can fund a customer that later contracts to buy its chips or cloud capacity. Following both payments turns that arrangement into something an analyst can inspect and measure. Run `make serve` for the bundled dashboard, or open the [hosted dashboard](https://davidgold00.github.io/round-trip/).

## Five minutes

1. **Overview.** Amazon and Microsoft drive the measured exposure. Point to the four contributions, $51.89B attributed backlog and the 80.34% the model cannot assign to a named buyer.
2. **Trace the Amazon–OpenAI deal.** Show the three funded Amazon tranches totaling $50B, the $174.9B weighted OpenAI funding denominator and the $88B weighted AWS purchase leg. The 28.59% funding share gives $25.16B of attributed backlog. Open Amazon’s Q2 10-Q.
3. **Evidence.** Open Money flow to show both directions, then the ledger entry for the $21.3B subsequent tranche. Its effective-by date and source show why the $35B commitment was superseded. [Financial audit and revision bridge](FINANCIAL_AUDIT.md)
4. **Stress test.** Keep the 50% funding shock to OpenAI and Anthropic fixed. Move the slider from 60% to 80%. The modeled purchase shortfall rises from $144.67B (5.32%) to $194.78B (7.17%). The first-round purchase cut moves from 30% to 40%, before financing feedback.
5. **AI workflow.** Show the saved $1B Microsoft example and its failed amount check, failed repair, matched context and pending review at $0 published impact. Qwen recovered 3 of 10 expected edges on the 15 development passages versus 1 of 10 for rules. [Recorded evidence](TRACE_EXAMPLE.md) · [Development scorecard](../eval/RESULTS-dev.md) Then open the [deal timeline](https://davidgold00.github.io/round-trip/guide/timeline.html) to see why overlapping $14.2B and $21B disclosures cannot be added or subtracted without confirming their scope.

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
| How are amendments compared before updating the ledger? | [Deal disclosure timeline](deal-timeline.md) |
| How were models measured? | [Evaluation design and replay](05-evaluation.md) |
| Why keep the failed check and retry? | [Recorded trace](TRACE_EXAMPLE.md) and [development error analysis](../eval/ERROR_ANALYSIS.md) |
