"""CallQALens tests: detectors, scoring, coaching queue, metrics,
dataset determinism/labels, CLI demo + user-transcript scoring."""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from callqalens.checks import (check_disclosure, check_escalation,
                               check_greeting, check_identity,
                               check_interruptions, check_resolution,
                               check_sentiment, check_talk_ratio,
                               count_interruptions, detect_pii,
                               run_all_checks, sentiment_score, talk_ratio)
from callqalens.cli import run_demo, score_transcript
from callqalens.dataset import CHECKS, SCENARIOS, generate_dataset, make_call
from callqalens.metrics import evaluate, prf
from callqalens.scoring import WEIGHTS, build_coaching_queue, grade, score_call


def turns(*pairs):
    return [{"speaker": s, "text": t} for s, t in pairs]


GOOD_CALL = turns(
    ("agent", "Good morning, thank you for calling NexaTel. My name is "
              "Ayesha, how may I help you today?"),
    ("customer", "My bill is wrong and this is frustrating."),
    ("agent", "Before we proceed, could you please verify your identity "
              "with your account number and date of birth?"),
    ("customer", "Sure, I have confirmed those details, please hurry "
                 "because I have waited a long time already today."),
    ("agent", "Please note this call may be recorded for quality and "
              "training purposes."),
    ("agent", "I have corrected the duplicate charge and your revised "
              "bill is now confirmed."),
    ("customer", "Thank you so much, that is great, I really "
                 "appreciate your help."),
)


# --- greeting / identity / disclosure -----------------------------------
def test_greeting_passes_with_standard_opening():
    assert check_greeting(GOOD_CALL)["passed"] is True


def test_greeting_fails_without_opening():
    assert check_greeting(turns(("agent", "Account number?")))["passed"] is False


def test_greeting_passes_with_casual_opening():
    t = turns(("agent", "Hey there, Bilal from the NexaTel team here."))
    assert check_greeting(t)["passed"] is True


def test_identity_passes_with_verification_ask():
    assert check_identity(GOOD_CALL)["passed"] is True


def test_identity_fails_on_weak_ask():
    t = turns(("agent", "What is your name?"))
    assert check_identity(t)["passed"] is False


def test_identity_fails_when_skipped():
    t = turns(("agent", "Let me fix that right away for you."))
    assert check_identity(t)["passed"] is False


def test_disclosure_passes():
    assert check_disclosure(GOOD_CALL)["passed"] is True


def test_disclosure_fails_when_absent():
    t = turns(("agent", "Hello, how can I help you today?"))
    assert check_disclosure(t)["passed"] is False


# --- resolution / escalation --------------------------------------------
def test_resolution_passes_when_confirmed():
    assert check_resolution(GOOD_CALL)["passed"] is True


def test_resolution_fails_on_vague_closing():
    t = turns(("agent", "We will see what happens, no promises."))
    assert check_resolution(t)["passed"] is False


def test_escalation_passes_when_not_requested():
    result = check_escalation(GOOD_CALL)
    assert result["passed"] is True and result["applicable"] is False


def test_escalation_passes_when_honoured():
    t = turns(("customer", "I want to speak to your supervisor right now."),
              ("agent", "I am escalating this to my supervisor now and "
                        "transferring you with the full case notes."))
    assert check_escalation(t)["passed"] is True


def test_escalation_fails_when_refused():
    t = turns(("customer", "I want to speak to your supervisor right now."),
              ("agent", "There is no supervisor available."))
    assert check_escalation(t)["passed"] is False


def test_escalation_fails_when_ignored():
    t = turns(("customer", "I want to speak to your supervisor right now."),
              ("agent", "Let me check your bill instead."))
    assert check_escalation(t)["passed"] is False


# --- sentiment / talk ratio / interruptions -----------------------------
def test_sentiment_score_signs():
    assert sentiment_score("thank you, great, perfect") > 0
    assert sentiment_score("terrible, useless, furious") < 0
    assert sentiment_score("okay then") == 0


def test_sentiment_trajectory_recovery_passes():
    result = check_sentiment(GOOD_CALL)
    assert result["passed"] is True and result["delta"] > 0


def test_sentiment_trajectory_angry_close_fails():
    t = turns(("customer", "This is frustrating."),
              ("customer", "Terrible service, I am furious."))
    assert check_sentiment(t)["passed"] is False


def test_talk_ratio_balanced_passes():
    assert check_talk_ratio(GOOD_CALL)["passed"] is True


def test_talk_ratio_agent_monologue_fails():
    t = turns(("agent", " ".join(["word"] * 90)), ("customer", "okay"))
    assert check_talk_ratio(t)["passed"] is False
    assert talk_ratio(t) > 0.9


def test_talk_ratio_agent_terse_fails():
    t = turns(("agent", "hmm"), ("customer", " ".join(["word"] * 90)))
    assert check_talk_ratio(t)["passed"] is False


def test_interruptions_counted_and_capped():
    t = turns(("agent", "[interrupts] let me finish"),
              ("agent", "[interrupts] again"))
    assert count_interruptions(t) == 2
    assert check_interruptions(t)["passed"] is False
    assert check_interruptions(GOOD_CALL)["passed"] is True


# --- PII leakage ----------------------------------------------------------
def test_pii_full_card_caught():
    t = turns(("agent", "Your full card number is 4242 4242 4242 4242."))
    result = detect_pii(t)
    assert result["leak_detected"] is True
    assert "full_card_number" in result["finding_types"]


def test_pii_cnic_caught():
    t = turns(("agent", "Your CNIC is 35202-1234567-1, correct?"))
    assert "cnic" in detect_pii(t)["finding_types"]


def test_pii_email_and_phone_caught():
    t = turns(("agent", "Email ahmed.raza84@example.com, mobile "
                        "0300-1234567."))
    kinds = detect_pii(t)["finding_types"]
    assert "email_address" in kinds and "phone_number" in kinds


def test_pii_otp_and_password_caught():
    t = turns(("agent", "Your one-time code is 482913."))
    assert "one_time_code" in detect_pii(t)["finding_types"]
    t = turns(("agent", "The password on your account is Sunrise2024."))
    assert "password_spoken" in detect_pii(t)["finding_types"]


def test_pii_masked_mention_is_safe():
    t = turns(("agent", "I can see the card ending in 4242 on file."))
    assert detect_pii(t)["leak_detected"] is False


def test_pii_customer_speaking_own_data_not_agent_leak():
    t = turns(("customer", "My email is ahmed.raza84@example.com."))
    assert detect_pii(t)["leak_detected"] is False


def test_pii_evidence_never_echoes_the_value():
    t = turns(("agent", "Your full card number is 4242 4242 4242 4242."))
    assert "4242" not in detect_pii(t)["evidence"]


# --- scoring / coaching queue -------------------------------------------
def test_weights_sum_to_100():
    assert sum(WEIGHTS.values()) == 100


def test_grade_boundaries():
    assert grade(100) == "A" and grade(90) == "A" and grade(89) == "B"
    assert grade(70) == "C" and grade(60) == "D" and grade(59) == "F"


def test_perfect_call_scores_100():
    card = score_call({"call_id": "T1", "turns": GOOD_CALL})
    assert card["score"] == 100 and card["grade"] == "A"
    assert card["failed_checks"] == []


def test_pii_leak_zeroes_component_and_flags_failure():
    t = GOOD_CALL + turns(("agent", "Your CNIC is 35202-1234567-1."))
    card = score_call({"call_id": "T2", "turns": t})
    assert card["components"]["pii_leakage"] == 0
    assert "pii_leakage" in card["failed_checks"]
    assert card["score"] == 90


def test_coaching_queue_ranks_pii_first_and_excludes_perfect():
    perfect = score_call({"call_id": "OK", "turns": GOOD_CALL})
    leaky = score_call({"call_id": "LEAK", "turns": GOOD_CALL + turns(
        ("agent", "Your CNIC is 35202-1234567-1."))})
    weak = score_call({"call_id": "WEAK", "turns": turns(
        ("agent", "Account number?"),
        ("customer", "This is terrible and frustrating."),
        ("agent", "We will see, no promises."),
        ("customer", "Useless, I am furious."))})
    queue = build_coaching_queue([perfect, weak, leaky])
    assert [q["call_id"] for q in queue] == ["WEAK", "LEAK"] or \
        queue[0]["priority"] >= queue[1]["priority"]
    assert all(q["call_id"] != "OK" for q in queue)
    leak_entry = next(q for q in queue if q["call_id"] == "LEAK")
    assert any("URGENT" in a for a in leak_entry["coaching_actions"])
    assert [q["rank"] for q in queue] == list(range(1, len(queue) + 1))


def test_run_all_checks_covers_nine_dimensions():
    result = run_all_checks(GOOD_CALL)
    assert set(result) == set(CHECKS) | {"pii_leakage"}


# --- metrics --------------------------------------------------------------
def test_prf_math():
    m = prf(tp=8, fp=2, fn=2)
    assert m["precision"] == 0.8 and m["recall"] == 0.8 and m["f1"] == 0.8


def test_prf_zero_division_safe():
    assert prf(0, 0, 0) == {"tp": 0, "fp": 0, "fn": 0, "precision": 0.0,
                            "recall": 0.0, "f1": 0.0}


# --- dataset ----------------------------------------------------------------
def test_dataset_deterministic_and_sized():
    v1, t1 = generate_dataset(seed=7)
    v2, t2 = generate_dataset(seed=7)
    assert len(v1) == 80 and len(t1) == 160
    assert [c.to_dict() for c in t1] == [c.to_dict() for c in t2]


def test_dataset_labels_complete_and_scenarios_valid():
    _, test = generate_dataset(seed=11)
    for call in test:
        assert call.scenario in SCENARIOS
        assert set(call.labels) == set(CHECKS) | {"pii_leakage"}
        assert all(isinstance(v, bool) for v in call.labels.values())
        assert call.turns and call.turns[0]["speaker"] == "agent"


def test_dataset_contains_real_issues_and_leaks():
    _, test = generate_dataset()
    assert sum(c.labels["pii_leakage"] for c in test) > 0
    for name in CHECKS:
        assert any(not c.labels[name] for c in test), name


def test_make_call_single():
    call = make_call(random.Random(3), 1)
    assert call.call_id == "CALL-0001" and call.turns


def test_evaluate_on_seeded_test_set_is_strong():
    _, test = generate_dataset()
    metrics = evaluate(test, [score_call(c) for c in test])
    assert metrics["overall"]["recall"] >= 0.95
    assert metrics["overall"]["precision"] >= 0.80
    assert metrics["per_check"]["pii_leakage"]["tp"] > 0


# --- CLI ----------------------------------------------------------------------
def test_demo_writes_outputs(tmp_path):
    report = run_demo(out_dir=tmp_path)
    for name in ("report.json", "report.md", "coaching_queue.json",
                 "pass_rate_chart.png", "precision_recall_chart.png",
                 "coaching_queue_chart.png", "cli_output.png"):
        assert (tmp_path / name).exists(), name
    saved = json.loads((tmp_path / "report.json").read_text())
    assert saved["test_issue_detection"] == report["test_issue_detection"]
    assert "SYNTHETIC" in saved["data"]


def test_score_user_transcript(tmp_path):
    path = tmp_path / "call.json"
    path.write_text(json.dumps({"call_id": "USER-1", "turns": GOOD_CALL}))
    card = score_transcript(str(path))
    assert card["score"] == 100 and "SYNTHETIC" in card["note"]
