# Legal Desk

An assistant for a lawyer who is about to meet a client. Ask a question in Hebrew about a case, and it answers what the agreement in force says and when the next meeting is. Every part of the answer shows its source, or says that none was found.

Final project in AI-Assisted Software Development, Kinneret Academic College. All case data is fictional, and nothing here is legal advice.

## Install and run

You need Python 3.11 or later. It was tested with Python 3.14 on Windows 11.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m legal_desk.ingest
.venv\Scripts\python -m legal_desk
```

**macOS or Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m legal_desk.ingest
.venv/bin/python -m legal_desk
```

Then open <http://127.0.0.1:8000>. Press Ctrl+C in the terminal to stop.

No API key is needed. The `ingest` step builds the search index, and has to be repeated only when a document changes.

## Run the tests

```powershell
.venv\Scripts\python -m pytest
```

The page has a small test of its own, which needs Node.js: `node tests/page.test.js`.

The seven acceptance tests are in `tests/test_acceptance.py`. Their results are in [test-results.md](test-results.md).

## Try it

1. In case `A-101`, choose the first example question. The answer is 45 days, from the signed addendum, with the next meeting. Open the passages below it to see why the 30-day contract clause and the 60-day draft do not apply.
2. Open `data/meetings.json`, change the meeting to `14.05.2030` and `11:30`, save, and ask again. The new time appears without a restart and without rebuilding the index.
3. Still in `A-101`, choose the question that mentions the 90 days of `B-202`. Every retrieved passage belongs to `A-101`.
4. Switch to `B-202` and ask the first question. The answer is 90 days, and no meeting is scheduled.
5. Switch to `מידע ציבורי` for questions about the collected public sources.

## How it works

| Part | Where | What it does |
|:--|:--|:--|
| Knowledge base | `data/cases`, `data/public`, `legal_desk/ingest.py` | Splits documents into clauses with their metadata, in two separate collections |
| Search | `legal_desk/retrieval.py`, `legal_desk/hebrew.py` | Keeps only the selected case, then ranks its clauses and checks that they cover the question |
| Versions | `legal_desk/versions.py` | Decides which clause is in force, by signature and by what the clause says, never by date |
| Meetings | `legal_desk/meeting_server.py`, `legal_desk/meeting_client.py` | An MCP server with one read-only tool, `get_next_meeting(case_id)`, called for every meeting question |
| Answer | `legal_desk/answer.py`, `legal_desk/app.py` | Joins the parts and their sources |
| Page | `legal_desk/static` | Shows the answer and every retrieved passage |

The requirements are in [spec.md](spec.md), the design is in [plan.md](plan.md), the look of the page follows [DESIGN.md](DESIGN.md), and the public sources are in [sources.md](sources.md).

## Optional: wording by Claude

By default, answers quote the source directly. With an Anthropic API key, Claude words the document answers instead. This sends the question and the selected passages to Anthropic, and is billed to your account.

```powershell
$env:ANTHROPIC_API_KEY = "your key"
.venv\Scripts\python -m legal_desk
```

The code still chooses the passages and the clause in force. The quote and the numbers in Claude's sentence are checked against the passage, and if a check fails the direct quote is shown. The model is `claude-opus-5-5`; set `LEGAL_DESK_MODEL` to use another one.

This mode was tested only with simulated replies, not with a real key.

## Limits

- The search matches words, not meaning. A question worded very differently from the documents may get "no source found".
- When several clauses cover a question, the answer quotes the best match. The others are shown in the passage list.
- The law is the version passed in 2001, not a consolidated current version.
