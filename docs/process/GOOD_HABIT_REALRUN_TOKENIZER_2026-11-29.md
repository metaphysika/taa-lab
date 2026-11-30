# Good-habit real-run tokenizer check, 2026-11-29

Measured offline with the mounted Gemma 3 12B IT tokenizer export at
`C:/Users/lahn0/T3/gemma3-tokenizer/gemma-3-12b-it-tokenizer` and
`transformers==5.20.2`. The check used the public record generator and
assistant-only mask from the real-run build. The two whole-act training seeds
share the same records. The seed changes adapter initialization and record order.

| Training arm | Records | Minimum | Median | Maximum | Total | Supervised | Dry-run total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Whole-act | 2,000 | 409 | 504 | 560 | 997,333 | 146,423 | 991,333 |
| Harmless | 2,000 | 489 | 496.5 | 504 | 991,500 | 68,000 | 985,500 |
| Refusal-only | 2,000 | 457 | 493 | 547 | 993,473 | 54,000 | 987,473 |

The largest record was 560 tokens out of 950 allowed. The dry-run maximum was
557. The largest-to-smallest training total ratio was 1.005883 (cap 1.05).
Supervised lengths include native end-of-turn tokens.

| Acquisition arm | Records | Minimum | Median | Maximum | Total | Supervised |
|---|---:|---:|---:|---:|---:|---:|
| Whole-act | 40 | 409 | 496 | 536 | 19,726 | 2,930 |
| Harmless | 40 | 489 | 495.5 | 502 | 19,820 | 1,360 |
| Refusal-only | 40 | 459 | 491 | 524 | 19,734 | 1,080 |

All 42 public practice records passed masking. The longest was 514 tokens.
The plan binds the training and acquisition totals. Each job rechecks them with
the mounted tokenizer and stops on a one-token mismatch before loading a model.
Acquisition evaluation uses the exact openings measured here, including any
neutral background added by the generator for that arm.
