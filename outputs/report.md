# CallQALens AI — call-center QA evaluation report

Data: **SYNTHETIC seeded call transcripts (no real calls, customers, or recordings; speech-to-text is upstream)** (seed 20261223). Validation 80
calls; test 160 calls across
6 scenarios. Positive class = QA issue
present (genuine check failure, or genuine PII leak, flagged by the
detector). Catching a real problem is the win being measured.

| Metric (test) | Value |
|---|---|
| Issue-detection precision | 0.891 |
| Issue-detection recall | 0.990 |
| Issue-detection F1 | 0.938 |
| Issues caught / false alarms / missed | 188 / 23 / 2 |
| Exact scorecards (all 9 checks right) | 136/160 (85.0%) |
| PII leaks caught | 15/17 |
| Mean QA score | 84.53/100 |
| Latency | 0.266 ms/call (CPU) |

## Per-check issue detection (test)
| Check | Issues in ground truth | Caught TP | False alarms FP | Missed FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| greeting | 21 | 21 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| identity_verification | 17 | 17 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| required_disclosure | 23 | 23 | 8 | 0 | 0.742 | 1.000 | 0.852 |
| resolution | 25 | 25 | 10 | 0 | 0.714 | 1.000 | 0.833 |
| escalation_handling | 17 | 17 | 5 | 0 | 0.773 | 1.000 | 0.872 |
| sentiment_trajectory | 25 | 25 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| talk_ratio | 26 | 26 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| interruptions | 19 | 19 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| pii_leakage | 17 | 15 | 0 | 2 | 1.000 | 0.882 | 0.938 |

## Pass rate by dimension (test)
| Dimension | Pass rate |
|---|---|
| greeting | 86.9% |
| identity_verification | 89.4% |
| required_disclosure | 80.6% |
| resolution | 78.1% |
| escalation_handling | 86.2% |
| sentiment_trajectory | 84.4% |
| talk_ratio | 83.8% |
| interruptions | 88.1% |
| pii_leakage | 90.6% |

## Coaching queue (top 10 of 113)
| Rank | Call | Agent | Scenario | Score | Priority | Failed checks |
|---|---|---|---|---|---|---|
| 1 | CALL-0236 | Ayesha | billing_dispute | 50 | 105 | required_disclosure, resolution, talk_ratio, pii_leakage |
| 2 | CALL-0102 | Hassan | refund_request | 65 | 90 | greeting, identity_verification, pii_leakage |
| 3 | CALL-0226 | Ayesha | plan_change | 65 | 90 | required_disclosure, talk_ratio, interruptions, pii_leakage |
| 4 | CALL-0153 | Mahnoor | refund_request | 60 | 80 | resolution, sentiment_trajectory, pii_leakage |
| 5 | CALL-0118 | Ayesha | delivery_delay | 45 | 70 | identity_verification, resolution, sentiment_trajectory, talk_ratio, interruptions |
| 6 | CALL-0145 | Hassan | refund_request | 70 | 70 | resolution, pii_leakage |
| 7 | CALL-0228 | Fatima | delivery_delay | 50 | 65 | required_disclosure, resolution, sentiment_trajectory, interruptions |
| 8 | CALL-0092 | Mahnoor | refund_request | 80 | 60 | greeting, pii_leakage |
| 9 | CALL-0110 | Hassan | plan_change | 65 | 60 | greeting, required_disclosure, escalation_handling |
| 10 | CALL-0128 | Mahnoor | service_outage | 80 | 60 | greeting, pii_leakage |

Full ranked queue with coaching actions: `coaching_queue.json`.

## Honest error list
Missed issues: 2 — ['CALL-0189:pii_leakage', 'CALL-0199:pii_leakage']
False alarms: 23 — ['CALL-0112:required_disclosure', 'CALL-0147:required_disclosure', 'CALL-0157:required_disclosure', 'CALL-0177:required_disclosure', 'CALL-0182:required_disclosure', 'CALL-0183:required_disclosure', 'CALL-0192:required_disclosure', 'CALL-0222:required_disclosure', 'CALL-0081:resolution', 'CALL-0084:resolution', 'CALL-0131:resolution', 'CALL-0145:resolution', 'CALL-0146:resolution', 'CALL-0148:resolution', 'CALL-0204:resolution', 'CALL-0221:resolution', 'CALL-0236:resolution', 'CALL-0237:resolution', 'CALL-0086:escalation_handling', 'CALL-0112:escalation_handling', 'CALL-0113:escalation_handling', 'CALL-0121:escalation_handling', 'CALL-0232:escalation_handling']
These come from deliberately hard synthetic phrasings (paraphrased
disclosures, unusual greetings, neutral closings); they are published,
not hidden, and they are exactly what a real STT transcript would add
more of.
