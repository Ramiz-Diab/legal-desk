const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const test = require("node:test");

const APP = fs.readFileSync(__dirname + "/../legal_desk/static/app.js", "utf8");

function element() {
  return {
    items: [], classList: { toggle() {} }, setAttribute() {},
    addEventListener(name, fn) { this[name] = fn; },
    replaceChildren(...items) { this.items = items; },
    append(...items) { this.items.push(...items); },
    focus(options) { this.preventScroll = options?.preventScroll; },
  };
}

// Runs the page script with a minimal page. Each request waits until the test answers it.
function page() {
  const nodes = {};
  const get = id => nodes[id] ??= element();
  const current = { scope: "case" };
  const replies = [];
  const context = {
    document: {
      getElementById: get, createElement: element,
      querySelector: () => ({ value: current.scope }), querySelectorAll: () => [],
    },
    scrollTo() {},
    fetch: (url, options) => url === "/api/cases" ? { json: () => [] }
      : new Promise(resolve => replies.push(() => resolve({ ok: true, json: () => ({ asked: JSON.parse(options.body) }) }))),
  };
  vm.runInNewContext(APP, context);
  context.turnNode = turn => ({ turn, querySelector: element });
  context.scrollToTurn = () => {};
  context.showSources = turn => { current.sources = turn; };
  get("case").value = "A-101";
  const thread = () => get("thread").items.map(node => node.turn.question);
  function send(question) {
    get("question").value = question;
    return get("form").submit({ preventDefault() {} });
  }
  async function ask(question) {
    const sent = send(question);
    replies.shift()();
    await sent;
  }
  return { get, current, replies, thread, send, ask };
}

test("questions stay together in one conversation, in order", async () => {
  const { get, current, thread, ask } = page();
  await ask("one");
  await ask("two");
  assert.deepEqual(thread(), ["one", "two"]);
  assert.equal(current.sources.question, "two");
  assert.equal(get("history").items.length, 1);
});

test("a new conversation starts empty, and the earlier one can be reopened and continued", async () => {
  const { get, thread, ask } = page();
  await ask("one");
  await ask("two");
  get("new").click();
  assert.deepEqual(thread(), []);
  await ask("three");
  assert.equal(get("history").items.length, 2);
  get("history").items[1].click();
  assert.deepEqual(thread(), ["one", "two"]);
  await ask("four");
  assert.deepEqual(thread(), ["one", "two", "four"]);
  assert.equal(get("history").items.length, 2);
});

test("changing the case closes the conversation and ignores a late reply", async () => {
  const { get, replies, thread, send, ask } = page();
  await ask("one");
  const pending = send("late");
  get("case").value = "B-202";
  get("case").change();
  replies.shift()();
  await pending;
  assert.deepEqual(thread(), []);
  assert.equal(get("history").items.length, 0);
  assert.equal(get("submit").disabled, false);
});

test("words typed while waiting are kept, and the answer stays under its own question", async () => {
  const { get, replies, thread, send } = page();
  const pending = send("first");
  get("question").value = "next";
  get("question").input();
  replies.shift()();
  await pending;
  assert.deepEqual(thread(), ["first"]);
  assert.equal(get("question").value, "next");
});

test("an example fills the box without moving the page", () => {
  const { get } = page();
  get("examples-case").items[0].items[0].click();
  assert.ok(get("question").value);
  assert.equal(get("question").preventScroll, true);
});
