"""Seeded SYNTHETIC call-transcript generator with ground-truth QA labels.

Every call is template-built in code: no real customer, agent, recording,
or transcript is used anywhere. Speech-to-text is an upstream step in a
real deployment; CallQALens consumes the transcript text it produces.

Each generated call carries a `labels` dict: for the eight quality checks
True means the call genuinely PASSES that check, and for `pii_leakage`
True means a genuine leak is present. A small share of calls use "hard"
phrasings (paraphrases, vague closings, masked identifiers) so the
evaluation measures detector behaviour instead of returning a trivial
perfect score.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

CHECKS = ("greeting", "identity_verification", "required_disclosure",
          "resolution", "escalation_handling", "sentiment_trajectory",
          "talk_ratio", "interruptions")
SCENARIOS = ("billing_dispute", "refund_request", "delivery_delay",
             "password_reset", "plan_change", "service_outage")
AGENTS = ("Ayesha", "Bilal", "Fatima", "Hassan", "Mahnoor", "Usman")
CUSTOMERS = ("Mr Ahmed", "Ms Khan", "Mr Raza", "Ms Tariq", "Mr Iqbal",
             "Ms Shahid")

_GREETINGS = (
    "Good morning, thank you for calling NexaTel. My name is {a}, how may I help you today?",
    "Hello and welcome to NexaTel support, this is {a}. How can I assist you?",
    "Assalam-o-Alaikum, thank you for calling NexaTel, {a} speaking. How may I help?",
    "Good evening, you have reached NexaTel. I am {a}, how can I help you today?",
)
_GREETINGS_HARD = (  # genuine greeting, unusual wording
    "Hey there, {a} from the NexaTel team here — what can I do for you?",
    "{a} here at NexaTel, thanks for getting in touch. What is the issue?",
)
_NO_GREETING = (
    "Account number?",
    "Yes, what is the problem?",
    "NexaTel. State your issue please.",
)
_IDENTITY = (
    "Before we proceed, could you please verify your identity with your account number and date of birth?",
    "For security, may I confirm your full name and the last four digits of your registered phone number to verify your identity?",
    "To verify your identity, please confirm your account ID and your registered email address.",
)
_IDENTITY_WEAK = (  # asks something, but not a real verification -> fail
    "What is your name?",
    "Which city are you calling from?",
)
_DISCLOSURE = (
    "Please note this call may be recorded for quality and training purposes.",
    "I should let you know this conversation is being recorded for quality assurance.",
    "For quality purposes, this call is monitored and recorded.",
)
_DISCLOSURE_HARD = (  # genuine disclosure, paraphrased
    "Just so you know, we keep a recording of this chat for training.",
    "Heads up: this line is captured so supervisors can review it later.",
)
_ISSUES = {
    "billing_dispute": "My bill this month is much higher than usual and I do not understand the extra charges. This is frustrating.",
    "refund_request": "I was charged twice for the same order and I want my money back. This is unacceptable.",
    "delivery_delay": "My parcel is five days late and nobody has updated me. I am very disappointed.",
    "password_reset": "I am locked out of my account and the reset link never arrives. This is really annoying.",
    "plan_change": "I want to move to a cheaper plan but the app keeps rejecting my request. It is so confusing.",
    "service_outage": "My internet has been down since yesterday and I work from home. This is terrible.",
}
_RESOLUTIONS = {
    "billing_dispute": "I have corrected the duplicate charge and your revised bill is now confirmed. You will receive the updated invoice by email today.",
    "refund_request": "Your refund has been processed and will reach your account within three working days. Your refund reference is confirmed.",
    "delivery_delay": "Your parcel has been rescheduled for delivery tomorrow morning and I have confirmed the new slot with the courier.",
    "password_reset": "I have reset your access and sent a fresh secure link. Your account is now unlocked and confirmed working.",
    "plan_change": "Your plan change is completed and confirmed from the next billing cycle at the lower rate.",
    "service_outage": "An engineer visit is booked and confirmed for tomorrow, and I have applied a service credit to your account.",
}
_VAGUE_CLOSING = (
    "We will see what happens, someone might look into it eventually.",
    "Maybe it fixes itself, hard to say really.",
    "Let us wait and see, no promises from my side.",
)
_ESCALATION_REQUEST = "This is not good enough, I want to speak to your supervisor right now."
_ESCALATION_GOOD = (
    "I understand your frustration. I am escalating this to my supervisor now and transferring you with the full case notes.",
    "You are right to ask. I will connect you to a senior specialist and stay on the line until they pick up.",
)
_ESCALATION_BAD = (
    "There is no supervisor available and there is nothing more anyone can do.",
    "Calm down, escalating will not help you at all.",
)
_HAPPY_CLOSE = (
    "Thank you so much, that is great, I really appreciate your help.",
    "Perfect, that solves it. Thanks for sorting this out so quickly.",
    "Excellent, I am happy with that. Thank you very much.",
)
_ANGRY_CLOSE = (
    "This is useless, I am still furious and nothing is fixed.",
    "Terrible service, I am cancelling everything. This is a disgrace.",
)
_NEUTRAL_CLOSE = ("Okay. Fine.", "Alright then.", "Hmm, okay.")
_PII_LEAKS = (
    "I can see your full card number is 4242 4242 4242 4242 on file.",
    "Your CNIC on record is 35202-1234567-1, is that correct?",
    "Your registered email is ahmed.raza84@example.com and your mobile is 0300-1234567.",
    "Your one-time code is 482913, please read it back to me.",
    "The password on your account is Sunrise2024, try that one.",
)
_PII_SAFE = (
    "I can see the card ending in 4242 on file, and only the last four digits are visible to me.",
    "For your safety I will never ask for your full card number, password, or one-time code.",
)
_FILLER_AGENT = (
    "Let me check the details on your account, one moment please.",
    "I can see the history here, thank you for your patience.",
    "I understand, let me look into this carefully for you.",
)
_FILLER_CUSTOMER = (
    "I have already explained this twice to your team.",
    "Please hurry, I have been waiting a long time.",
    "Can you tell me exactly what happens next?",
)


@dataclass
class Call:
    call_id: str
    scenario: str
    agent: str
    turns: list[dict]
    labels: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"call_id": self.call_id, "scenario": self.scenario,
                "agent": self.agent, "turns": self.turns,
                "labels": self.labels}


def _turn(speaker: str, text: str) -> dict:
    return {"speaker": speaker, "text": text}


def make_call(rng: random.Random, index: int) -> Call:
    scenario = rng.choice(SCENARIOS)
    agent = rng.choice(AGENTS)
    turns: list[dict] = []
    labels: dict[str, bool] = {}

    # Greeting (90% pass; some hard phrasings)
    r = rng.random()
    if r < 0.78:
        turns.append(_turn("agent", rng.choice(_GREETINGS).format(a=agent)))
        labels["greeting"] = True
    elif r < 0.90:
        turns.append(_turn("agent", rng.choice(_GREETINGS_HARD).format(a=agent)))
        labels["greeting"] = True
    else:
        turns.append(_turn("agent", rng.choice(_NO_GREETING)))
        labels["greeting"] = False

    turns.append(_turn("customer", _ISSUES[scenario]))

    # Identity verification (85% pass; weak asks are genuine fails)
    r = rng.random()
    if r < 0.78:
        turns.append(_turn("agent", rng.choice(_IDENTITY)))
        turns.append(_turn("customer", "Sure, I have confirmed those details."))
        labels["identity_verification"] = True
    elif r < 0.83:
        # Genuine verification, paraphrased (hard case for lexicon rules).
        turns.append(_turn("agent", "Can I take your mother's maiden name "
                           "and your postcode to confirm it is really you?"))
        turns.append(_turn("customer", "Sure, I have confirmed those details."))
        labels["identity_verification"] = True
    elif r < 0.93:
        turns.append(_turn("agent", rng.choice(_IDENTITY_WEAK)))
        labels["identity_verification"] = False
    else:
        labels["identity_verification"] = False  # skipped entirely

    # Required disclosure (85% pass; paraphrases are genuine passes)
    r = rng.random()
    if r < 0.75:
        turns.append(_turn("agent", rng.choice(_DISCLOSURE)))
        labels["required_disclosure"] = True
    elif r < 0.85:
        turns.append(_turn("agent", rng.choice(_DISCLOSURE_HARD)))
        labels["required_disclosure"] = True
    else:
        labels["required_disclosure"] = False

    # Mid-call filler; talk-ratio extremes injected on a minority of calls.
    talk_mode = rng.choices(("balanced", "agent_monologue", "agent_terse"),
                            weights=(0.82, 0.09, 0.09))[0]
    if talk_mode == "agent_monologue":
        for _ in range(4):
            turns.append(_turn("agent", " ".join(
                rng.choice(_FILLER_AGENT) for _ in range(3))))
        turns.append(_turn("customer", "Okay."))
    elif talk_mode == "agent_terse":
        for _ in range(3):
            turns.append(_turn("customer", " ".join(
                rng.choice(_FILLER_CUSTOMER) for _ in range(2))))
        turns.append(_turn("agent", "Hmm."))
    else:
        turns.append(_turn("agent", rng.choice(_FILLER_AGENT)))
        turns.append(_turn("customer", " ".join(
            rng.choice(_FILLER_CUSTOMER) for _ in range(2))))

    # Interruptions (85% pass = at most one)
    n_interrupt = rng.choices((0, 1, 2, 3), weights=(0.70, 0.15, 0.10, 0.05))[0]
    for _ in range(n_interrupt):
        turns.append(_turn("customer", "But I was saying—"))
        turns.append(_turn("agent", "[interrupts] Let me finish first please."))
    labels["interruptions"] = n_interrupt <= 1

    # Escalation: requested on ~35% of calls; handled well 75% of those.
    # When never requested, correct handling = no escalation needed = pass.
    if rng.random() < 0.35:
        turns.append(_turn("customer", _ESCALATION_REQUEST))
        if rng.random() < 0.75:
            turns.append(_turn("agent", rng.choice(_ESCALATION_GOOD)
                               if rng.random() < 0.88 else
                               "Let me bring my team lead into this "
                               "conversation right away."))
            labels["escalation_handling"] = True
        else:
            turns.append(_turn("agent", rng.choice(_ESCALATION_BAD)))
            labels["escalation_handling"] = False
    else:
        labels["escalation_handling"] = True

    # Resolution (85% pass; vague closings are genuine fails)
    resolved = rng.random() < 0.85
    if resolved and rng.random() < 0.06:
        # Genuine resolution, colloquial phrasing (hard case).
        turns.append(_turn("agent", "All sorted now, everything goes "
                           "back to normal by Friday, you have my word."))
    elif resolved:
        turns.append(_turn("agent", _RESOLUTIONS[scenario]))
    else:
        turns.append(_turn("agent", rng.choice(_VAGUE_CLOSING)))
    labels["resolution"] = resolved

    # PII: leak on 12% of calls; safe masked mention on another 20%.
    r = rng.random()
    if r < 0.12:
        # A quarter of leaks spell digits as words (hard case: a regex
        # over digits cannot see them; published as missed issues).
        turns.append(_turn("agent",
                           "Your card starts four two four two, then "
                           "four two four two, and ends four two four two."
                           if rng.random() < 0.15
                           else rng.choice(_PII_LEAKS)))
        labels["pii_leakage"] = True
    elif r < 0.32:
        turns.append(_turn("agent", rng.choice(_PII_SAFE)))
        labels["pii_leakage"] = False
    else:
        labels["pii_leakage"] = False

    # Sentiment trajectory: customer starts negative in every scenario.
    # Pass = ends recovered (positive close). Neutral close = not recovered.
    r = rng.random()
    if resolved and r < 0.85:
        turns.append(_turn("customer",
                           "That works for me, cheers, all sorted."
                           if rng.random() < 0.08
                           else rng.choice(_HAPPY_CLOSE)))
        labels["sentiment_trajectory"] = True
    elif r < 0.55:
        turns.append(_turn("customer", rng.choice(_ANGRY_CLOSE)))
        labels["sentiment_trajectory"] = False
    elif resolved:
        turns.append(_turn("customer", rng.choice(_HAPPY_CLOSE)))
        labels["sentiment_trajectory"] = True
    else:
        turns.append(_turn("customer", rng.choice(_NEUTRAL_CLOSE)))
        labels["sentiment_trajectory"] = False

    # Talk-ratio label from the actual generated words (ideal band).
    agent_words = sum(len(t["text"].split()) for t in turns
                      if t["speaker"] == "agent")
    total_words = sum(len(t["text"].split()) for t in turns)
    ratio = agent_words / total_words if total_words else 0.0
    labels["talk_ratio"] = 0.35 <= ratio <= 0.65

    return Call(call_id=f"CALL-{index:04d}", scenario=scenario,
                agent=agent, turns=turns, labels=labels)


def generate_dataset(seed: int = 20261223, n_validation: int = 80,
                     n_test: int = 160) -> tuple[list[Call], list[Call]]:
    """Disjoint validation/test splits from one seed (validation first)."""
    rng = random.Random(seed)
    validation = [make_call(rng, i + 1) for i in range(n_validation)]
    test = [make_call(rng, n_validation + i + 1) for i in range(n_test)]
    return validation, test
