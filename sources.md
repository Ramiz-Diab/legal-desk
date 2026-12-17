# Public sources

These sources are stored in a separate collection (`data/public`) and are never searched for a question about a case. They do not decide what a case contract says.

| Source | Publisher | Link | Accessed |
|:--|:--|:--|:--|
| חוק הודעה מוקדמת לפיטורים ולהתפטרות, התשס"א-2001 | הכנסת | [PDF](https://fs.knesset.gov.il/15/law/15_lsr_300368.pdf) | 17.12.2026 |
| יחסי עבודה - שאלות ותשובות | משרד העבודה | [gov.il](https://www.gov.il/he/pages/work-relations-faq) | 17.12.2026 |

## What was collected

**The law** (`data/public/notice-law.md`): sections 2(ג), 3(1), 3(2), 3(3), 5 and 7(א).

- This is the law as published in 2001 (ספר החוקים 1788, pages 378 to 380), not a consolidated current version. Check the current text before relying on it.
- The text layer of the PDF has scanning errors, so the excerpts were compared with the page images.

**The ministry page** (`data/public/labor-ministry-faq.md`): two short quotations, on annual leave during the notice period and on dismissal without notice after four years.

- The page shows an update date of 08.07.2019, and says that it gives general information, not legal advice.
- The [gov.il terms of use](https://www.gov.il/he/pages/gov_terms_of_use) allow reasonable quotation if the source is named and the text is not altered. Only short quotations are stored here, not a copy of the page.

## How to repeat the collection

1. Open the link and find the section, or the question on the ministry page.
2. Copy the text without changes into the matching file in `data/public`. Compare text from the law with the page image.
3. Put a marker line above it with the section, page and heading, like the existing ones.
4. Update the access date in the file and in this page.
5. Run `python -m legal_desk.ingest`.

## Test questions for these sources

| Question | Expected |
|:--|:--|
| כמה זמן הודעה מוקדמת לפיטורים מגיע לעובד במשכורת לאחר שנת עבודתו הראשונה? | חודש ימים, from section 3(3) of the law |
| האם תשלום חלף הודעה מוקדמת חייב במס הכנסה? | Not enough information was found, because the sources do not cover income tax |
