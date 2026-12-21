"""Reliability checks for the engine. Run: python selftest.py  (also runs inside the app)."""
from __future__ import annotations

import sys

from engine import MAX_LEN, analyse, build_questions

CAFE = ("Make an Instagram-style website for my cafe. It needs a menu. It also needs a contact form. "
        "Should look clean and modern. Launch ASAP.")
CANTEEN = ("We need a Swiggy-like app for our college canteen. It must include online ordering and UPI payment. "
           "I will send the menu and logo. Ready by 15 March. Keep it simple.")


def _labels(r, status, cat=None):
    return [i.label.lower() for i in r.items if i.status == status and (cat is None or i.cat == cat)]


def _keys(r):
    return [m.key for m in r.missing]


def _invariants(text):
    r = analyse(text)
    for it in r.items:
        assert it.ranges, "item without a range"
        for s, e, t in it.ranges:
            assert t and text[s:e] == t, f"quote not in original: {t!r}"
    conf = [i for i in r.items if i.status == "confirmed"]
    for a in range(len(conf)):
        for b in range(a + 1, len(conf)):
            x, y = conf[a].ranges[0], conf[b].ranges[0]
            assert not (x[0] < y[1] and x[1] > y[0]), "confirmed items overlap"
    assert r.dropped == 0, f"dropped {r.dropped}"


def _checks():
    def empty():
        r = analyse("")
        assert not r.items and len(r.missing) == 4, f"{len(r.items)} items, {len(r.missing)} missing"

    def spaces():
        analyse("   \n  ")

    def cafe_conf():
        l = _labels(analyse(CAFE), "confirmed")
        assert "menu" in l and "contact form" in l, l

    def cafe_unclear():
        w = [i.word for i in analyse(CAFE).items if i.status == "unclear"]
        assert {"clean", "modern", "asap"} <= set(w), w

    def cafe_missing():
        assert _keys(analyse(CAFE)) == ["deadline", "scope", "done", "content"]

    def canteen_missing():
        k = _keys(analyse(CANTEEN))
        assert "deadline" not in k and "content" not in k and "scope" in k and "done" in k, k

    def canteen_conf():
        r = analyse(CANTEEN)
        assert len(_labels(r, "confirmed", "date")) == 1 and len(_labels(r, "confirmed", "responsibility")) == 1

    def one_liner():
        w = [i.word for i in analyse("Build a modern website quickly.").items if i.status == "unclear"]
        assert "modern" in w and "quickly" in w, w

    def long_text():
        s = ""
        while len(s) < MAX_LEN:
            s += "It needs a page. "
        _invariants(s[:MAX_LEN])

    def repeated():
        u = [i for i in analyse("fast fast fast").items if i.status == "unclear"]
        assert len(u) == 1 and len(u[0].ranges) == 3, len(u)

    def case():
        u = [i for i in analyse("Need it ASAP. Yes asap.").items if i.status == "unclear"]
        assert len(u) == 1, len(u)

    def date_stops():
        r = analyse("It needs a contact form by Friday.")
        assert "contact form" in _labels(r, "confirmed", "feature")
        assert "deadline: by friday" in _labels(r, "confirmed", "date")

    def budget():
        assert len(_labels(analyse("Budget is ₹5000."), "confirmed", "constraint")) == 1

    def provider_yes():
        assert "content" not in _keys(analyse("Client will provide the logo and text."))

    def provider_no():
        assert "content" in _keys(analyse("It needs a logo."))

    def scope_yes():
        assert "scope" not in _keys(analyse("Make a site with two pages."))

    def q_order():
        r = analyse(CAFE)
        q = build_questions(r.items, r.missing)
        rank = {"high": 0, "medium": 1, "low": 2}
        assert all(rank[q[i - 1].priority] <= rank[q[i].priority] for i in range(1, len(q))), "order broken"
        assert "ASAP" in q[0].text or "deadline" in q[0].text.lower(), q[0].text

    def q_once():
        r = analyse(CAFE)
        n = [x for x in build_questions(r.items, r.missing) if "ASAP" in x.text or "deadline" in x.text.lower()]
        assert len(n) == 1, f"{len(n)} questions"

    return [
        ("Empty text does not crash and shows four missing items", empty),
        ("Only spaces does not crash", spaces),
        ("Cafe sample: confirmed menu and contact form", cafe_conf),
        ("Cafe sample: clean, modern and ASAP are Unclear", cafe_unclear),
        ("Cafe sample: four standard gaps are Missing", cafe_missing),
        ("Canteen sample: deadline and content provider found", canteen_missing),
        ("Canteen sample: date and responsibility confirmed", canteen_conf),
        ("Problem-statement example: modern and quickly are Unclear", one_liner),
        ("Every quote is found word for word (cafe)", lambda: _invariants(CAFE)),
        ("Every quote is found word for word (canteen)", lambda: _invariants(CANTEEN)),
        ("Awkward input: HTML tags", lambda: _invariants("<script>alert(1)</script> Build a <b>modern</b> site. It needs a form.")),
        ("Awkward input: emoji and Hindi text", lambda: _invariants("हमें एक modern वेबसाइट चाहिए 🚀 It needs a login by Friday.")),
        ("Awkward input: very long text (5000 characters)", long_text),
        ("Repeated vague word is one Unclear item with many places", repeated),
        ("Upper and lower case ASAP are the same item", case),
        ("A date stops the feature phrase (contact form by Friday)", date_stops),
        ("Budget amount is a Confirmed constraint", budget),
        ("Content provider resolved by “Client will provide the logo”", provider_yes),
        ("“needs a logo” alone does not say who provides content", provider_no),
        ("“two pages” settles scope size", scope_yes),
        ("Questions: High before Low, deadline question first", q_order),
        ("Questions: ASAP and deadline are asked once, not twice", q_once),
    ]


def run() -> list[tuple[str, bool, str]]:
    out = []
    for name, fn in _checks():
        try:
            fn()
            out.append((name, True, ""))
        except Exception as exc:  # a failed check is a result, not a crash
            out.append((name, False, f"{type(exc).__name__}: {exc}"))
    return out


if __name__ == "__main__":
    results = run()
    for name, ok, detail in results:
        print(("PASS  " if ok else "FAIL  ") + name + (f"  ({detail})" if detail else ""))
    passed = sum(ok for _, ok, _ in results)
    print(f"\n{passed} of {len(results)} checks passed")
    sys.exit(0 if passed == len(results) else 1)
