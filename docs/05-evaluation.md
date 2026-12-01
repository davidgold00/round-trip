# Evaluation

The benchmark asks whether the extractor identifies the payer, recipient and
instrument in a saved source. It scores the original rules and model outputs
with the same one-to-one directed-edge matcher. Extra proposals are false
positives, including proposals that failed verification. Amount agreement is
scored on matched edges, with tolerance of the greater of $1 and 0.1%.

## Corpus and published evidence

| Corpus | Purpose |
|---|---|
| [Frozen release corpus](../eval/evidence/release-gold/manifest.json) | The exact 25 passages behind the archived experiments. The published rules and Qwen comparison uses its 15 development passages. |
| [Expanded corpus](../eval/gold/README.md) | The default for new work. It has 49 labeled documents, including 24 development additions and seven longer complete filings or sections. |

The two sets were partitioned separately in their original workstreams. Their
dev/test assignments differ for some shared passages, including the recorded
Microsoft–OpenAI example. Keep archived scores attached to their original
partition. The expanded test partition provides a consistent regression protocol
with per-configuration score logging. Cross-partition exposure limits claims
about unseen sources. Human-review feedback excludes sources in both test sets.

On the 15-passage release development split, Qwen v1 matched **3 of 10** expected
edges and proposed **9** edges. The rules matched **1 of 10** and proposed **12**.
Those are **33.3% precision and 30% recall** for Qwen, and **8.3% precision and
10% recall** for rules. These counts measure saved development passages. The
published runs leave full-filing performance, review time savings and the effect
of later prompt variants unmeasured. [Development runs](../eval/RESULTS-dev.md)
· [Error analysis](../eval/ERROR_ANALYSIS.md)

## Replay the published Qwen run

After setup, replay reads the compressed recording and matches every request to
its saved fingerprint. It raises an error when requests or settings differ.
The evaluator uses temporary SQLite and never writes to the production queue.

```bash
python -m deal_agent eval --gold eval/evidence/release-gold --split dev \
  --model qwen2.5:7b-instruct --prompt-version v1 --provider replay \
  --cassette eval/evidence/dev/qwen-v1.cassette.json.gz \
  --output eval/results/qwen-v1-replay.md
```

`make demo` is the quickest replay and uses a single source and three saved
model responses. `make explain ID=a_81cddd0804260229a87a` prints that trace.

## Run a new comparison

```bash
python -m deal_agent eval --validate-only --strict-ledger
python -m deal_agent eval --split dev --extractor rules
make agent-bench AGENT_BENCH_ARGS="--models qwen2.5:7b-instruct --prompt-versions v1 roles span roles-span"
```

The first command verifies document hashes, evidence and ledger associations.
The second runs the deterministic baseline. The third requires a running local
Ollama instance and downloaded weights. It records model calls, scores and
per-source outputs under `eval/cassettes/` and `eval/results/`. Add
`--resume TIMESTAMP` using the corresponding results folder name to reuse
completed configurations and continue an interrupted successful prefix.

Use development for iteration. Compare results on the same input IDs and
uncertainty policy. Inspect payer, instrument and verifier errors to understand
why scores moved. The [original selection rule](history/NIGHT3.md#selection-rule-recorded-before-scoring)
records how configurations were to be compared before release scoring.
