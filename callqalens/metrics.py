"""Precision/recall of issue detection vs ground-truth labels.

The positive class is "QA issue present": for the eight quality checks
that means the call genuinely FAILED the check and the detector flagged
it; for `pii_leakage` it means a genuine leak the detector caught.
Catching a real problem is the win being measured.
"""
from __future__ import annotations

from .dataset import CHECKS

ALL_CHECKS = CHECKS + ("pii_leakage",)


def prf(tp: int, fp: int, fn: int) -> dict:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = (2 * precision * recall / (precision + recall)
          if precision + recall else 0.0)
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(precision, 4),
            "recall": round(recall, 4), "f1": round(f1, 4)}


def evaluate(calls, scorecards: list[dict]) -> dict:
    """calls carry ground-truth .labels; scorecards carry predictions."""
    per_check, missed, false_alarms = {}, [], []
    tot_tp = tot_fp = tot_fn = 0
    exact_calls = 0
    for name in ALL_CHECKS:
        tp = fp = fn = tn = 0
        for call, card in zip(calls, scorecards):
            if name == "pii_leakage":
                truth_issue = bool(call.labels[name])       # leak present
                pred_issue = card["checks"][name]["leak_detected"]
            else:
                truth_issue = not call.labels[name]          # genuine fail
                pred_issue = not card["checks"][name]["passed"]
            if truth_issue and pred_issue:
                tp += 1
            elif pred_issue:
                fp += 1
                false_alarms.append(f"{call.call_id}:{name}")
            elif truth_issue:
                fn += 1
                missed.append(f"{call.call_id}:{name}")
            else:
                tn += 1
        per_check[name] = {**prf(tp, fp, fn), "tn": tn,
                           "issues_in_ground_truth": tp + fn}
        tot_tp += tp; tot_fp += fp; tot_fn += fn
    for call, card in zip(calls, scorecards):
        if all((card["checks"][n]["leak_detected"] == bool(call.labels[n]))
               if n == "pii_leakage" else
               (card["checks"][n]["passed"] == bool(call.labels[n]))
               for n in ALL_CHECKS):
            exact_calls += 1
    return {"overall": prf(tot_tp, tot_fp, tot_fn), "per_check": per_check,
            "exact_scorecard_rate": round(exact_calls / len(calls), 4)
            if calls else 0.0,
            "exact_scorecards": exact_calls, "calls": len(calls),
            "missed_issues": missed, "false_alarms": false_alarms}
