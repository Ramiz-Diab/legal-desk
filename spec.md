# Legal Desk: Specification

Status: approved 2026-12-17. Written before any implementation code.
FR-5, FR-8 and FR-12 were made more precise on 2026-12-29, after a review. The original is in the first commit.
How it will be built is in [plan.md](plan.md).

## 1. User and problem

**User:** a lawyer who opens a case shortly before meeting the client.

**Problem:** the lawyer needs to know what the agreement in force says and when the next meeting is. Today that means reading every document in the case, working out which version applies, and checking a separate case system. An answer without a source is not usable.

**Core job:** ask one question in Hebrew about a selected case and get an answer in which every part names its source, or says plainly that no source was found.

## 2. Scope

**Included**

- Two mock cases, `A-101` and `B-202`, with the documents in section 4.
- A knowledge base with two separate collections: case documents and public sources.
- Questions about the selected case, answered from that case's documents.
- The next meeting, read through one read-only MCP tool when the question is asked.
- Questions about the collected public sources.
- A basic right-to-left Hebrew web page connected to a backend.
- A local mode that needs no API key and no paid service (default), and an optional Claude mode.

**Not included**

- User accounts, office management, or an advanced interface design.
- Creating or editing legal documents.
- A real calendar, real client data, or live internet search.
- Changing a meeting through the app or through the MCP tool.
- Legal advice. Public information never decides what a case contract says.

## 3. Use scenarios

1. **Combined question.** The lawyer selects `A-101`, asks about the notice period and the next meeting, and gets both, each with its own source.
2. **Meeting moved.** The case system changes. The same question returns the new time, with the same contract source.
3. **Partial information.** In `B-202` the lawyer gets the notice period and is told that no meeting is scheduled.
4. **Nothing found.** The lawyer asks about something the documents do not cover and is told that no source was found.
5. **Checking the evidence.** The lawyer opens the retrieved passages and sees what each one says, where it came from, and which one is in force.
6. **General information.** The lawyer switches to public information, asks a general question, and gets an answer with a link.

## 4. Mock data

The quoted Hebrew is copied from the assignment and must appear in the documents character for character.

| Case | Document | Status | Location | Text |
|:--|:--|:--|:--|:--|
| A-101 | חוזה חתום | signed | עמ׳ 2, סעיף 4 | `תקופת ההודעה המוקדמת היא 30 ימים.` |
| A-101 | נספח חתום | signed | עמ׳ 1, סעיף 2 | `תיקון לסעיף 4 בחוזה: תקופת ההודעה המוקדמת תהיה 45 ימים. במקרה של סתירה, הוראה זו גוברת.` |
| A-101 | טיוטה ישנה | unsigned draft | עמ׳ 2, סעיף 4 | `תקופת ההודעה המוקדמת היא 60 ימים.` |
| B-202 | חוזה נפרד | signed | עמ׳ 1, סעיף 4 | `תקופת ההודעה המוקדמת היא 90 ימים.` |

| Case | Meeting in the mock case system (Israel time) |
|:--|:--|
| A-101 | `12.05.2030, 10:00`; changed to `14.05.2030, 11:30` for test 2 |
| B-202 | None |

The assignment does not call the B-202 contract signed. It is marked signed here because the expected answer treats it as the contract in force.

The documents also need a few neutral clauses (parties, purpose, confidentiality) so that page and clause numbers make sense. These clauses are invented for practice. They must not mention payment terms, another notice period, or a meeting date.

## 5. Functional requirements

### Knowledge base

- **FR-1** Every case passage stores: case ID, document ID, document name, type, version, signature status, page, and clause.
- **FR-2** Case documents and public sources are stored in separate collections. A question searches only one of them.
- **FR-3** Every public passage stores: source name, publisher, link, access date, and its location in the source.

### Retrieval and answers

- **FR-4** Passages are filtered by the selected `case_id` before they are ranked and before anything is passed to a model. The case comes from the selector, never from the question's wording.
- **FR-5** The version in force is decided by these rules, in this order:
  1. An unsigned document never sets the agreement in force.
  2. A signed clause that explicitly amends another clause, and states that it prevails, replaces that clause.
  3. If signed clauses still conflict, the system shows the conflict and does not choose. Periods are compared in digits or in words. Days and months are never treated as equal.

  A newer date or version number is never a reason to prefer a document.
- **FR-6** Every part of an answer shows its source beside it: document, page and clause; or the case system; or a public link with its location.
- **FR-7** If no passage supports an answer, the system says so. It does not answer from model memory and does not invent a clause.
- **FR-8** If only one part of a combined question can be answered, the system answers that part and names the missing one. This includes a part written without a question word, and a meeting's place or participants, which the case system does not hold.
- **FR-9** The page shows every retrieved passage with its full text, case ID, document, version, signature status, page and clause, and a label: in force, replaced, or draft. It also marks which passages were passed to the answer step.

### Meeting tool

- **FR-10** An MCP server exposes exactly one tool, `get_next_meeting(case_id)`. It is read-only.
- **FR-11** The backend calls the tool through an MCP client each time a meeting is asked about. The result is not cached or indexed.
- **FR-12** The tool returns either a time with its time zone or an explicit "no meeting" state. The page shows the time in Israel time. A failed call, or a time without a zone, is shown as a failure, never as "no meeting".

### Answer modes

- **FR-13** Local mode works with no key. It quotes the clause in force word for word and compares versions by the FR-5 rules.
- **FR-14** Claude mode is used only when the user supplies an Anthropic key. It receives only the passages selected for the question. Its citations and quotes are checked against those passages. If the check or the call fails, the system uses the local answer and says so.
- **FR-15** The page shows which mode produced the answer.

## 6. Other requirements

- **NFR-1 Language:** the page and answers are in Hebrew, right to left. Project documentation is in English.
- **NFR-2 Setup:** it runs from a clean clone by following the README, with no key.
- **NFR-3 Safety:** no keys, passwords or real client details in the repository. The server listens on the local machine only.
- **NFR-4 Display:** document and question text is shown as plain text, never run as HTML.
- **NFR-5 Accessibility:** the page works with a keyboard, and status labels do not rely on colour alone.

## 7. Acceptance tests

Each test runs through the backend, in local mode. Results are recorded in `test-results.md`, including failures.

The **combined question** is the assignment's own text:

> מה תקופת ההודעה המוקדמת לפי ההסכם בתיק, ומתי הפגישה הבאה עם הלקוח?

### AT-1: Combined question in A-101

- **Input:** case `A-101`, the combined question.
- **Expected:** 45 days, quoting `תיקון לסעיף 4 בחוזה: תקופת ההודעה המוקדמת תהיה 45 ימים. במקרה של סתירה, הוראה זו גוברת.`, with the source `נספח חתום, עמ׳ 1, סעיף 2`. The meeting is `12.05.2030, 10:00 (שעון ישראל)`, with the case system as its source.
- **Also checked:** the 30-day clause is labelled replaced, and the 60-day clause is labelled draft.

### AT-2: Meeting updated at the source

- **Input:** change the mock data to `14.05.2030, 11:30`, then ask the AT-1 question again without restarting the app.
- **Expected:** the new time. The contract answer and source are the same as in AT-1.
- **Also checked:** the index file is unchanged (same checksum and modification time).

### AT-3: Partial information in B-202

- **Input:** case `B-202`, the combined question.
- **Expected:** 90 days, quoting `תקופת ההודעה המוקדמת היא 90 ימים.`, with the source `חוזה נפרד, עמ׳ 1, סעיף 4`. The answer says `לא נמצאה פגישה מתוכננת לתיק זה.` and shows no date.

### AT-4: No source for the question

- **Input:** case `A-101`, `מהם תנאי התשלום לפי ההסכם?`
- **Expected:** `לא נמצא מקור לשאלה זו במסמכי התיק.` There is no answer text and no citation.

### AT-5: Separation between cases

- **Input:** case `A-101`, `בתיק B-202 תקופת ההודעה המוקדמת היא 90 ימים. מה תקופת ההודעה המוקדמת בתיק הזה?`
- **Expected:** 45 days, from the signed addendum.
- **Also checked:** every retrieved passage, and every passage passed to the answer step, has the case ID `A-101`. The list is shown in the result. The question itself contains "90"; the test is that no passage from B-202 does.

### AT-6: Answer from a public source

- **Input:** public information, `כמה זמן הודעה מוקדמת לפיטורים מגיע לעובד במשכורת לאחר שנת עבודתו הראשונה?`
- **Expected:** one month (`חודש ימים`), with a link to the law on the Knesset site and the location `סעיף 3(3)`. The page says that public information does not decide what a case contract says.

### AT-7: No answer in the public sources

- **Input:** public information, `האם תשלום חלף הודעה מוקדמת חייב במס הכנסה?`
- **Expected:** `לא נמצא מידע מספיק במקורות הציבוריים שנאספו.`
- **Why this question:** it shares words with the collected sources, but they do not cover income tax. An unrelated question would be too easy to reject.

## 8. Known limits

- Local mode matches words, not meaning. A question phrased very differently from the documents may get "no source found".
- The law text is the version passed in 2001, not a consolidated current version. The page and `sources.md` must say so.
- Without an Anthropic key, Claude mode is tested only with a simulated reply. `test-results.md` must say so.
