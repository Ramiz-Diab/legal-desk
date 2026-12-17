"use strict";

const COMBINED = "מה תקופת ההודעה המוקדמת לפי ההסכם בתיק, ומתי הפגישה הבאה עם הלקוח?";
const EXAMPLES = {
  case: [
    COMBINED,
    "מהם תנאי התשלום לפי ההסכם?",
    "בתיק B-202 תקופת ההודעה המוקדמת היא 90 ימים. מה תקופת ההודעה המוקדמת בתיק הזה?",
  ],
  public: [
    "כמה זמן הודעה מוקדמת לפיטורים מגיע לעובד במשכורת לאחר שנת עבודתו הראשונה?",
    "האם מעסיק רשאי להוציא עובד לחופשה שנתית בתקופת ההודעה המוקדמת?",
    "האם תשלום חלף הודעה מוקדמת חייב במס הכנסה?",
  ],
};
const TITLES = { contract: "מסמכי התיק", meeting: "הפגישה הבאה", public: "מידע ציבורי" };
const LABELS = {
  in_force: "בתוקף",
  replaced: "הוחלף",
  draft: "טיוטה לא חתומה",
  conflict: "סתירה",
  related: "סעיף נוסף",
  used: "שימש לתשובה",
  not_used: "לא שימש לתשובה",
};
const MODES = {
  local: "התשובה נבנתה במצב מקומי, בציטוט ישיר מהמקור.",
  claude: "התשובה נוסחה על ידי Claude, והציטוטים נבדקו מול הקטעים.",
};

const $ = (id) => document.getElementById(id);
let request = 0;

// All text goes through textContent, so documents and questions are never run as HTML.
function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function scope() {
  return document.querySelector("input[name=scope]:checked").value;
}

function sourceLine(source) {
  const line = element("p", "מקור: ", "source");
  if (source.url) {
    const link = element("a", source.label);
    link.href = source.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    line.append(link);
  } else {
    line.append(source.label);
  }
  return line;
}

function partCard(part) {
  const card = element("article", "", `card ${part.status}`);
  card.append(element("h3", TITLES[part.kind]), element("p", part.text, "answer"));
  if (part.heading) card.append(element("p", part.heading, "heading"));
  for (const quote of part.quotes) {
    card.append(element("blockquote", quote.text), sourceLine(quote.source));
  }
  if (!part.quotes.length && part.source) card.append(sourceLine(part.source));
  if (part.note) card.append(element("p", part.note, "note"));
  return card;
}

function passageItem(passage) {
  const item = element("li", "", "passage");
  const head = element("div", "", "passage-head");
  head.append(element("span", LABELS[passage.label], `label ${passage.label}`));
  head.append(element("strong", passage.name));
  const facts = element("dl");
  const rows = passage.case_id
    ? [
        ["תיק", passage.case_id],
        ["עמוד", passage.page],
        ["סעיף", passage.clause],
        ["גרסה", passage.version],
        ["חתימה", passage.signature === "signed" ? "חתום" : "לא חתום"],
      ]
    : [["מפרסם", passage.publisher], ["מיקום", passage.section], ["תאריך גישה", passage.accessed]];
  rows.push(["הועבר לשלב התשובה", passage.sent_to_answer ? "כן" : "לא"]);
  for (const [name, value] of rows) {
    const row = element("div");
    const detail = element("dd");
    const isolated = element("bdi", String(value));
    detail.append(isolated);
    row.append(element("dt", name), detail);
    facts.append(row);
  }
  item.append(head);
  if (passage.heading) item.append(element("p", passage.heading, "heading"));
  item.append(element("blockquote", passage.text), element("p", passage.reason, "reason"), facts);
  return item;
}

function show(result) {
  const inCase = result.scope === "case";
  $("result-title").textContent = inCase ? `תשובה בתיק ${result.case_id}` : "תשובה ממידע ציבורי";
  $("notices").replaceChildren(...result.notices.map((text) => element("p", text, "notice")));
  $("parts").replaceChildren(...result.parts.map(partCard));
  $("mode").textContent = MODES[result.mode];
  const count = result.retrieved.length;
  $("retrieved-summary").textContent = !count
    ? "לא נשלפו קטעים."
    : inCase
      ? `החיפוש נעשה רק בתיק ${result.case_id}. קטעים שנשלפו: ${count}. הועברו לשלב התשובה: ${result.sent_to_answer.length}.`
      : `החיפוש נעשה רק במקורות הציבוריים. קטעים שנשלפו: ${count}. הועברו לשלב התשובה: ${result.sent_to_answer.length}.`;
  $("retrieved").replaceChildren(...result.retrieved.map(passageItem));
  $("result").hidden = false;
  $("result-title").focus({ preventScroll: true });
  $("result-title").scrollIntoView({ block: "start" });
}

// An answer must never stay on screen under another case.
function clearResult() {
  request += 1;
  $("result").hidden = true;
  $("status").textContent = "";
  $("submit").disabled = false;
}

function showExamples() {
  $("examples").replaceChildren(
    ...EXAMPLES[scope()].map((text) => {
      const button = element("button", text, "example");
      button.type = "button";
      button.addEventListener("click", () => {
        $("question").value = text;
        $("question").focus();
      });
      const item = element("li");
      item.append(button);
      return item;
    }),
  );
}

async function ask(event) {
  event.preventDefault();
  clearResult();
  const current = request;
  $("submit").disabled = true;
  $("status").textContent = "מחפש במקורות…";
  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scope: scope(), case_id: $("case").value, question: $("question").value }),
    });
    if (!response.ok) throw new Error(response.status);
    const result = await response.json();
    if (current !== request) return;
    $("status").textContent = "";
    show(result);
  } catch {
    if (current === request) $("status").textContent = "לא ניתן היה לקבל תשובה. יש לוודא שהשרת פועל ולנסות שוב.";
  } finally {
    if (current === request) $("submit").disabled = false;
  }
}

async function start() {
  for (const input of document.querySelectorAll("input[name=scope]")) {
    input.addEventListener("change", () => {
      $("case-row").hidden = scope() !== "case";
      clearResult();
      showExamples();
    });
  }
  $("case").addEventListener("change", clearResult);
  $("form").addEventListener("submit", ask);
  showExamples();
  try {
    const cases = await (await fetch("/api/cases")).json();
    $("case").replaceChildren(...cases.map((id) => new Option(id, id)));
  } catch {
    $("status").textContent = "לא ניתן היה לטעון את רשימת התיקים. יש לוודא שהשרת פועל.";
  }
}

start();
