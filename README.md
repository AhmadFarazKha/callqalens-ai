# CallQALens AI — voice-agent / call-center QA evaluation

CallQALens AI scores customer-support call transcripts the way a QA team
wishes it could score **every** call, not a sampled few: greeting,
identity verification, required disclosure, resolution, escalation
handling, sentiment trajectory, talk ratio, interruptions, and
PII-leakage detection — rolled into a per-call scorecard (0–100, A–F)
and a ranked coaching queue a team lead can work from directly.

It is built for both human-agent call centers and AI voice agents: the
same compliance and quality checks apply, and every verdict carries
human-readable evidence so a QA lead can audit exactly why a call scored
as it did.

> **Honest data statement.** All transcripts here are **synthetic and
> seeded**, generated in code — no real call, customer, agent, or
> recording is used. Input is transcript text; **speech-to-text runs
> upstream** in a real deployment. Every number below is measured on
> that synthetic test set and is **not** claimed as real-call accuracy.
> A small share of calls use deliberately hard phrasings (paraphrased
> disclosures, colloquial resolutions, digits spoken as words) so the
> evaluation measures detector behaviour instead of returning a trivial
> perfect score.

## Problem

QA teams typically review a tiny sample of calls by hand, so missed
identity checks, skipped disclosures, refused escalations, and agents
speaking full card numbers or CNICs slip through until they become
complaints or compliance incidents. Voice-agent deployments make this
worse: an AI agent can repeat the same mistake on thousands of calls
before anyone listens to one. CallQALens turns the QA rubric into
explainable detectors, measures them against ground-truth labels with
precision/recall, and ranks the calls that need coaching first —
compliance risk at the top.

## Features

- **Nine QA dimensions per call** — greeting (10), identity verification
  (15), required disclosure (15), resolution (20), escalation handling
  (10), sentiment trajectory (10), talk ratio (5), interruptions (5),
  and no-PII-leakage (10); weights sum to 100.
- **PII-leakage detection** — full card numbers, CNIC, email, phone,
  one-time codes, and spoken passwords flagged by type; masked mentions
  ("card ending in 4242") are correctly safe, and leaked values are
  never echoed back in evidence or reports.
- **Sentiment trajectory** — customer sentiment at call start vs close,
  so "recovered an angry customer" is measured, not guessed.
- **Talk ratio + interruptions** — agent word share against a healthy
  35–65% band, and an interruption allowance of one.
- **Ranked coaching queue** — lost points plus compliance severity
  (PII leakage first), each entry with a concrete coaching action per
  failed check.
- **Measured, not asserted** — precision/recall/F1 of issue detection
  vs ground-truth labels, per check and overall, with the missed-issue
  and false-alarm lists published in the report.
- **Pure Python stdlib + Pillow charts** — no model downloads, no API
  keys, runs anywhere in well under a millisecond per call.
- **Score your own transcript** — `python -m callqalens score call.json`.

## Architecture

```mermaid
flowchart LR
    A[Call audio] -->|speech-to-text, upstream| B[Transcript JSON<br/>agent/customer turns]
    B --> C[9 explainable detectors<br/>lexicons + regex + ratios]
    C --> D[Per-call scorecard<br/>0-100, grade A-F, evidence]
    D --> E[Ranked coaching queue<br/>compliance risk first]
    F[Synthetic labelled dataset<br/>80 validation + 160 test] --> C
    C --> G[Precision / recall vs<br/>ground-truth labels]
    D --> H[Report JSON + Markdown<br/>Pillow charts]
```

## Screenshots (real run output)

![Pass rate by dimension](outputs/pass_rate_chart.png)

![Issue-detection precision/recall](outputs/precision_recall_chart.png)

![Ranked coaching queue](outputs/coaching_queue_chart.png)

![CLI demo output](outputs/cli_output.png)

## Measured results (synthetic test set, seed 20261223)

Validation: 80 calls (issue-detection precision 0.907, recall 1.000,
F1 0.951). Test: 160 calls across 6 scenarios (billing dispute, refund
request, delivery delay, password reset, plan change, service outage),
measured once. Positive class = QA issue present (a genuine check
failure, or a genuine PII leak, flagged by the detector) — catching a
real problem is the win being measured.

| Metric (test) | Value |
|---|---|
| Issue-detection precision | **0.891** |
| Issue-detection recall | **0.990** |
| Issue-detection F1 | **0.938** |
| Issues caught / false alarms / missed | 188 / 23 / 2 |
| Exact scorecards (all 9 checks right) | 136/160 (85.0%) |
| PII leaks caught | **15/17** (precision 1.000, recall 0.882) |
| Mean QA score | 84.5/100 (A:70 B:47 C:17 D:18 F:8) |
| Coaching queue | 113 calls ranked, compliance risk first |
| Latency | ~0.4 ms/call (CPU, pure Python stdlib) |

Per-check issue detection (test): greeting, identity verification,
sentiment trajectory, talk ratio, and interruptions each precision and
recall 1.000 on this synthetic set; required disclosure precision
0.742 / recall 1.000; resolution 0.714 / 1.000; escalation handling
0.773 / 1.000; PII leakage 1.000 / 0.882. The 23 false alarms are
genuinely-good calls phrased colloquially (paraphrased disclosure,
"all sorted by Friday" resolutions, team-lead escalations) that the
transparent lexicons do not yet recognise — published by call ID in
`outputs/report.md`. The 2 missed issues are PII leaks with digits
spoken as words ("four two four two…"), which digit regexes cannot
see; that gap is stated, not hidden.

Pass rates by dimension (test): greeting 86.9%, identity verification
89.4%, disclosure 80.6%, resolution 78.1%, escalation handling 86.3%,
sentiment recovery 84.4%, talk ratio 83.8%, interruptions 88.1%,
no-PII-leakage 90.6%.

## Setup

### Windows (PowerShell)

```powershell
git clone https://github.com/AhmadFarazKha/callqalens-ai.git
cd callqalens-ai
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts\run_demo.py
```

### Linux / macOS

```bash
git clone https://github.com/AhmadFarazKha/callqalens-ai.git
cd callqalens-ai
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/run_demo.py
```

Requires Python 3.10+. The only dependency is Pillow (charts); the
scoring engine is pure standard library.

## Usage

```bash
# Full evaluation: synthetic dataset -> validation gate -> test metrics,
# charts, QA report and coaching queue in outputs/
python scripts/run_demo.py
# (equivalent: python -m callqalens demo)

# Score one transcript of your own (speech-to-text output upstream)
python -m callqalens score examples/sample_call_good.json
python -m callqalens score examples/sample_call_coaching.json

# Tests (43)
python -m pytest tests -q
```

Transcript format:

```json
{
  "call_id": "CALL-0001",
  "scenario": "billing_dispute",
  "agent": "Ayesha",
  "turns": [
    {"speaker": "agent", "text": "Good morning, thank you for calling..."},
    {"speaker": "customer", "text": "My bill is wrong..."}
  ]
}
```

## Project structure

```
callqalens/
  dataset.py    seeded synthetic labelled transcripts (6 scenarios)
  checks.py     9 explainable detectors + evidence
  scoring.py    weighted scorecard, grades, ranked coaching queue
  metrics.py    precision/recall/F1 vs ground-truth labels
  visualize.py  Pillow charts + CLI capture
  cli.py        demo + score commands, report writer
scripts/run_demo.py
tests/test_callqalens.py   43 tests
examples/                  sample synthetic transcripts
outputs/                   report.json/md, coaching_queue.json, charts
```

## Credits and licenses

Built by Ahmad Faraz Khan. Code released under the MIT License (see
`LICENSE`). Pillow is used under its HPND license. All transcripts,
names, companies ("NexaTel"), and identifiers in the synthetic data are
fictional and generated in code; any resemblance to real people or
accounts is coincidental, and the example card/CNIC values are dummy
patterns, not real credentials.

## Limitations

- **Synthetic transcripts only.** Templates and lexicons were designed
  together; hard paraphrases are included to expose the gap, but real
  speech-to-text output (errors, accents, Urdu/Roman-Urdu code-switching,
  overlapping speech) will score lower. Re-measure on real labelled
  calls before any operational use.
- **No audio analysis.** Tone, pace, silence, and true interruption
  overlap need audio features; here interruptions are transcript
  markers and sentiment is a small lexicon.
- **Digits spoken as words** ("four two four two") evade the PII
  regexes — 2 of 17 synthetic leaks, published in the report.
- **Rubric weights are a starting point**, not a regulator's standard;
  tune them with your QA/compliance team.
- Escalation handling is only scored when a customer actually requests
  escalation; otherwise it passes as "none needed".

## Roadmap

- Real labelled-call evaluation harness (bring your own STT transcripts).
- Urdu / Roman-Urdu lexicons for Pakistani call centers.
- Spoken-digit PII detection and LLM-judge comparison with agreement
  metrics against these explainable baselines.
- Agent-level trend dashboards and voice-agent regression suites
  (run the rubric in CI on every prompt change).
- Audio features: silence, pace, overlap-based interruptions.

## Author

**Ahmad Faraz Khan** — Senior Full-Stack AI Engineer, Islamabad, Pakistan.
GitHub: [AhmadFarazKha](https://github.com/AhmadFarazKha)

Open to AI / ML / voice-agent engineering roles — remote worldwide and
in Islamabad / Rawalpindi / Pakistan.
