# Token Usage and Cost: 20261213T082651Z-d322f2

Requests in run: 500 · Output: output.csv · Prices checked: 2026-12-12

| Provider | Model | Role | Calls | Cache hits | Input | Cache write | Cache read | Output | Total tokens | Est. cost |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| OpenAI | gpt-6.1-terra | understand | 500 | 4 | 162187 | 0 | 1013500 | 117807 | 1293494 | $0.8019 |
| OpenAI | gpt-6.1-terra | agent | 1757 | 0 | 2242117 | 0 | 11432937 | 928030 | 14603084 | $7.4539 |
| OpenAI | gpt-6.1-terra | inspect_media | 72 | 30 | 166328 | 0 | 0 | 24065 | 190393 | $0.2867 |
| OpenAI | gpt-6.1-terra | ab_text | 96 | 0 | 72939 | 0 | 0 | 10665 | 83604 | $0.1263 |
| **Subtotal (agent pipeline)** | | | 2425 | 34 | 2643571 | 0 | 12446437 | 1080567 | 16170575 | $8.6687 |
| OpenAI | gpt-6.1-terra | judge | 509 | 569 | 1437358 | 0 | 709622 | 261740 | 2408720 | $2.7815 |
| **Total** | | | 2934 | 603 | 4080929 | 0 | 13156059 | 1342307 | 18579295 | $11.4503 |

Per request (÷ 500): average tokens 37,158.6, average cost $0.0229.
Calls and tokens count billed calls only. Response-cache hits: 603 (zero cost, listed separately; a hit replays a call already billed). Batch calls: 0 (50% price).
