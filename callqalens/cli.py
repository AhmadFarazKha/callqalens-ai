"""CLI: `python -m callqalens demo` (full evaluation + QA report) and
`python -m callqalens score transcript.json` (one user transcript)."""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path

from .dataset import CHECKS, generate_dataset
from .metrics import ALL_CHECKS, evaluate
from .scoring import build_coaching_queue, score_call
from .visualize import (cli_capture, coaching_queue_chart, pass_rate_chart,
                        precision_recall_chart)

ROOT = Path(__file__).resolve().parent.parent
OUTPUTS = ROOT / "outputs"
SEED = 20261223


def run_demo(out_dir: Path = OUTPUTS, seed: int = SEED) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    validation, test = generate_dataset(seed=seed)

    # Validation split is scored first as a sanity gate; the headline
    # numbers below are test-only, measured once.
    val_metrics = evaluate(validation, [score_call(c) for c in validation])

    t0 = time.perf_counter()
    cards = [score_call(c) for c in test]
    latency_ms = (time.perf_counter() - t0) / len(test) * 1000

    metrics = evaluate(test, cards)
    queue = build_coaching_queue(cards)
    mean_score = sum(c["score"] for c in cards) / len(cards)
    grade_counts = dict(Counter(c["grade"] for c in cards))
    pass_rates = {}
    for name in CHECKS:
        pass_rates[name] = round(
            sum(c["checks"][name]["passed"] for c in cards) / len(cards), 4)
    pass_rates["pii_leakage"] = round(
        sum(not c["checks"]["pii_leakage"]["leak_detected"]
            for c in cards) / len(cards), 4)
    leaks_caught = metrics["per_check"]["pii_leakage"]["tp"]
    leaks_total = metrics["per_check"]["pii_leakage"]["issues_in_ground_truth"]

    report = {
        "project": "CallQALens AI",
        "data": "SYNTHETIC seeded call transcripts (no real calls, "
                "customers, or recordings; speech-to-text is upstream)",
        "seed": seed,
        "dataset": {"validation_calls": len(validation),
                    "test_calls": len(test),
                    "scenarios": sorted({c.scenario for c in test})},
        "validation_overall_issue_detection": val_metrics["overall"],
        "test_issue_detection": metrics["overall"],
        "per_check": metrics["per_check"],
        "exact_scorecard_rate": metrics["exact_scorecard_rate"],
        "exact_scorecards": f"{metrics['exact_scorecards']}/{len(test)}",
        "mean_qa_score": round(mean_score, 2),
        "grade_counts": grade_counts,
        "pass_rates": pass_rates,
        "pii_leaks_caught": f"{leaks_caught}/{leaks_total}",
        "coaching_queue_size": len(queue),
        "coaching_queue_top10": queue[:10],
        "latency_ms_per_call": round(latency_ms, 3),
        "missed_issues": metrics["missed_issues"],
        "false_alarms": metrics["false_alarms"],
        "sample_scorecards": [
            {k: c[k] for k in ("call_id", "scenario", "agent", "score",
                               "grade", "failed_checks")}
            for c in sorted(cards, key=lambda c: -c["score"])[:3]
            + sorted(cards, key=lambda c: c["score"])[:3]],
    }
    (out_dir / "report.json").write_text(json.dumps(report, indent=2))
    (out_dir / "coaching_queue.json").write_text(json.dumps(queue, indent=2))

    pass_rate_chart(pass_rates, mean_score).save(
        out_dir / "pass_rate_chart.png")
    precision_recall_chart(metrics).save(
        out_dir / "precision_recall_chart.png")
    coaching_queue_chart(queue).save(out_dir / "coaching_queue_chart.png")

    o = metrics["overall"]
    lines = [
        "$ python scripts/run_demo.py",
        f"dataset (SYNTHETIC transcripts): validation {len(validation)} calls "
        f"| test {len(test)} calls | 6 scenarios",
        f"TEST issue detection  precision {o['precision']:.3f}   "
        f"recall {o['recall']:.3f}   F1 {o['f1']:.3f}",
        f"issues caught {o['tp']}  false alarms {o['fp']}  "
        f"missed {o['fn']}   exact scorecards {report['exact_scorecards']}",
        f"PII leakage caught {leaks_caught}/{leaks_total} leaks "
        f"(full card/CNIC/email/phone/OTP/password spoken)",
        f"mean QA score {mean_score:.1f}/100   grades "
        + "  ".join(f"{g}:{grade_counts.get(g, 0)}" for g in "ABCDF"),
        f"coaching queue: {len(queue)} calls ranked   top: "
        f"{queue[0]['call_id']} score {queue[0]['score']}/100 "
        f"({', '.join(queue[0]['failed_checks'][:3])})" if queue else
        "coaching queue: empty",
        f"latency: {latency_ms:.2f} ms/call (CPU, pure Python stdlib)",
        "honest limit: synthetic transcripts only - re-measure on real "
        "STT output before operational use",
    ]
    cli_capture(lines).save(out_dir / "cli_output.png")
    _write_report_md(out_dir, report)
    for line in lines:
        print(line)
    return report


def _write_report_md(out_dir: Path, r: dict) -> None:
    o = r["test_issue_detection"]
    per_check = "\n".join(
        f"| {name} | {v['issues_in_ground_truth']} | {v['tp']} | {v['fp']} "
        f"| {v['fn']} | {v['precision']:.3f} | {v['recall']:.3f} | "
        f"{v['f1']:.3f} |"
        for name, v in r["per_check"].items())
    queue_rows = "\n".join(
        f"| {q['rank']} | {q['call_id']} | {q['agent']} | {q['scenario']} "
        f"| {q['score']} | {q['priority']} | {', '.join(q['failed_checks'])} |"
        for q in r["coaching_queue_top10"])
    pass_rows = "\n".join(f"| {k} | {v:.1%} |"
                          for k, v in r["pass_rates"].items())
    (out_dir / "report.md").write_text(f"""# CallQALens AI — call-center QA evaluation report

Data: **{r['data']}** (seed {r['seed']}). Validation {r['dataset']['validation_calls']}
calls; test {r['dataset']['test_calls']} calls across
{len(r['dataset']['scenarios'])} scenarios. Positive class = QA issue
present (genuine check failure, or genuine PII leak, flagged by the
detector). Catching a real problem is the win being measured.

| Metric (test) | Value |
|---|---|
| Issue-detection precision | {o['precision']:.3f} |
| Issue-detection recall | {o['recall']:.3f} |
| Issue-detection F1 | {o['f1']:.3f} |
| Issues caught / false alarms / missed | {o['tp']} / {o['fp']} / {o['fn']} |
| Exact scorecards (all 9 checks right) | {r['exact_scorecards']} ({r['exact_scorecard_rate']:.1%}) |
| PII leaks caught | {r['pii_leaks_caught']} |
| Mean QA score | {r['mean_qa_score']}/100 |
| Latency | {r['latency_ms_per_call']} ms/call (CPU) |

## Per-check issue detection (test)
| Check | Issues in ground truth | Caught TP | False alarms FP | Missed FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
{per_check}

## Pass rate by dimension (test)
| Dimension | Pass rate |
|---|---|
{pass_rows}

## Coaching queue (top 10 of {r['coaching_queue_size']})
| Rank | Call | Agent | Scenario | Score | Priority | Failed checks |
|---|---|---|---|---|---|---|
{queue_rows}

Full ranked queue with coaching actions: `coaching_queue.json`.

## Honest error list
Missed issues: {len(r['missed_issues'])} — {r['missed_issues']}
False alarms: {len(r['false_alarms'])} — {r['false_alarms']}
These come from deliberately hard synthetic phrasings (paraphrased
disclosures, unusual greetings, neutral closings); they are published,
not hidden, and they are exactly what a real STT transcript would add
more of.
""")


def score_transcript(path: str) -> dict:
    """Score one user transcript JSON: {"turns": [{"speaker", "text"}]}.
    Detectors are calibrated on synthetic transcripts — stated openly."""
    data = json.loads(Path(path).read_text())
    card = score_call(data)
    card["note"] = ("detectors calibrated on SYNTHETIC transcripts; "
                    "speech-to-text upstream; re-measure on real calls "
                    "before operational use")
    return card


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="callqalens")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo")
    sp = sub.add_parser("score")
    sp.add_argument("transcript")
    args = p.parse_args(argv)
    if args.cmd == "demo":
        run_demo()
    else:
        print(json.dumps(score_transcript(args.transcript), indent=2))
    return 0
