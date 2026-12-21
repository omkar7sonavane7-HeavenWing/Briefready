"""BriefReady engine: rule-based analysis of a pasted project request.

No AI, no network, no storage. Every Confirmed or Unclear item must carry a quote
that is found word for word in the request, otherwise it is dropped.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

MAX_LEN = 5000

# ---------------------------------------------------------------- vague words
TIME = ["asap", "urgent", "urgently", "quickly", "quick", "fast", "soon", "immediately"]
STYLE = ["modern", "clean", "sleek", "nice", "beautiful", "attractive", "minimal", "professional",
         "premium", "creative", "unique", "stylish", "elegant"]
EASE = ["simple", "easy", "intuitive", "user-friendly", "lightweight"]
MONEY = ["cheap", "affordable", "low-cost"]
WHY = {
    "time": "A time word with no date. Ask for a real date.",
    "style": "A style word. Everyone pictures something different.",
    "ease": "An ease word. It does not say who it is easy for, or how.",
    "money": "A money word with no amount.",
}


def _kind(word: str) -> str:
    return ("time" if word in TIME else "style" if word in STYLE
            else "ease" if word in EASE else "money")


_vague_words = sorted(TIME + STYLE + EASE + MONEY, key=len, reverse=True)
RE_VAGUE = re.compile(r"\b(?:" + "|".join(w.replace("-", "[- ]") for w in _vague_words) + r")\b", re.I | re.A)

# ------------------------------------------------------------ stated details
_NUM = r"(?:\d|a|an|one|two|three|four|five|six|seven|ten)"
STOP_F = rf"(?=\s+(?:by|before|until|within)\b|\s+in\s+{_NUM}\b|[.,;!?\n]|\Z)"
STOP_D = rf"(?=\s+(?:for|by|before|until|within|that|which|so)\b|\s+in\s+{_NUM}\b|[.,;!?\n]|\Z)"
FLAGS = re.I | re.A

RE_DELIV = re.compile(
    r"\b(?:build|make|create|design|develop|set up)\s+(?:(?:me|us)\s+)?(?:(?:an?|the|our|my)\s+)?"
    r"([^.,;!?\n]+?)" + STOP_D, FLAGS)
RE_FEAT = re.compile(
    r"\b(?:needs?|must(?:\s+also)?|should\s+(?:have|include)|includes?|wants?|requires?|required|has\s+to\s+have)"
    r"\s+(?:(?:an?|the|some)\s+)?([^.,;!?\n]+?)" + STOP_F, FLAGS)

_MON = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
        r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
_DAY = r"(?:mon|tues|wednes|thurs|fri|satur|sun)day"
_DATE = (rf"(?:(?:next\s+)?{_DAY}|tomorrow|today|\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?{_MON}\.?(?:,?\s+\d{{4}})?|"
         rf"{_MON}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s+\d{{4}})?|\d{{1,2}}[/-]\d{{1,2}}(?:[/-]\d{{2,4}})?)")
RE_DATE1 = re.compile(rf"\b(?:by|before|on|until|due(?:\s+on)?)\s+(?:the\s+)?{_DATE}\b", FLAGS)
RE_DATE2 = re.compile(r"\b(?:in|within)\s+(?:a|an|\d+|one|two|three|four|five|six|seven|eight|nine|ten)"
                      r"\s+(?:hours?|days?|weeks?|months?)\b", FLAGS)
RE_DATE3 = re.compile(r"\b\d+\s*(?:days?|weeks?|months?)\b", FLAGS)
RE_BUDGET = re.compile(r"\bbudget\b[^.,;!?\n]*", FLAGS)
RE_MONEY = re.compile(r"(?:\b(?:rs\.?|inr)|[₹$])\s?\d[\d,]*(?:\.\d+)?(?:\s*(?:k|lakhs?|crores?))?", FLAGS)
RE_RESP = re.compile(
    r"\b(?:i|we|you|client|customer|they)\s+(?:will|shall|can|'ll|am going to|are going to)\s+"
    r"(?:provide|send|supply|give|share|write|handle|pay|review|approve|design|host|deliver)\b[^.,;!?\n]*", FLAGS)

CONTENT_WORDS = re.compile(r"\b(content|text|copy|images?|photos?|logos?|material|menu|data|videos?)\b", FLAGS)
PROVIDE_1 = re.compile(r"\b(?:provide|provided|supply|supplied|send|share)\b[^.!?\n]{0,60}"
                       r"\b(?:content|text|copy|images?|photos?|logo|material)\b", FLAGS)
PROVIDE_2 = re.compile(r"\b(?:content|text|copy|images?|photos?|logo|material)\b[^.!?\n]{0,40}"
                       r"\b(?:provided|supplied|from (?:me|us|the client))\b", FLAGS)
SCOPE = re.compile(
    r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:static\s+|main\s+|separate\s+)?"
    r"(?:pages?|screens?|sections?|products?|items?|copies|posters?|logos?|videos?|slides?|modules?|features?|"
    r"reports?|members?|users?)\b|\b(?:landing|single|one)[- ]page\b", FLAGS)
DONE = re.compile(r"\b(?:done when|complete when|finished when|ready when|acceptance|success (?:means|criteria)|"
                  r"sign[- ]?off|approved by|will be considered)\b", FLAGS)


# ----------------------------------------------------------------- data types
@dataclass
class Item:
    """One point found in the request. Confirmed or Unclear. Always has a quote."""
    id: int
    status: str                      # "confirmed" | "unclear"
    cat: str                         # deliverable, feature, date, constraint, responsibility, vague
    label: str
    ranges: list[tuple[int, int, str]]   # (start, end, exact text) in the original
    kind: str = ""                   # for unclear: time, style, ease, money
    word: str = ""
    why: str = ""

    @property
    def quote(self) -> str:
        return self.ranges[0][2]


@dataclass
class Missing:
    key: str
    label: str
    why: str
    priority: str
    question: str


@dataclass
class Question:
    id: int
    text: str
    priority: str
    why: str = ""


@dataclass
class Analysis:
    items: list[Item] = field(default_factory=list)
    missing: list[Missing] = field(default_factory=list)
    dropped: int = 0


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def _clean(label: str) -> str:
    label = re.sub(r"^(?:to\s+)?(?:include|have|support)\s+(?:(?:an?|the|some)\s+)?", "", label, flags=re.I)
    label = re.sub(r"\s+(?:quickly|asap|fast|soon|urgently|immediately|too|also)$", "", label, flags=re.I)
    return label.strip()


def _scan(regex: re.Pattern, text: str):
    for m in regex.finditer(text):
        if m.end() == m.start():
            continue
        s = m.start()
        yield m, s, s + len(m.group(0).rstrip())


# ------------------------------------------------------------------- analyse
def analyse(text: str) -> Analysis:
    text = "" if text is None else str(text)
    items: list[Item] = []
    taken: list[tuple[int, int]] = []

    def free(s: int, e: int) -> bool:
        return not any(s < te and e > ts for ts, te in taken)

    def add(cat: str, label: str, s: int, e: int) -> None:
        if e <= s or not free(s, e):
            return
        taken.append((s, e))
        items.append(Item(0, "confirmed", cat, label, [(s, e, text[s:e])]))

    for _, s, e in _scan(RE_DATE1, text):
        add("date", "Deadline: " + text[s:e], s, e)
    for _, s, e in _scan(RE_DATE2, text):
        add("date", "Deadline: " + text[s:e], s, e)
    for _, s, e in _scan(RE_DATE3, text):
        add("date", "Time frame: " + text[s:e], s, e)
    for _, s, e in _scan(RE_BUDGET, text):
        add("constraint", _cap(text[s:e]), s, e)
    for _, s, e in _scan(RE_MONEY, text):
        add("constraint", "Amount: " + text[s:e], s, e)
    for _, s, e in _scan(RE_RESP, text):
        add("responsibility", _cap(text[s:e]), s, e)
    for m, s, e in _scan(RE_DELIV, text):
        label = _clean(m.group(1))
        if label:
            add("deliverable", label, s, e)
    for m, s, e in _scan(RE_FEAT, text):
        label = _clean(m.group(1))
        if label:
            kind = "constraint" if re.match(r"(?:work|run|load|open|be|support)\b", label, re.I) else "feature"
            add(kind, label, s, e)

    groups: dict[str, list[tuple[int, int, str]]] = {}
    for _, s, e in _scan(RE_VAGUE, text):
        key = re.sub(r"\s+", "-", text[s:e].lower())
        groups.setdefault(key, []).append((s, e, text[s:e]))
    for key, ranges in groups.items():
        kind = _kind(key)
        items.append(Item(0, "unclear", "vague", f"“{ranges[0][2]}” is open to interpretation",
                          ranges, kind=kind, word=key, why=WHY[kind]))

    items.sort(key=lambda it: it.ranges[0][0])

    # Quote check: no exact quote in the original, no Confirmed.
    good = [it for it in items if it.ranges and all(r[2] and text[r[0]:r[1]] == r[2] for r in it.ranges)]
    dropped = len(items) - len(good)
    for n, it in enumerate(good, 1):
        it.id = n

    has_date = any(it.cat == "date" for it in good)
    content_ok = (any(it.cat == "responsibility" and CONTENT_WORDS.search(it.quote) for it in good)
                  or bool(PROVIDE_1.search(text)) or bool(PROVIDE_2.search(text)))
    missing: list[Missing] = []
    if not has_date:
        missing.append(Missing("deadline", "Deadline", "No date or time frame is given.", "high",
                               "What is the exact deadline, and is it fixed or flexible?"))
    if not SCOPE.search(text):
        missing.append(Missing("scope", "Scope size (pages, screens or quantity)",
                               "The request does not say how much to build.", "high",
                               "How many pages, screens or items are included, and what should each one do?"))
    if not DONE.search(text):
        missing.append(Missing("done", "Definition of done",
                               "Nothing says what must be true for the work to count as finished.", "high",
                               "What needs to be true for you to consider this finished?"))
    if not content_ok:
        missing.append(Missing("content", "Who provides the content",
                               "Nothing says who supplies the text, images or logo.", "medium",
                               "Who will provide the text, images and other content, and by when?"))
    return Analysis(good, missing, dropped)


def build_questions(items: list[Item], missing: list[Missing]) -> list[Question]:
    """Ranked questions: High first, then Medium, then Low. Asks about a date only once."""
    qs: list[tuple[str, str, str]] = []
    unclear = [i for i in items if i.status == "unclear"]
    time_word = next((i for i in unclear if i.kind == "time"), None)
    deadline_missing = any(m.key == "deadline" for m in missing)
    for m in missing:
        text = m.question
        if m.key == "deadline" and time_word:
            text = f"What exact date does “{time_word.quote}” mean, and is it fixed or flexible?"
        qs.append((text, m.priority, m.why))
    for i in unclear:
        w, p = i.quote, "low"
        if i.kind == "time":
            if deadline_missing:
                continue
            text, p = f"What date does “{w}” mean?", "high"
        elif i.kind == "money":
            text, p = f"What amount do you mean by “{w}”?", "medium"
        elif i.kind == "ease":
            text = f"Who will use it, and what must feel “{w}” for them?"
        else:
            text = f"What do you mean by “{w}”? An example you like helps."
        qs.append((text, p, i.why))
    rank = {"high": 0, "medium": 1, "low": 2}
    ordered = sorted(enumerate(qs), key=lambda t: (rank[t[1][1]], t[0]))
    return [Question(n, q[0], q[1], q[2]) for n, (_, q) in enumerate(ordered, 1)]
