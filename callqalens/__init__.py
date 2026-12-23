"""CallQALens AI — voice-agent / call-center QA evaluation.

Scores labelled synthetic call transcripts for greeting, identity
verification, required disclosure, resolution, escalation handling,
sentiment trajectory, talk ratio, interruptions, and PII-leakage
detection; per-call scorecard + ranked coaching queue + precision/
recall vs ground-truth labels. Transcript input; speech-to-text is
upstream. Synthetic data only; no real-call accuracy is claimed.
"""
from .checks import detect_pii, run_all_checks, sentiment_score, talk_ratio
from .dataset import CHECKS, SCENARIOS, Call, generate_dataset, make_call
from .metrics import evaluate, prf
from .scoring import WEIGHTS, build_coaching_queue, grade, score_call

__version__ = "1.0.0"
__all__ = ["CHECKS", "SCENARIOS", "Call", "generate_dataset", "make_call",
           "detect_pii", "run_all_checks", "sentiment_score", "talk_ratio",
           "evaluate", "prf", "WEIGHTS", "build_coaching_queue", "grade",
           "score_call"]
