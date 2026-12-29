"""Turn an email into a table row, and flag anything a person should check.

The AI model only suggests. Fixed rules in check() decide whether the
suggestion is accepted, so the model can't quietly invent a name or request.
"""
import re
from dataclasses import dataclass, field

from .model import ModelError

URGENCY = ("low", "normal", "high")
URGENT_WORDS = re.compile(
    r"\b(urgent|urgently|asap|immediately|right away|can(?:no|')t log ?in|not working|down)\b", re.I
)
SIGN_OFF = re.compile(
    r"^(?:thanks|thank you|regards|best|best regards|kind regards|cheers)[,.!]?\s*\n+\s*([^\n]{2,40})\s*$",
    re.I | re.M,
)
GREETING = re.compile(r"^(hi|hello|hey|dear)\b", re.I)


@dataclass
class Ticket:
    name: str
    request: str
    urgency: str
    source: str  # "model" or "rules"
    problems: list = field(default_factory=list)

    @property
    def needs_review(self):
        return bool(self.problems)


def _flat(text):
    return re.sub(r"\s+", " ", text).strip().lower()


def rule_based(email):
    """A simple reader that needs no AI model."""
    sign_off = SIGN_OFF.search(email)
    body = email[: sign_off.start()] if sign_off else email
    lines = [line.strip() for line in body.splitlines()]
    text = " ".join(line for line in lines if line and not GREETING.match(line))
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    asks = [s for s in sentences if re.search(r"\?|\b(please|could you|can you|need|want)\b", s, re.I)]
    return {
        "name": sign_off.group(1).strip() if sign_off else "",
        "request": (asks or sentences or [""])[0],
        "urgency": "high" if URGENT_WORDS.search(email) else "normal",
    }


def check(email, data):
    """Return the reasons this result can't be trusted without a person."""
    problems = []
    name, request, urgency = (data.get(k) for k in ("name", "request", "urgency"))
    if not isinstance(name, str) or not name.strip():
        problems.append("no name found")
    elif _flat(name) not in _flat(email):
        problems.append("name is not in the email")
    if not isinstance(request, str) or not request.strip():
        problems.append("no request found")
    elif _flat(request) not in _flat(email):
        problems.append("request is not a quote from the email")
    if urgency not in URGENCY:
        problems.append("unknown urgency")
    elif urgency != "high" and URGENT_WORDS.search(email):
        problems.append("email sounds urgent but was not marked high")
    return problems


def process(email, model=None):
    """Read one email. `model` is a function: email text -> dict."""
    extra, source = [], "rules"
    if model is None:
        data = rule_based(email)
    else:
        try:
            data, source = model(email), "model"
        except ModelError as error:
            data, extra = rule_based(email), [f"model failed, used rules: {error}"]
    clean = {k: v.strip() if isinstance(v, str) else "" for k, v in
             ((k, data.get(k)) for k in ("name", "request", "urgency"))}
    return Ticket(**clean, source=source, problems=extra + check(email, data))
