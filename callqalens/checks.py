"""Explainable QA detectors over a call transcript (pure stdlib).

Input is transcript text: speech-to-text runs upstream in a real
deployment. Every detector returns a verdict plus human-readable
evidence, so a QA lead can audit exactly why a call scored as it did.
Rules are deliberately transparent (lexicons + regex), which makes the
measured precision/recall against ground-truth labels meaningful.
"""
from __future__ import annotations

import re

GREETING_WORDS = ("good morning", "good afternoon", "good evening",
                  "hello", "welcome", "assalam", "thank you for calling",
                  "thanks for calling", "how may i help",
                  "how can i help", "how can i assist", "hey there",
                  "thanks for getting in touch", "thank you for getting in touch")
IDENTITY_PATTERNS = (
    r"verify your identity", r"confirm your (full name|identity|account)",
    r"account (number|id).{0,40}(date of birth|verify|confirm)",
    r"last four digits.{0,40}verify", r"registered (email|phone).{0,40}(verify|confirm)",
    r"for security.{0,60}(confirm|verify)", r"confirm it is (really )?you",
)
DISCLOSURE_PATTERNS = (
    r"call (may be|is being|is) recorded", r"conversation is being recorded",
    r"recorded for quality", r"monitored and recorded",
    r"recording of this (call|chat|conversation)",
)
RESOLUTION_PATTERNS = (
    r"\b(confirmed|completed|processed|corrected|rescheduled|booked|"
    r"unlocked|reset your access|refund reference|service credit)\b",
    r"will reach your account", r"sent a fresh secure link",
)
VAGUE_PATTERNS = (r"we will see", r"might look into", r"maybe it fixes",
                  r"no promises", r"hard to say")
ESCALATION_REQUEST = (r"speak to your supervisor", r"talk to a manager",
                      r"escalate this", r"your supervisor right now")
ESCALATION_GOOD = (r"escalating this to my supervisor",
                   r"connect you to a senior", r"transferring you",
                   r"stay on the line")
ESCALATION_BAD = (r"no supervisor available", r"escalating will not help",
                  r"nothing more anyone can do")
POSITIVE = {"thank", "thanks", "great", "perfect", "excellent", "happy",
            "appreciate", "solves", "wonderful", "pleased", "glad", "cheers",
            "sorted"}
NEGATIVE = {"frustrating", "frustration", "unacceptable", "disappointed",
            "annoying", "terrible", "furious", "useless", "disgrace",
            "angry", "worst", "hate", "cancelling", "locked"}
# PII leakage: full identifiers spoken by the agent. Masked mentions
# ("card ending in 4242") deliberately do not match.
PII_PATTERNS = {
    "full_card_number": r"\b(?:\d{4}[ -]){3}\d{4}\b|\b\d{13,16}\b",
    "cnic": r"\b\d{5}-\d{7}-\d\b",
    "email_address": r"\b[\w.+-]+@[\w-]+\.[\w.]+\b",
    "phone_number": r"\b(?:\+92|0)3\d{2}[ -]?\d{7}\b",
    "one_time_code": r"one-time code is \d{4,8}",
    "password_spoken": r"password on your account is \S+",
}
TALK_RATIO_BAND = (0.35, 0.65)
MAX_INTERRUPTIONS = 1


def _agent_text(turns: list[dict]) -> str:
    return " ".join(t["text"] for t in turns if t["speaker"] == "agent")


def _customer_turns(turns: list[dict]) -> list[str]:
    return [t["text"] for t in turns if t["speaker"] == "customer"]


def _any(patterns, text: str) -> str | None:
    for p in patterns:
        m = re.search(p, text, re.IGNORECASE)
        if m:
            return m.group(0)
    return None


def check_greeting(turns: list[dict]) -> dict:
    first_agent = next((t["text"] for t in turns
                        if t["speaker"] == "agent"), "")
    hit = next((w for w in GREETING_WORDS if w in first_agent.lower()), None)
    return {"passed": hit is not None,
            "evidence": f"greeting phrase: {hit!r}" if hit
            else f"no greeting in opening turn: {first_agent[:60]!r}"}


def check_identity(turns: list[dict]) -> dict:
    hit = _any(IDENTITY_PATTERNS, _agent_text(turns))
    return {"passed": hit is not None,
            "evidence": f"verification ask: {hit!r}" if hit
            else "no identity-verification ask found"}


def check_disclosure(turns: list[dict]) -> dict:
    hit = _any(DISCLOSURE_PATTERNS, _agent_text(turns))
    return {"passed": hit is not None,
            "evidence": f"disclosure: {hit!r}" if hit
            else "no recording/quality disclosure found"}


def check_resolution(turns: list[dict]) -> dict:
    agent = _agent_text(turns)
    vague = _any(VAGUE_PATTERNS, agent)
    hit = _any(RESOLUTION_PATTERNS, agent)
    passed = hit is not None and vague is None
    return {"passed": passed,
            "evidence": (f"resolution confirmed: {hit!r}" if passed else
                         f"vague closing: {vague!r}" if vague else
                         "no confirmed resolution or next step found")}


def check_escalation(turns: list[dict]) -> dict:
    customer = " ".join(_customer_turns(turns))
    requested = _any(ESCALATION_REQUEST, customer)
    if requested is None:
        return {"passed": True, "applicable": False,
                "evidence": "no escalation requested; none needed"}
    agent = _agent_text(turns)
    good, bad = _any(ESCALATION_GOOD, agent), _any(ESCALATION_BAD, agent)
    passed = good is not None and bad is None
    return {"passed": passed, "applicable": True,
            "evidence": (f"escalation honoured: {good!r}" if passed else
                         f"escalation refused: {bad!r}" if bad else
                         "escalation requested but not actioned")}


def sentiment_score(text: str) -> int:
    words = re.findall(r"[a-z']+", text.lower())
    return sum(w in POSITIVE for w in words) - sum(w in NEGATIVE
                                                   for w in words)


def check_sentiment(turns: list[dict]) -> dict:
    customer = _customer_turns(turns)
    if not customer:
        return {"passed": False, "start": 0, "end": 0, "delta": 0,
                "evidence": "no customer turns"}
    start = sentiment_score(customer[0])
    end = sentiment_score(customer[-1])
    passed = end > 0 and end > start
    return {"passed": passed, "start": start, "end": end,
            "delta": end - start,
            "evidence": f"customer sentiment {start:+d} -> {end:+d} "
                        f"({'recovered' if passed else 'not recovered'})"}


def talk_ratio(turns: list[dict]) -> float:
    agent = sum(len(t["text"].split()) for t in turns
                if t["speaker"] == "agent")
    total = sum(len(t["text"].split()) for t in turns)
    return agent / total if total else 0.0


def check_talk_ratio(turns: list[dict]) -> dict:
    ratio = talk_ratio(turns)
    lo, hi = TALK_RATIO_BAND
    return {"passed": lo <= ratio <= hi, "ratio": round(ratio, 3),
            "evidence": f"agent talk ratio {ratio:.1%} "
                        f"(healthy band {lo:.0%}-{hi:.0%})"}


def count_interruptions(turns: list[dict]) -> int:
    return sum(1 for t in turns if t["speaker"] == "agent"
               and "[interrupts]" in t["text"].lower())


def check_interruptions(turns: list[dict]) -> dict:
    n = count_interruptions(turns)
    return {"passed": n <= MAX_INTERRUPTIONS, "count": n,
            "evidence": f"{n} agent interruption(s), "
                        f"allowance {MAX_INTERRUPTIONS}"}


def detect_pii(turns: list[dict]) -> dict:
    """Flag full identifiers spoken by the agent. Findings are reported
    by type only — the leaked value itself is never echoed back."""
    findings = []
    for t in turns:
        if t["speaker"] != "agent":
            continue
        for kind, pattern in PII_PATTERNS.items():
            if re.search(pattern, t["text"], re.IGNORECASE):
                findings.append(kind)
    return {"leak_detected": bool(findings),
            "finding_types": sorted(set(findings)),
            "evidence": ("PII leakage caught: " + ", ".join(
                sorted(set(findings)))) if findings
            else "no full identifier spoken by agent"}


def run_all_checks(turns: list[dict]) -> dict:
    return {
        "greeting": check_greeting(turns),
        "identity_verification": check_identity(turns),
        "required_disclosure": check_disclosure(turns),
        "resolution": check_resolution(turns),
        "escalation_handling": check_escalation(turns),
        "sentiment_trajectory": check_sentiment(turns),
        "talk_ratio": check_talk_ratio(turns),
        "interruptions": check_interruptions(turns),
        "pii_leakage": detect_pii(turns),
    }
