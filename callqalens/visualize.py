"""Pillow-only charts + CLI capture. Every number drawn comes from the
real evaluation run passed in by the CLI."""
from __future__ import annotations

from PIL import Image, ImageDraw, ImageFont

_FONT_PATHS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
BG = (18, 22, 30)
TEXT = (240, 244, 248)
MUTED = (180, 190, 200)
GREEN = (74, 222, 128)
BLUE = (56, 189, 248)
AMBER = (251, 191, 36)
RED = (248, 113, 113)
PURPLE = (192, 132, 252)
ORANGE = (251, 146, 60)
TEAL = (45, 212, 191)
PINK = (244, 114, 182)


def font(size: int):
    for p in _FONT_PATHS:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _canvas(w=920, h=560, title=""):
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    d.text((24, 16), title, fill=TEXT, font=font(19))
    return img, d


def pass_rate_chart(pass_rates: dict, mean_score: float) -> Image.Image:
    """Detector pass rate per QA dimension on the synthetic test set."""
    img, d = _canvas(title="QA pass rate by dimension (synthetic test calls)")
    colours = [BLUE, GREEN, TEAL, AMBER, PURPLE, PINK, ORANGE, RED, GREEN]
    labels = {"greeting": "greeting", "identity_verification": "identity verify",
              "required_disclosure": "disclosure", "resolution": "resolution",
              "escalation_handling": "escalation", "sentiment_trajectory": "sentiment recovery",
              "talk_ratio": "talk ratio", "interruptions": "interruptions",
              "pii_leakage": "no PII leak"}
    for i, (name, rate) in enumerate(pass_rates.items()):
        y = 66 + i * 50
        colour = colours[i % len(colours)]
        d.text((40, y), labels.get(name, name), fill=TEXT, font=font(15))
        d.rectangle([240, y, 240 + rate * 520, y + 24], fill=colour)
        d.text((250 + rate * 520, y + 2), f"{rate:.1%}", fill=colour,
               font=font(16))
    d.text((40, 522), f"mean QA score {mean_score:.1f}/100   "
           "(synthetic transcripts; speech-to-text upstream)",
           fill=MUTED, font=font(14))
    return img


def precision_recall_chart(metrics: dict) -> Image.Image:
    """Issue-detection precision/recall/F1 overall + compliance checks."""
    img, d = _canvas(title="Issue-detection precision / recall vs ground truth (synthetic)")
    o, per = metrics["overall"], metrics["per_check"]
    rows = [("overall precision", o["precision"], BLUE),
            ("overall recall", o["recall"], RED),
            ("overall F1", o["f1"], AMBER),
            ("PII-leak recall", per["pii_leakage"]["recall"], GREEN),
            ("identity recall", per["identity_verification"]["recall"], TEAL),
            ("disclosure recall", per["required_disclosure"]["recall"], PURPLE),
            ("resolution recall", per["resolution"]["recall"], ORANGE),
            ("exact scorecards", metrics["exact_scorecard_rate"], PINK)]
    for i, (label, value, colour) in enumerate(rows):
        y = 66 + i * 52
        d.text((40, y), label, fill=TEXT, font=font(15))
        d.rectangle([240, y, 240 + value * 520, y + 24], fill=colour)
        d.text((250 + value * 520, y + 2), f"{value:.3f}", fill=colour,
               font=font(16))
    d.text((40, 522), f"issues caught TP {o['tp']}  false alarms FP {o['fp']}  "
           f"missed FN {o['fn']}   (synthetic; not real-call accuracy)",
           fill=MUTED, font=font(14))
    return img


def coaching_queue_chart(queue: list[dict]) -> Image.Image:
    """Top coaching priorities: compliance risk ranked first."""
    img, d = _canvas(title="Ranked coaching queue — top 8 (synthetic test calls)")
    if not queue:
        d.text((40, 80), "No coaching needed: every call passed.",
               fill=GREEN, font=font(17))
        return img
    peak = max(q["priority"] for q in queue[:8]) or 1
    for i, q in enumerate(queue[:8]):
        y = 70 + i * 58
        colour = RED if "pii_leakage" in q["failed_checks"] else AMBER
        d.rectangle([40, y, 40 + q["priority"] / peak * 520, y + 24],
                    fill=colour)
        d.text((50 + q["priority"] / peak * 520, y + 2),
               f"priority {q['priority']}", fill=colour, font=font(15))
        d.text((40, y + 28),
               f"#{q['rank']} {q['call_id']} {q['agent']} {q['scenario']} "
               f"score {q['score']}/100 — {', '.join(q['failed_checks'][:3])}",
               fill=TEXT, font=font(13))
    d.text((40, 522), "red = PII leakage caught (urgent coaching)",
           fill=MUTED, font=font(14))
    return img


def cli_capture(lines: list[str], width: int = 1040) -> Image.Image:
    lh = 24
    img = Image.new("RGB", (width, lh * len(lines) + 36), (12, 15, 20))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, width, 30], fill=(30, 36, 46))
    d.text((12, 6), "callqalens — demo run (real output)",
           fill=(200, 210, 220), font=font(15))
    for i, line in enumerate(lines):
        colour = AMBER if line.startswith("$") else (215, 224, 232)
        d.text((14, 38 + i * lh), line, fill=colour, font=font(15))
    return img
