"""Per-call QA scorecard (0-100) + ranked coaching queue.

Weights reflect compliance impact: identity verification, disclosure and
PII safety are heavy; conversational quality (talk ratio, interruptions)
is lighter. A caught PII leak is a coaching victory, not a silent pass:
it zeroes the PII component and pushes the call up the coaching queue.
"""
from __future__ import annotations

from .checks import run_all_checks
from .dataset import CHECKS

WEIGHTS = {"greeting": 10, "identity_verification": 15,
           "required_disclosure": 15, "resolution": 20,
           "escalation_handling": 10, "sentiment_trajectory": 10,
           "talk_ratio": 5, "interruptions": 5, "pii_leakage": 10}
assert sum(WEIGHTS.values()) == 100

COACHING_ACTIONS = {
    "greeting": "Open with name + company greeting on every call",
    "identity_verification": "Verify identity before touching the account",
    "required_disclosure": "Give the recording/quality disclosure up front",
    "resolution": "Close with a confirmed fix or dated next step",
    "escalation_handling": "Honour supervisor requests; warm-transfer",
    "sentiment_trajectory": "Acknowledge frustration; end on recovery",
    "talk_ratio": "Balance talk time: listen more / explain more",
    "interruptions": "Let the customer finish; stop interrupting",
    "pii_leakage": "URGENT: never speak full identifiers; masked only",
}
# Extra queue priority beyond lost points (compliance risk first).
SEVERITY_BONUS = {"pii_leakage": 40, "identity_verification": 15,
                  "required_disclosure": 15, "escalation_handling": 10}


def grade(score: float) -> str:
    for cutoff, letter in ((90, "A"), (80, "B"), (70, "C"), (60, "D")):
        if score >= cutoff:
            return letter
    return "F"


def score_call(call) -> dict:
    """Score one call (object with .call_id/.scenario/.agent/.turns,
    or a plain dict with the same keys)."""
    if isinstance(call, dict):
        call_id, scenario = call.get("call_id", "CALL-USER"), \
            call.get("scenario", "user_transcript")
        agent, turns = call.get("agent", "unknown"), call["turns"]
    else:
        call_id, scenario, agent, turns = (call.call_id, call.scenario,
                                           call.agent, call.turns)
    checks = run_all_checks(turns)
    components, failed = {}, []
    for name in CHECKS:
        earned = WEIGHTS[name] if checks[name]["passed"] else 0
        components[name] = earned
        if not checks[name]["passed"]:
            failed.append(name)
    leak = checks["pii_leakage"]["leak_detected"]
    components["pii_leakage"] = 0 if leak else WEIGHTS["pii_leakage"]
    if leak:
        failed.append("pii_leakage")
    total = sum(components.values())
    return {"call_id": call_id, "scenario": scenario, "agent": agent,
            "score": total, "grade": grade(total), "components": components,
            "failed_checks": failed, "checks": checks}


def build_coaching_queue(scorecards: list[dict]) -> list[dict]:
    """Rank calls needing coaching: lost points + compliance severity.
    Perfect calls need no coaching and are excluded."""
    queue = []
    for card in scorecards:
        if not card["failed_checks"]:
            continue
        priority = (100 - card["score"]) + sum(
            SEVERITY_BONUS.get(f, 0) for f in card["failed_checks"])
        queue.append({
            "call_id": card["call_id"], "agent": card["agent"],
            "scenario": card["scenario"], "score": card["score"],
            "grade": card["grade"], "priority": priority,
            "failed_checks": card["failed_checks"],
            "coaching_actions": [COACHING_ACTIONS[f]
                                 for f in card["failed_checks"]],
        })
    queue.sort(key=lambda q: (-q["priority"], q["call_id"]))
    for i, entry in enumerate(queue, 1):
        entry["rank"] = i
    return queue
