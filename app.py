"""BriefReady: paste a client's project request, get what is confirmed, unclear and missing,
an editable brief, a checklist and ranked questions. Pure Python (Streamlit)."""
import re

import pandas as pd
import streamlit as st

import selftest
from engine import MAX_LEN, analyse, build_questions

st.set_page_config(page_title="BriefReady", page_icon="📝", layout="wide")
ss = st.session_state

SAMPLES = {
    "Cafe website": "Make an Instagram-style website for my cafe. It needs a menu. It also needs a contact form. "
                    "Should look clean and modern. Launch ASAP.",
    "Canteen app": "We need a Swiggy-like app for our college canteen. It must include online ordering and UPI payment. "
                   "I will send the menu and logo. Ready by 15 March. Keep it simple.",
    "One-liner": "Build a modern website quickly.",
}
CAT = {"deliverable": "Deliverable", "feature": "Feature", "date": "Date", "constraint": "Constraint",
       "responsibility": "Responsibility", "vague": "Vague wording"}
PRIORITY_BADGE = {"high": ":red-badge[High]", "medium": ":orange-badge[Medium]", "low": ":blue-badge[Low]"}
CHECK_COLS = ["Done", "Item", "Status"]

for key, default in {"req": "", "res": None, "run": 0, "brief_text": "", "brief_auto": "", "check_auto": [],
                     "check_current": [], "check_ver": 0, "questions": [], "q_touched": False, "q_uid": 0,
                     "built_sig": (), "stale": False}.items():
    ss.setdefault(key, default)


# ------------------------------------------------------------------ helpers
_PUNCT = re.compile(r"([!-/:-@\[-`{-~])")


def md(text: str) -> str:
    """Escape every ASCII punctuation mark so pasted text can never become markdown."""
    return _PUNCT.sub(r"\\\1", text)


def analysis():
    return ss.res["analysis"]


def is_kept(kind: str, ident) -> bool:
    return ss.get(f"keep_{ss.res['run']}_{kind}{ident}", True)


def kept_items():
    return [i for i in analysis().items if is_kept("i", i.id)]


def kept_missing():
    return [m for m in analysis().missing if is_kept("m", m.key)]


def signature() -> tuple:
    return (tuple(i.id for i in kept_items()), tuple(m.key for m in kept_missing()))


def highlighted(text: str, items) -> str:
    """The original request with phrases marked. Green = confirmed, orange = unclear."""
    cuts = {0, len(text)}
    for it in items:
        for s, e, _ in it.ranges:
            cuts.update((s, e))
    out = []
    ordered = sorted(cuts)
    for a, b in zip(ordered, ordered[1:]):
        seg = text[a:b]
        covering = [it for it in items if any(s <= a and e >= b for s, e, _ in it.ranges)]
        if not covering:
            out.append(md(seg).replace("\n", "  \n"))
            continue
        unclear = any(c.status == "unclear" for c in covering)
        colour = "orange" if unclear else "green"
        out.append(f":{colour}-background[{md(seg.replace(chr(10), ' '))}]")
    return "".join(out)


# ------------------------------------------------------------------ outputs
def make_brief() -> str:
    items, missing = kept_items(), kept_missing()
    conf = lambda *cats: [i.label for i in items if i.status == "confirmed" and i.cat in cats]
    bullets = lambda rows, none: "\n".join(f"- {r}" for r in rows) if rows else f"- {none}"
    open_points = [f"{m.label}: To be confirmed" for m in missing]
    open_points += [f"Meaning of “{i.quote}”: To be confirmed" for i in items if i.status == "unclear"]
    return "\n\n".join([
        "PROJECT BRIEF (DRAFT, from the pasted request only)",
        'ORIGINAL REQUEST (QUOTED)\n"' + ss.res["text"].strip() + '"',
        "CONFIRMED DELIVERABLES AND FEATURES\n" + bullets(conf("deliverable", "feature"), "To be confirmed"),
        "CONFIRMED CONSTRAINTS\n" + bullets(conf("constraint"), "None stated in the request."),
        "CONFIRMED DATES\n" + bullets(conf("date"), "None stated in the request."),
        "CONFIRMED RESPONSIBILITIES\n" + bullets(conf("responsibility"), "None stated in the request."),
        "STILL TO BE CONFIRMED\n" + bullets(open_points, "Nothing flagged."),
    ])


def make_check() -> list:
    rows = [{"Done": False, "Item": i.label, "Status": "Confirmed"}
            for i in kept_items() if i.status == "confirmed" and i.cat in ("deliverable", "feature")]
    rows += [{"Done": False, "Item": m.label, "Status": "To be confirmed"} for m in kept_missing()]
    return rows


def make_questions() -> list:
    ranked = build_questions(kept_items(), kept_missing())
    questions = []
    for q in ranked:
        ss.q_uid += 1
        questions.append({"id": ss.q_uid, "priority": q.priority, "text": q.text})
    return questions


def reset_outputs() -> None:
    """Build brief, checklist and questions fresh from the review. Replaces any edits."""
    ss.brief_auto = make_brief()
    ss.brief_text = ss.brief_auto
    ss.check_auto = make_check()
    ss.check_current = [dict(r) for r in ss.check_auto]
    ss.check_ver += 1
    ss.questions = make_questions()
    ss.q_touched = False
    ss.built_sig = signature()
    ss.stale = False


def check_edited() -> bool:
    now = [(r["Item"], r["Status"]) for r in ss.check_current]
    return now != [(r["Item"], r["Status"]) for r in ss.check_auto]


def sync_outputs() -> None:
    """Keep outputs in step with Keep/Remove. Parts the user edited are left alone and flagged."""
    sig = signature()
    if sig == ss.built_sig:
        return
    stale = False
    if ss.brief_text == ss.brief_auto:
        ss.brief_auto = make_brief()
        ss.brief_text = ss.brief_auto
    else:
        stale = True
    if not check_edited():
        ss.check_auto = make_check()
        ss.check_current = [dict(r) for r in ss.check_auto]
        ss.check_ver += 1
    else:
        stale = True
    if not ss.q_touched:
        ss.questions = make_questions()
    else:
        stale = True
    ss.built_sig = sig
    ss.stale = ss.stale or stale


# ------------------------------------------------------------------ question editing
def q_touch() -> None:
    ss.q_touched = True


def q_move(i: int, step: int) -> None:
    j = i + step
    if 0 <= j < len(ss.questions):
        ss.questions[i], ss.questions[j] = ss.questions[j], ss.questions[i]
        ss.q_touched = True


def q_delete(i: int) -> None:
    ss.questions.pop(i)
    ss.q_touched = True


def q_add() -> None:
    ss.q_uid += 1
    ss.questions.append({"id": ss.q_uid, "priority": "medium", "text": ""})
    ss.q_touched = True


def use_sample(name: str) -> None:
    ss.req = SAMPLES[name]


def review() -> None:
    text = ss.req.replace("\r\n", "\n")
    if not text.strip():
        st.warning("Paste a project request to begin.")
        return
    if len(text) > MAX_LEN:
        st.error(f"That is {len(text)} characters. The limit is {MAX_LEN}. "
                 "Shorten it, or paste one request at a time.")
        return
    try:
        with st.spinner("Reviewing…"):
            if ss.get("sim_fail"):
                raise RuntimeError("Simulated failure")
            result = analyse(text)
    except Exception:
        ss.res = None
        st.error("We couldn’t review this request. Your text is still here. "
                 "Press Review request to try again, or edit the request. No partial brief is shown.")
        return
    ss.run += 1
    ss.res = {"text": text, "analysis": result, "run": ss.run}
    reset_outputs()


# ------------------------------------------------------------------ page
st.title("BriefReady")
st.markdown("**Paste the message. Get the questions it forgot to answer.**")
st.caption("Like a waiter repeating your order back before the kitchen starts cooking. "
           "Team NexorOS · KK Wagh College of Engineering")

with st.container(border=True):
    st.subheader("1. Paste the project request")
    st.text_area("Project request", key="req", height=150, label_visibility="collapsed",
                 placeholder="Paste a chat message or email from your client…")
    count_col, sample_col = st.columns([1, 3], vertical_alignment="center")
    count_col.caption(f"{len(ss.req)} / {MAX_LEN}")
    with sample_col:
        st.caption("Try a sample:")
        cols = st.columns(len(SAMPLES))
        for col, name in zip(cols, SAMPLES):
            col.button(name, key=f"sample_{name}", on_click=use_sample, args=(name,), width="stretch")
    go = st.button("Review request", type="primary")
    st.caption("Runs in this session. Your text is not stored and not sent to any AI service.")
    if go:
        review()

if ss.res:
    sync_outputs()
    A = analysis()
    text = ss.res["text"]

    # ---------------------------------------------------------- 2 review
    st.subheader("2. Review")
    n_c = sum(1 for i in kept_items() if i.status == "confirmed")
    n_u = sum(1 for i in kept_items() if i.status == "unclear")
    st.markdown(f":green-badge[{n_c} Confirmed] :orange-badge[{n_u} Unclear] :red-badge[{len(kept_missing())} Missing]")
    if len(text.split()) < 6:
        st.info("This request is very short, so most points will be Missing.")
    if not any(i.status == "confirmed" for i in A.items):
        st.info("Nothing here is specific enough to confirm yet. That is a valid result, not an error.")
    if not A.missing:
        st.info("No missing decisions were detected. Check the Unclear items before starting work.")
    if A.dropped:
        st.caption(f"{A.dropped} point(s) were dropped because their quote could not be found in your text.")
    if ss.stale:
        st.warning("You changed the review after editing the brief, checklist or questions below. "
                   "Rebuilding replaces your edits.")
        st.button("Rebuild from the review", on_click=reset_outputs)

    left, right = st.columns([2, 3], gap="large")
    with left:
        st.markdown("##### Original request")
        with st.container(border=True):
            st.markdown(highlighted(text, kept_items()))
        st.caption("Read-only. Green is confirmed, orange is unclear. Missing points have no phrase to show.")
    with right:
        def card(kind, ident, badge, label, caption):
            keep = is_kept(kind, ident)
            with st.container(border=True):
                a, b = st.columns([4, 1], vertical_alignment="center")
                shown = md(label)
                a.markdown(f"{badge} {'~~' + shown + '~~' if not keep else '**' + shown + '**'}")
                if caption:
                    a.caption(caption)
                b.toggle("Keep", value=True, key=f"keep_{ss.res['run']}_{kind}{ident}")

        for status, name, colour in (("confirmed", "Confirmed", "green"), ("unclear", "Unclear", "orange")):
            group = [i for i in A.items if i.status == status]
            if group:
                st.markdown(f"##### {name}")
            for i in group:
                times = f" ({len(i.ranges)} times)" if len(i.ranges) > 1 else ""
                note = f"{md(i.why)}  \n" if i.why else ""
                card("i", i.id, f":{colour}-badge[{CAT[i.cat]}]", i.label,
                     f"{note}From your request: “{md(i.quote)}”{times}")
        if A.missing:
            st.markdown("##### Missing")
        for m in A.missing:
            card("m", m.key, ":red-badge[Not mentioned]", m.label, md(m.why))

    # ---------------------------------------------------------- 3 brief + checklist
    st.subheader("3. Draft brief and checklist")
    st.info("Draft only. Built from your pasted request and the points you kept. "
            "Anything unsettled says To be confirmed. Click any text to edit.")
    brief_col, check_col = st.columns([3, 2], gap="large")
    with brief_col:
        st.text_area("Draft brief (editable)", key="brief_text", height=520)
    with check_col:
        st.markdown("**Deliverables checklist** (add or delete rows with the table controls)")
        edited = st.data_editor(
            pd.DataFrame(ss.check_auto, columns=CHECK_COLS), key=f"check_{ss.check_ver}",
            num_rows="dynamic", hide_index=True, width="stretch",
            column_config={
                "Done": st.column_config.CheckboxColumn("Done", default=False, width="small"),
                "Item": st.column_config.TextColumn("Item", required=True),
                "Status": st.column_config.SelectboxColumn("Status", options=["Confirmed", "To be confirmed"],
                                                           default="Confirmed"),
            })
        ss.check_current = [
            {"Done": bool(r.get("Done")), "Item": (r.get("Item") or "").strip(), "Status": r.get("Status") or "Confirmed"}
            for r in edited.to_dict("records") if (r.get("Item") or "").strip()]

    # ---------------------------------------------------------- 4 questions
    st.subheader("4. Questions for the client")
    st.caption("Most important first. Edit the wording, reorder, remove, or add your own.")
    if not ss.questions:
        st.info("No open questions. Check the Unclear items before starting work.")
    for n, q in enumerate(ss.questions):
        c_pri, c_text, c_up, c_down, c_del = st.columns([1.3, 8, 0.8, 0.8, 0.8], vertical_alignment="center")
        c_pri.markdown(PRIORITY_BADGE[q["priority"]])
        q["text"] = c_text.text_input(f"Question {n + 1}", q["text"], key=f"q_{q['id']}",
                                      label_visibility="collapsed", on_change=q_touch)
        c_up.button("↑", key=f"up_{q['id']}", on_click=q_move, args=(n, -1), disabled=n == 0, help="Move up")
        c_down.button("↓", key=f"down_{q['id']}", on_click=q_move, args=(n, 1),
                      disabled=n == len(ss.questions) - 1, help="Move down")
        c_del.button("✕", key=f"del_{q['id']}", on_click=q_delete, args=(n,), help="Remove")
    st.button("+ Add a question", on_click=q_add)

    # ---------------------------------------------------------- 5 copy
    st.subheader("5. Copy and send")
    st.caption("You copy your edited version. Use the copy icon at the top right of each box.")
    questions_text = "QUESTIONS FOR THE CLIENT\n" + (
        "\n".join(f"{n}. {q['text']}" for n, q in enumerate([q for q in ss.questions if q["text"].strip()], 1))
        or "No open questions.")
    check_text = "DELIVERABLES CHECKLIST\n" + "\n".join(
        f"[{'x' if r['Done'] else ' '}] {'To be confirmed: ' if r['Status'] != 'Confirmed' else ''}{r['Item']}"
        for r in ss.check_current)
    everything = "\n\n".join([ss.brief_text.strip(), check_text, questions_text])
    t_q, t_b, t_c, t_all = st.tabs(["Questions", "Brief", "Checklist", "Everything"])
    with t_q:
        st.code(questions_text, language=None, wrap_lines=True)
    with t_b:
        st.code(ss.brief_text, language=None, wrap_lines=True)
    with t_c:
        st.code(check_text, language=None, wrap_lines=True)
    with t_all:
        st.code(everything, language=None, wrap_lines=True)
        st.download_button("Download as a .txt file", data=everything, file_name="briefready-brief.txt")

# ------------------------------------------------------------------ footer
st.divider()
with st.expander("How it stays honest"):
    st.markdown(
        "**No quote, no Confirmed.** Every Confirmed or Unclear point must show a phrase found word for word "
        "in the request. A point with no matching phrase is dropped. Missing points have no quote, because the "
        "request says nothing about them.")
    st.caption("It does not prove the client meant what the words suggest, and it can only flag gaps its rules "
               "look for. You review and edit everything.")
with st.expander("For judges: failure demo and self-test"):
    st.toggle("Simulate an analysis failure (then press Review request)", key="sim_fail")
    if st.button("Run the self-test"):
        results = selftest.run()
        passed = sum(ok for _, ok, _ in results)
        (st.success if passed == len(results) else st.error)(f"{passed} of {len(results)} checks passed")
        st.dataframe(pd.DataFrame(results, columns=["Check", "Passed", "Detail"]), hide_index=True, width="stretch")
