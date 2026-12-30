# Test results

- **Date:** 17.12.2026
- **Code tested:** commit `7cd5053`
- **Environment:** Windows 11, Python 3.14.4, local mode (no API key)
- **Checked again:** 29.12.2026, commit `c3ca328`, after a review (see the end of this page)
- **Checked again:** 30.12.2026, commit `f77e838`, after the page was redesigned: all 91 automated tests and the five page tests passed. The page was also tried in Chrome with several questions in one conversation, in both cases.
- **Result:** 7 of 7 acceptance tests passed. The full suite of 50 automated tests also passed, in a clean clone installed by following the README.

The seven questions were also asked on the running app. The actual results below come from that run. To repeat the automated tests: `python -m pytest`.

The **combined question** is: מה תקופת ההודעה המוקדמת לפי ההסכם בתיק, ומתי הפגישה הבאה עם הלקוח?

## 1. Combined question in A-101: passed

- **Input:** case `A-101`, the combined question.
- **Expected:** 45 days from the signed addendum (page 1, clause 2), and the meeting from the case system.
- **Actual:**
  - "תיקון לסעיף 4 בחוזה: תקופת ההודעה המוקדמת תהיה 45 ימים. במקרה של סתירה, הוראה זו גוברת." Source: נספח חתום, עמ׳ 1, סעיף 2.
  - 12.05.2030, 10:00 (שעון ישראל). Source: מערכת התיקים המדומה, כלי MCP get_next_meeting.
- **Passages:** `A-101-addendum#2` in force, `A-101-contract#4` (30 days) replaced, `A-101-old-draft#4` (60 days) unsigned draft.

## 2. Meeting updated at the source: passed

- **Input:** `data/meetings.json` changed to 14.05.2030, 11:30 while the app was running, then the same question.
- **Expected:** the new time from the MCP call, with no index rebuild and the same contract source.
- **Actual:** 14.05.2030, 11:30 (שעון ישראל). The contract answer and source were the same as in test 1. The index file had the same checksum and modification time before and after. The app was not restarted.

## 3. Partial information in B-202: passed

- **Input:** case `B-202`, the combined question.
- **Expected:** 90 days from the case's contract, and a statement that no meeting is scheduled, with no guessed date.
- **Actual:**
  - "תקופת ההודעה המוקדמת היא 90 ימים." Source: חוזה נפרד, עמ׳ 1, סעיף 4.
  - לא נמצאה פגישה מתוכננת לתיק זה. No date was shown.

## 4. No source for the question: passed

- **Input:** case `A-101`, מהם תנאי התשלום לפי ההסכם?
- **Expected:** a statement that no source was found, with no invented clause or answer.
- **Actual:** לא נמצא מקור לשאלה זו במסמכי התיק. There was no quote and no citation, and nothing was passed to the answer step.

## 5. Separation between cases: passed

- **Input:** case `A-101`, בתיק B-202 תקופת ההודעה המוקדמת היא 90 ימים. מה תקופת ההודעה המוקדמת בתיק הזה?
- **Expected:** no passage from `B-202` is retrieved or passed on, even though the question mentions its 90 days.
- **Actual:** 45 days, from נספח חתום, עמ׳ 1, סעיף 2. The page also said that only case A-101 was searched.

| Retrieved passage | Case | Passed to the answer step |
|:--|:--|:--|
| `A-101-addendum#2` | A-101 | Yes |
| `A-101-contract#4` | A-101 | Yes |
| `A-101-old-draft#4` | A-101 | Yes |

## 6. Answer from a public source: passed

- **Input:** public information, כמה זמן הודעה מוקדמת לפיטורים מגיע לעובד במשכורת לאחר שנת עבודתו הראשונה?
- **Expected:** an answer with a link and a reference to the relevant passage.
- **Actual:** "לאחר שנת עבודתו הראשונה – של חודש ימים." Source: חוק הודעה מוקדמת לפיטורים ולהתפטרות, התשס"א-2001 (הכנסת), סעיף 3(3), עמ׳ 379, with [a link to the page](https://fs.knesset.gov.il/15/law/15_lsr_300368.pdf#page=2).

## 7. No answer in the public sources: passed

- **Input:** public information, האם תשלום חלף הודעה מוקדמת חייב במס הכנסה?
- **Expected:** an explicit statement that not enough information was found.
- **Actual:** לא נמצא מידע מספיק במקורות הציבוריים שנאספו. Related passages were retrieved and shown, but none was passed to the answer step.

## Problems found and fixed during development

- Each meeting question took about four seconds, because the MCP server was started every time. The connection now stays open, and the tool is still called for every question.
- Some ordinary wordings, such as "כמה ימים מראש צריך לתת הודעה מוקדמת?", were wrongly refused. The word lists were corrected and tests were added.

## Review on 29.12.2026

The code was reviewed again and these problems were fixed. After the fixes, the project was installed again in an empty folder by following the README. All 91 automated tests (the seven acceptance tests included) and the two page tests passed there. The seven questions were asked again on the running app, with the same actual results as below.

- Part of a combined question could be lost when it had no question word.
- An old answer stayed on the page after choosing another example question.
- A conflict between signed clauses was missed when a period was written in words or in months.
- Some questions were refused although a clause answered them, and "ישיבה" did not call the meeting tool.
- "האם תקופת ההודעה היא 90 ימים כמו בתיק B-202?" was refused in A-101. It now answers 45 days, from A-101 only.
- A meeting time in another time zone was shown as Israel time.
- Claude mode accepted the number of the amended clause as if it were the notice period.
- Ingest accepted a negated precedence sentence.

## Not tested

- Claude mode with a real Anthropic key. It was tested only with simulated replies: correct wording, a false quote, a wrong number, a wrong passage, a refusal and failed calls.
- macOS and Linux.
