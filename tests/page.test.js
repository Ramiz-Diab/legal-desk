const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const test = require("node:test");

function element() {
  return {
    style: {}, offsetTop: 100, classList: { toggle() {} },
    addEventListener(name, fn) { this[name] = fn; },
    replaceChildren(...items) { this.items = items; },
    append(child) { this.child = child; },
    focus(options) { this.preventScroll = options.preventScroll; },
  };
}

for (const edit of ["typing", "example"]) {
  test(edit + " hides old answers and invalidates pending replies", async () => {
    const nodes = {};
    const get = id => nodes[id] ??= element();
    let finish;
    const context = {
      document: {
        getElementById: get, createElement: element,
        querySelector: () => ({ value: "case" }), querySelectorAll: () => [],
      },
      scrollY: 300, innerHeight: 600,
      fetch: url => url === "/api/cases" ? { json: () => [] }
        : new Promise(resolve => { finish = resolve; }),
    };
    vm.runInNewContext(fs.readFileSync(__dirname + "/../legal_desk/static/app.js", "utf8"), context);
    context.show = () => { get("result").hidden = false; };
    function change() {
      if (edit === "typing") {
        get("question").value = "changed";
        get("question").input();
      } else {
        get("examples-case").items[0].child.click();
        assert.equal(get("question").preventScroll, true);
      }
    }
    get("result").hidden = false;
    change();
    assert.equal(get("result").hidden, true);
    assert.equal(get("main").style.minHeight, "800px");
    const pending = get("form").submit({ preventDefault() {} });
    change();
    finish({ ok: true, json: () => ({}) });
    await pending;
    assert.equal(get("result").hidden, true);
    assert.equal(get("submit").disabled, false);
  });
}
