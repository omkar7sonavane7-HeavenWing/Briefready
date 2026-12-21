# BriefReady

**Team NexorOS · KK Wagh College of Engineering**

Paste a client's project request. BriefReady shows what the request **confirms**, what is **unclear**, and what is **missing**, quotes the client's own words, and gives you an editable brief, a deliverables checklist and ranked questions to send back.

> Like a waiter repeating your order back before the kitchen starts cooking.

**Live demo:** _add your Streamlit link here_
**Language:** Python only. Every file in this repo is Python, plus config and docs.

## What works (Round 2 build)

| Step | What happens |
|---|---|
| Paste | One request, up to 5000 characters. Three sample buttons. Empty input is caught. |
| Review | Original wording beside Confirmed / Unclear / Missing. Confirmed and Unclear points show their exact quote and are highlighted in the original. |
| Human check | A Keep switch on every point. The brief, checklist and questions update. |
| Brief | Editable draft brief with the original request quoted. Unsettled fields say **To be confirmed**. |
| Checklist | Editable table: tick, rename, add and delete rows. |
| Questions | Ranked High / Medium / Low. Edit, reorder, remove, add. |
| Copy | A copy button on every box, plus a .txt download. |
| Failure | If analysis fails the app says so, keeps your text, and shows **no** partial brief. |

No accounts, no saved history, no integrations, no sign-off, no payment.

## How the analysis works (`engine.py`)

Rules written in Python (`re` patterns and word lists). **No AI model and no network calls.**

- **Stated details:** "build / make / create ...", "needs / must / should include ...", dates ("by Friday", "by 15 March", "in 2 weeks"), budgets, and responsibilities ("I will send the logo").
- **Vague words:** a word list (modern, simple, quickly, ASAP, clean ...), each with a reason.
- **Missing decisions:** four standard checks: deadline, scope size, definition of done, who provides the content.
- **Quote check:** every Confirmed or Unclear point must have a phrase found word for word in the request. Otherwise it is dropped and never shown as Confirmed.

## Files

```
app.py            the screens and editing (Streamlit)
engine.py         the rules, no screen code
selftest.py       22 reliability checks
requirements.txt  streamlit
.streamlit/config.toml   colours and fonts
```

## Architecture and main decisions

1. **Rules, not AI.** Same input always gives the same result, it is explainable, and the text never leaves the app session.
2. **Engine separate from screens.** `engine.py` knows nothing about Streamlit, so it is tested on its own.
3. **Streamlit.** Lets a team of beginners build the whole product in Python. Streamlit makes the web page itself.
4. **Native widgets only.** No custom CSS or hand-written HTML, which keeps the app fast and simple.
5. **Human in control.** Keep/Remove, editable brief, To be confirmed instead of guesses.

## Tools, libraries and AI disclosure

- Python 3, **Streamlit** (interface), **pandas** (the checklist table, installed with Streamlit).
- GitHub (code), Streamlit Community Cloud (hosting), Google Drive (shared documents).
- No external APIs, AI models or datasets in the product.
- **AI assistance:** Claude (Anthropic) was used to help write the code and planning documents. The team reviewed and tested the result and is responsible for it.

## Testing

- Run `python selftest.py`, or press **Run the self-test** under "For judges" in the app. 22 checks cover empty and awkward input (HTML tags, emoji, Hindi text, 5000 characters), quotes matching word for word, dates, budgets, content-provider and scope detection, and question ranking.
- Under "For judges", **Simulate an analysis failure** shows the failure state.
- Add your own screenshots and phone tests here.

## Known limits

- It cannot prove the client meant what the words suggest.
- It only flags gaps its rules look for, and can miss unusual wording.
- English wording only.

## Planned for Round 3 (the three improvements)

1. **Stronger quote check:** also verify matches ignoring extra spaces and case, reject overlapping duplicates, and show a verified count.
2. **Better coverage:** more vague words and phrases ("as soon as possible", "make it pop"), more ways to state responsibilities and constraints, tuned on our own sample requests.
3. **Phone and keyboard polish:** screen-reader testing, tap-target and contrast audit.

## Team

| Member | Branch | Role |
|---|---|---|
| Pranay Mahadik | Mechanical | AI and Guardrail Logic Lead |
| Aditya Shinde | Mechanical | Frontend and Programming |
| Lucky Toshniwal | Robotics | Interactive Features Developer |
| Ayush Thakare | A.I.D.S | Research |
| Omkar Sonawane | A.I.D.S | Testing, Quality and Analysis Module |
| Sanchit Sapkal | A.I.D.S | Documentation and Pitch |

**Each member's contribution:** _write what each person actually did, using your commit history._

## Run locally

```
pip install -r requirements.txt
streamlit run app.py
```
