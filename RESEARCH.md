# CallQALens AI — research & uniqueness note

Protocol: `RESEARCH-UNIQUENESS-PROTOCOL.md` (evidence first, no
"nobody can build this" claims). Caveat: competitor rows below are the
well-known prior-art categories for call-center QA / voice-agent
evaluation, described generically from established knowledge of the
field; no live market search was run for this build, so treat
demand/gap scores as reasoned estimates, not audited market data.

## Demand

Two demand streams meet here. (1) Call centers have always sampled a
small fraction of calls for manual QA; compliance checks (identity
verification, recording disclosure, never speaking full card/CNIC/OTP)
are exactly the failures that create regulatory and fraud risk.
(2) AI voice agents are now deployed on support lines, and teams need
regression evaluation for agent behaviour — greeting, verification,
disclosure, escalation, resolution — before and after every prompt or
model change. The hireable skill shown is not "called an LLM judge" but
the full evaluation chain: labelled ground truth, explainable detectors,
precision/recall per check, published misses, and a coaching queue a
team lead can act on.

## Competitors / prior art
| Tool / category | What it does well | Where it stops for this use |
|---|---|---|
| Enterprise conversation-intelligence suites (call recording + analytics platforms) | Real audio, diarisation, dashboards at scale | Closed, per-seat pricing, rubric and errors not inspectable; overkill for a voice-agent CI check |
| LLM-as-judge QA scripts (prompt a model to grade the call) | Flexible, handles paraphrase | Non-deterministic, cost per call, no ground-truth precision/recall unless someone builds the harness; evidence is prose, not auditable rules |
| Manual QA sampling (human scorecards) | Nuanced judgement | Tiny sample, slow, inconsistent between reviewers; leaks found after the fact |
| Generic PII redaction libraries | Strong identifier patterns | Redaction only — no greeting/verification/disclosure/resolution rubric, no scorecard or coaching queue |
| **CallQALens AI** | Zero-heavy-dependency explainable rubric (9 dimensions); PII-leakage detection with masked-mention safety; sentiment trajectory; ranked coaching queue; seeded synthetic harness with ground truth + hard paraphrases; per-check precision/recall; 43 tests | Synthetic transcripts only; lexicon rules miss colloquial phrasing (23 false alarms published); digits spoken as words evade PII regex (2/17 leaks missed); no audio features |

Gap statement: no small, dependency-light, fully measured QA-rubric
baseline was identified that ships compliance checks + PII-leakage
detection + sentiment trajectory + ranked coaching queue + published
precision/recall together; enterprise suites are closed and priced per
seat, and LLM-judge scripts skip the ground-truth harness that makes a
score trustworthy.

## Scorecard (/100)
| Criterion | Score | Justification |
|---|---|---|
| Demand evidence /25 | 20 | Standing call-center QA pain plus fast-growing voice-agent evaluation need; compliance checks map to real regulatory risk |
| Gap vs existing tools /25 | 17 | Named prior art above; gap is the measured rubric+queue package, not a new algorithm |
| Real integration depth /20 | 15 | Real transcript pipeline, CLI scoring of user transcripts, charts/report/queue; no STT or telephony integration (stated upstream) |
| Measured proof /20 | 17 | Precision 0.891, recall 0.990, F1 0.938, exact scorecards 136/160, PII 15/17, latency ~0.4 ms/call, published misses; synthetic data caps this |
| Ahmad-edge fit /10 | 8 | Agentic-AI/evals + full-stack + CEH security angle (PII/compliance); Urdu/Roman-Urdu lexicon is the stated next step |
| **Total** | **77** | Ships (>=70); honestly below the 85 flagship bar because data is synthetic — real labelled calls + STT-error robustness are what would earn the remaining points |

## Reviewer attacks, answered
- "Synthetic data, so numbers are meaningless." -> Labelled synthetic
  everywhere; the harness (splits, ground-truth labels, per-check
  precision/recall, exact-scorecard rate, published misses) is the
  deliverable and transfers unchanged to real STT transcripts. Numbers
  are never presented as real-call performance.
- "Templates and lexicons were designed together." -> True, and stated.
  That is why hard paraphrases are injected: paraphrased disclosures,
  colloquial resolutions, and team-lead escalations produce 23 false
  alarms (precision 0.891, not 1.000), and digits spoken as words miss
  2 of 17 PII leaks. The gap is measured, not hidden.
- "Just use an LLM judge." -> Good upgrade path (README roadmap), but
  it still needs this ground-truth harness to prove it agrees with
  labels; the explainable baseline runs at ~0.4 ms/call with auditable
  evidence per verdict.
- "PII detection will false-alarm on masked mentions." -> Tested:
  "card ending in 4242" is safe, customer speaking their own email is
  not an agent leak, and evidence never echoes the leaked value.
  PII precision on the synthetic test set is 1.000.
- "Sentiment lexicon is crude." -> Stated as a limitation; trajectory
  (start vs close) is the measured signal, and the lexicon is small
  enough to audit line by line.
- "Where does it fail?" -> `outputs/report.md` lists every missed
  issue (2 spoken-digit PII leaks) and false alarm (23 colloquial
  phrasings) by call ID.
