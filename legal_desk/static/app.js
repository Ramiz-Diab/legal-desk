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

// A picture of the date the tool returned. The text beside it says the same, so it is hidden from screen readers.
function calendar(text) {
  const match = /^(\d{2})\.(\d{2})\.(\d{4})/.exec(text);
  if (!match) return null;
  const [, day, month, year] = match;
  const tile = element("div", "", "date-tile");
  tile.setAttribute("aria-hidden", "true");
  const name = new Intl.DateTimeFormat("he", { month: "long" }).format(new Date(year, month - 1, 1));
  tile.append(element("span", name), element("b", String(Number(day))));
  return tile;
}

function scope() {
  return document.querySelector("input[name=scope]:checked").value;
}

// A conversation is a list of turns: { question, result, node }. Each case and the public
// scope keep their own list, so a conversation never mixes two cases. Kept until the page is closed.
const conversations = new Map();
let conversation = [];

function contextKey() {
  return scope() === "case" ? $("case").value : "public";
}

function renderConversations() {
  const list = conversations.get(contextKey()) || [];
  $("recent").hidden = !list.length;
  $("history").replaceChildren(...list.map(turns => {
    const open = turns === conversation;
    const button = element("button", "", open ? "row active" : "row");
    button.append(element("span", turns[0].question));
    button.title = turns[0].question;
    button.setAttribute("aria-pressed", String(open));
    button.addEventListener("click", () => openConversation(turns));
    return button;
  }));
}

// Shows a conversation in place of the open one. An empty list starts a new one.
function openConversation(turns) {
  request += 1; // a reply that is still on its way belongs to the conversation being closed
  conversation = turns;
  $("submit").disabled = false;
  $("status").textContent = "";
  $("question").value = "";
  $("intro").hidden = turns.length > 0;
  $("samples").open = !turns.length;
  $("thread").replaceChildren(...turns.map(turn => turn.node));
  showSources(turns[turns.length - 1]);
  renderConversations();
  scrollTo(0, 0);
}

function refreshContext() {
  const inCase = scope() === "case";
  const id = $("case").value;
  $("case-list").hidden = !inCase;
  $("context").textContent = inCase ? id : "";
  $("source-title").textContent = inCase ? "מקורות בתיק" : "מקורות ציבוריים";
  $("question").placeholder = inCase ? "שאלו שאלה על תיק " + (id || "") : "שאלו על המידע הציבורי";
  $("welcome").textContent = inCase ? "מה תרצו לברר לפני הפגישה?" : "חיפוש במידע ציבורי";
  $("guidance").textContent = inCase
    ? "אפשר לשאול על ההסכם בתיק שנבחר ועל מועד הפגישה הבאה."
    : "החיפוש מוגבל למקורות הציבוריים שנאספו. הוא אינו כולל מסמכי תיקים.";
  $("folders").replaceChildren(...Array.from($("case").options || [], option => {
    const selected = option.value === id;
    const button = element("button", "", selected ? "row active" : "row");
    button.setAttribute("aria-pressed", String(selected));
    button.append("תיק " + option.value);
    button.addEventListener("click", () => {
      if ($("case").value === option.value) return;
      $("case").value = option.value;
      resetView();
    });
    return button;
  }));
  renderConversations();
}

function resetView() {
  openConversation([]);
  showScope();
  refreshContext();
}

function sourceLine(source, turn) {
  const line = element("div", "", "source");
  if (source.url) {
    const link = element("a", source.label);
    link.href = source.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    line.append(link);
  } else if (source.passage_id) {
    const button = element("button", source.label, "cite");
    button.addEventListener("click", () => {
      showSources(turn);
      const target = $("passage-" + source.passage_id);
      target.open = true;
      target.querySelector("summary").focus({ preventScroll: true });
      target.scrollIntoView({ block: "center" });
    });
    line.append(button);
  } else {
    line.textContent = source.label;
  }
  return line;
}

function partCard(part, turn) {
  const card = element("section", "", "part " + part.kind);
  if (part.kind === "meeting") {
    const tile = calendar(part.text);
    if (tile) card.append(tile);
    const info = element("div");
    info.append(element("b", TITLES.meeting), element("div", part.text, "time"));
    card.append(info);
  } else {
    // Only highlight a duration if the selected contract quote states it explicitly.
    const quote = part.quotes.length === 1 && part.quotes[0].text;
    const match = part.text === "לפי ההסכם התקף בתיק:" && part.kind === "contract" && part.status === "found" && quote
      && quote.match(/תקופת ההודעה המוקדמת (?:תהיה|היא) (\d+ ימים)\./);
    if (match) {
      const title = element("h2");
      title.append("תקופת ההודעה המוקדמת היא ", element("em", match[1]), ".");
      card.append(title);
    } else {
      // With a quote, the quote is the answer and this line only introduces it.
      card.append(element("h2", part.text, part.quotes.length ? "lead-in" : ""));
    }
    if (part.heading) card.append(element("p", part.heading, "heading"));
    for (const q of part.quotes) {
      if (!match || match[0] !== q.text) card.append(element("blockquote", q.text));
      card.append(sourceLine(q.source, turn));
    }
  }
  if (!part.quotes.length && part.source) card.append(sourceLine(part.source, turn));
  if (part.note) card.append(element("p", part.note, "note"));
  return card;
}

function passageItem(passage) {
  const item = element("li");
  const details = element("details", "", "passage");
  details.id = "passage-" + passage.id;
  details.open = passage.label === "in_force" || passage.label === "used";
  // The closed row keeps the case and the clause in view, so separation can be checked at a glance.
  const head = element("summary");
  const place = passage.case_id
    ? `תיק ${passage.case_id}, עמ׳ ${passage.page}, סעיף ${passage.clause}`
    : passage.section;
  head.append(
    element("span", LABELS[passage.label], `label ${passage.label}`),
    element("strong", passage.name),
    element("span", place, "place"),
    element("span", passage.sent_to_answer ? "הועבר לשלב התשובה" : "לא הועבר לשלב התשובה", "sent"),
  );
  const duration = passage.case_id && passage.text.match(/תקופת ההודעה המוקדמת (?:תהיה|היא) (\d+ ימים)\./);
  if (duration && passage.label !== "in_force") {
    head.querySelector("strong").after(element("span", duration[1], "duration"));
  }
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
  const body = element("div", "", "passage-body");
  if (passage.heading) body.append(element("p", passage.heading, "heading"));
  const metadata = element("details", "", "meta");
  metadata.append(element("summary", "פרטי המקור"), facts);
  body.append(element("blockquote", passage.text), element("p", passage.reason, "reason"), metadata);
  details.append(head, body);
  item.append(details);
  return item;
}

function turnNode(turn) {
  const { question, result } = turn;
  const node = element("li", "", "turn");
  const title = element("p", result.scope === "case" ? `תשובה בתיק ${result.case_id}` : "תשובה ממידע ציבורי", "turn-title");
  title.tabIndex = -1;
  const method = element("details", "", "method");
  method.append(element("summary", "איך נבנתה התשובה?"), element("p", MODES[result.mode]));
  const passages = element("button", `הקטעים שנשלפו (${result.retrieved.length})`, "passages");
  passages.hidden = !result.retrieved.length;
  passages.addEventListener("click", () => {
    showSources(turn);
    $("sources").scrollIntoView({ block: "start" });
  });
  node.append(
    element("p", question, "asked"), title,
    ...result.notices.map((text) => element("p", text, "notice")),
    ...result.parts.map((part) => partCard(part, turn)),
    passages, method,
  );
  return node;
}

// The panel shows the passages of one answer at a time, and names the question they belong to.
function showSources(turn) {
  $("source-question").textContent = turn ? turn.question : "";
  if (!turn) {
    $("retrieved-summary").textContent = "לאחר שליחת השאלה יוצגו כאן הקטעים שנשלפו והמקורות לתשובה.";
    $("retrieved").replaceChildren();
    return;
  }
  const { result } = turn;
  const count = result.retrieved.length;
  const where = result.scope === "case" ? `בתיק ${result.case_id}` : "במקורות הציבוריים";
  $("retrieved-summary").textContent = count
    ? `החיפוש נעשה רק ${where}. קטעים שנשלפו: ${count}. הועברו לשלב התשובה: ${result.sent_to_answer.length}.`
    : "לא נשלפו קטעים.";
  $("retrieved").replaceChildren(...[...result.retrieved]
    .sort((a, b) => Number(b.sent_to_answer) - Number(a.sent_to_answer)).map(passageItem));
}

// Brings a question to the top, but never past the end of the conversation: on a narrow
// screen the passages come after it, and scrolling into them would move the question box.
function scrollToTurn(node) {
  const start = node.getBoundingClientRect().top - 104;
  const end = $("main").getBoundingClientRect().bottom - innerHeight;
  scrollBy(0, Math.min(start, end));
}

// Adds an answer under its own question, at the end of the open conversation.
function addTurn(question, result) {
  const turn = { question, result };
  turn.node = turnNode(turn);
  if (!conversation.length) {
    const key = contextKey();
    conversations.set(key, [conversation, ...(conversations.get(key) || [])].slice(0, 8));
  }
  conversation.push(turn);
  $("intro").hidden = true;
  $("samples").open = false;
  $("thread").append(turn.node);
  showSources(turn);
  renderConversations();
  const title = turn.node.querySelector(".turn-title");
  title.focus({ preventScroll: true });
  scrollToTurn(turn.node);
}

function fillExamples(name) {
  $(`examples-${name}`).replaceChildren(
    ...EXAMPLES[name].map((text) => {
      const button = element("button", text, "example");
      button.type = "button";
      button.addEventListener("click", () => {
        $("question").value = text;
        $("status").textContent = "";
        $("samples").open = false;
        $("question").focus({ preventScroll: true });
      });
      const item = element("li");
      item.append(button);
      return item;
    }),
  );
}

// Both versions keep their place in the layout, so switching moves nothing.
function showScope() {
  const inCase = scope() === "case";
  for (const [id, shown] of [
    ["case-row", inCase],
    ["public-row", !inCase],
    ["examples-case", inCase],
    ["examples-public", !inCase],
  ]) {
    $(id).classList.toggle("off", !shown);
  }
}

async function ask(event) {
  event.preventDefault();
  if ($("submit").disabled) return;
  const typed = $("question").value;
  const question = typed?.trim();
  if (!question) {
    $("status").textContent = "יש להזין שאלה.";
    return;
  }
  if (scope() === "case" && $("case").value === "") {
    $("status").textContent = "לא ניתן לטעון תיקים. רעננו את הדף.";
    return;
  }
  const current = ++request;
  $("submit").disabled = true;
  $("status").textContent = "מחפש במקורות…";
  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scope: scope(), case_id: $("case").value, question }),
    });
    if (!response.ok) throw new Error(response.status);
    const result = await response.json();
    if (current !== request) return;
    // Words typed while waiting are the next question, so they stay in the box.
    if ($("question").value === typed) $("question").value = "";
    $("status").textContent = "";
    addTurn(question, result);
  } catch {
    if (current === request) $("status").textContent = "לא ניתן היה לקבל תשובה. יש לוודא שהשרת פועל ולנסות שוב.";
  } finally {
    if (current === request) $("submit").disabled = false;
  }
}

async function start() {
  for (const input of document.querySelectorAll("input[name=scope]")) {
    input.addEventListener("change", () => {
      resetView();
    });
  }
  $("case").addEventListener("change", resetView);
  $("question").addEventListener("input", () => { if (!$("submit").disabled) $("status").textContent = ""; });
  $("form").addEventListener("submit", ask);
  fillExamples("case");
  fillExamples("public");
  $("new").addEventListener("click", () => {
    resetView();
    $("question").focus();
  });
  $("question").addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      $("form").requestSubmit();
    }
  });
  if (typeof matchMedia !== "undefined") $("recent").open = !matchMedia("(max-width: 800px)").matches;
  resetView();
  try {
    const cases = await (await fetch("/api/cases")).json();
    if (!cases.length) throw new Error("No cases");
    $("case").replaceChildren(...cases.map((id) => new Option(id, id)));
    refreshContext();
  } catch {
    $("status").textContent = "לא ניתן היה לטעון את רשימת התיקים. יש לוודא שהשרת פועל.";
  }
}

start();
