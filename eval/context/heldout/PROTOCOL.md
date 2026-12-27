# Frozen additional-family diagnostic

Frozen implementation: commit 9e15c75f255ed1dd2652b45050a930fd5e21c16b,
`deal_agent/context_probe.py` SHA-256
`f9c9791500af7fa277c33bc716c1d0f6248f44ee7e17fe0574e24e24c911d37e`.

Selection and annotation before evaluation: targeted SEC search for 2026 reported
AI infrastructure financing and warrant cases; retain the first ten retrieved
primary report URLs with full inline CIK and registered name (HTTP 200). For each
retain the first relevant distinct financing family in the search excerpts that
is not the previously examined IREN/NVIDIA, IREN/Microsoft, Cerebras/OpenAI,
CoreWeave equipment-lease/DDTL 5.0 or IREN Mackenzie transaction, nor an existing
gold/timeline family. Include negative traps with unknown counterparties,
administrative agents, consolidated subsidiaries and undrawn commitments rather
than filtering them out. Include two additional unambiguous historical debt
families identified while reading Hut's debt note. This is targeted, not random,
single-reviewer annotation, not blind independent human review. Multiple Hut
families share one source, and Corvex facilities share a parent but differ in
legal borrower and issuance date. None of these were used to author the rules.

Annotation target: an amount-bearing funding relationship between named legal
parties, including initial funded principal or issued debt principal and
explicit investment rights ceilings. Do not label a facility maximum as funded
principal, assign an aggregate draw to one initial lender when other lenders
are possible, infer a parent is the borrower, use a per-share strike as proceeds,
or identify an anonymous lender. Negative means there is no exact target
relationship supported by this packet, not that no transaction exists. Broader
outside-ledger legal parties intentionally probe registry limits; no implication
that these are round-trip exposure or should enter the ledger. Historical
principal is not current exposure. Separate the amount basis from the value.

Use one contiguous paragraph anchor plus at most one adjacent paragraph per
packet, max 10,000 characters per arm, same fixed case denominator. Run the
unmodified existing registry/filter, expanded registry alone, and context
adapter. For apples-to-apples deterministic comparison, apply the same frozen
narrow proof function to admitted packets in each arm (not the full old model).
Report referral admission recall/precision separately from exact relationship,
amount, basis verification recall/precision; precision undefined when no
proposals. No actual model run or claim of model uplift from this diagnostic.
Do not tune or change code after observing the test. Full-file CIK/registrant,
SHA and paragraph coordinate checks are independent of the limited runtime
issuer registry: out-of-registry files deliberately remain out of registry.

Before inference, the supplemental Hut Q1 filing confirmed that the FalconX borrower is a named subsidiary, not the consolidated parent. The Q3 packet cannot establish that legal identity; the corrected abstention label was finalized and re-hashed before the first prediction.
