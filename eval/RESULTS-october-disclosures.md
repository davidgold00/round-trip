# Exploratory full-disclosure evaluation

Run December 1, 2026. Three full issuer releases absent from the published development corpus. The [frozen specification](evidence/october-disclosures.json) defines the split, two expected relationships, amount-basis requirements and overlap controls. OpenAI and SoftBank’s related disclosures stayed in the same test. The test kept the same v1 prompt throughout. It measured extraction on these three documents and did not measure reviewer time.

| Local model | Completed documents | Correct proposals | Expected edges recovered | Full amount-basis and overlap credit | Evidence verification |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen 2.5 1.5B Instruct, v1, 4,096-token context | 3 of 3 | 0 of 1 | 0 of 2 | 0 of 2 | 0 of 1 |
| Qwen 2.5 7B Instruct, v1, 8,192-token context | 0 of 3 | Unscored | Unscored | Unscored | Unscored |

The 7B model reached the configured 300-second request timeout on each disclosure. The 1.5B model ran on the same frozen test with temperature 0 and seed 42. It rejected the OpenAI $122B round and the SoftBank tranche at triage. It admitted Anthropic Series H, proposed an unsupported Anthropic-to-Nebius financing edge, and repeated the absent counterparty and non-verbatim quote on repair. It missed the $5B Amazon Series H participation. The OpenAI negative control produced no proposal. There were no approvals or changes to the ledger.

The full issuer article body was extracted with BeautifulSoup by selecting the article, then the main element, then the body. Whitespace was normalized through the existing text extractor. The SHA-256 values of the inputs were:

| Source | Characters | SHA-256 |
| --- | ---: | --- |
| OpenAI March round | 9,170 | `83fb876fe61a4c321fd818fcc433c304ccd7d40c3881e0f8f3e203f716e2d42c` |
| SoftBank October tranche | 2,830 | `6e8f4edd13a411948fb29f969eb70667c051f8404ca993f004b6b13d10fd6d22` |
| Anthropic Series H | 4,563 | `895b4245da29f1346a2fb84bc2f01ce854fb0cd6544df2b233f37ef7da2164af` |

The [published scored development replay](RESULTS-dev.md) keeps its original 15 passages, model, prompt and matching rules. This small exploratory run used a different model size and source split. Each count describes the corresponding run.
