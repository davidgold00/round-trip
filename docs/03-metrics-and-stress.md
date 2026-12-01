# Metrics and stress

The October 5, 2026 vintage uses reviewed SEC filings and company disclosures. The [financial audit](FINANCIAL_AUDIT.md) gives source sections, reconciles the four material pairs and bridges to the original release.

## Attribution

Funding runs from investor or finance provider to the recipient. Purchases run from the buyer to the seller. To calculate proportional attribution, convert each purchase amount to total contract value when needed, use the midpoint of a range and multiply by its status weight. Cap weighted buyer demand at the supplier’s chosen backlog denominator. Multiply those dollars by the supplier’s share of that buyer’s weighted documented funding. Discount indirect funding terms by 0.85 per extra hop for up to six hops and cap provenance at one. Cap the sum of attributed dollars at the supplier’s denominator. Sum supplier dollars and divide by the sum of denominators.

Status weights are assumptions in [config.yaml](../config.yaml). The central weights are 1.00 for definitive and disclosed committed funding, 0.50 for conditional, 0.25 for nonbinding letters of intent, 0.60 for announced and 0.25 for media-reported amounts. The last status applies in the approved tier sensitivity where relevant. Committed funding and verified disbursement appear separately in the ledger. The issuer's contract value serves as a demand proxy where remaining buyer RPO is unavailable. Funding shares depend on which documented amounts are public, nonoverlapping and eligible.

| Reading | Mechanics | Denominator |
| --- | --- | --- |
| Direct funding | Low-end amounts and weights. Direct funding as a fraction of low-weight demand, capped at one. | High backlog choice per supplier |
| Proportional attribution | Weighted demand times the seller’s modeled share of the buyer’s weighted documented funding. | Midpoint backlog choice per supplier |
| Funding-linked demand | High-end demand and weights. A qualifying direct or indirect link counts weighted demand in full. Some direct links have an unknown dollar amount. | Low backlog choice per supplier |

The three readings can change order. Their spread comes mainly from different numerator definitions and weighting assumptions. They describe model scenarios. Buyer-specific remaining obligations, actual cash tracing and market-wide exposure require further evidence.

## Coverage and chronology

Coverage uses the proportional denominator. For each supplier, cap each weighted named purchase at that supplier’s backlog, sum them and cap the supplier’s named dollars at its denominator. Divide the sum of covered dollars by total backlog. Nebius and Nscale compare different periods and scopes, visible in the supplier details. Oracle and Broadcom lack quantified named allocations. Other suppliers may have quantified demand but no eligible same-seller funding. Nvidia and AMD lack comparable product backlog. The revised vintage has eight suppliers with positive denominators.

The backlog preference is reported RPO, reported contracted backlog, then a trailing revenue proxy if available. The model can use reviewed demand as a flagged proxy when no disclosed denominator exists. The eight current suppliers use disclosed amounts. Commercial or cloud RPO and company totals can differ, and the scenario denominators preserve that distinction. A future filing is eligible only after its public disclosure date. A newer observation in a financing lifecycle replaces the earlier version for the same component. Historical reconstructions reflect disclosure availability and a changing denominator.

## Stress test

The default shock removes 50% of the modeled documented funding of OpenAI and Anthropic. At the 60% slider setting, purchases fall 30% in the first round. At 80%, they fall 40%. The cascade then feeds supplier purchase losses back into financing until convergence. The summary shows the current modeled purchase shortfall and change from the starting assumptions on the same dashboard.

Advanced inputs include scenario selection, the strength of financing feedback and status weights applied to funding and purchase amounts. The Monte Carlo chart shows sampled-assumption outcomes for the default funding shock. The one-parameter sensitivity uses that same preset. Eisenberg–Noe models clearing of obligations against documented funding, and its net result subtracts a no-shock run under the same settings. DebtRank propagates modeled distress once per node. Their accounting bases and propagation mechanics differ. Each is a scenario rather than an estimate of default probability.

Run `make build` and `make stress` for the Python exports, `python -m deal_agent publish` for the offline site rebuild, and `make research-audit` for the revision bridge. The test suite covers lifecycle timing, buyer coverage, published metrics and browser/Python stress parity.
