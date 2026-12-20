import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { runInNewContext } from "node:vm";

function countdownScript(html) {
  const lines = html.split("\n");
  const markers = lines.map(line => line.trim());
  const start = markers.indexOf("<script>");
  const end = markers.indexOf("</script>");
  assert.ok(start >= 0 && end > start, "Expected a countdown script on its own lines in web/public/index.html");
  assert.ok(start === markers.lastIndexOf("<script>") && end === markers.lastIndexOf("</script>"),
    "Expected only one countdown script in web/public/index.html");
  const script = lines.slice(start + 1, end).join("\n");
  assert.ok(script.trim(), "The countdown script in web/public/index.html is empty");
  return script;
}

const source = countdownScript(readFileSync(new URL("../../web/public/index.html", import.meta.url), "utf8"));

test("the demo fixture must contain a single nonempty countdown script", () => {
  const block = "<script>\nrender();\n</script>";
  assert.equal(countdownScript(block), "render();");
  assert.throws(() => countdownScript("<script>\nrender();"), /own lines/);
  assert.throws(() => countdownScript(block + "\n" + block), /only one/);
  assert.throws(() => countdownScript("<script>\n  \n</script>"), /empty/);
});

function countdown(instant, legacyClock = false) {
  const nodes = new Map();
  const element = id => {
    if (!nodes.has(id)) nodes.set(id, { style: {}, querySelector: element });
    return nodes.get(id);
  };
  let now = Date.parse(instant);
  let formatters = 0;
  let render;
  runInNewContext(source, {
    Date: class extends Date {
      constructor() { super(now); }
    },
    Intl: {
      DateTimeFormat: class extends Intl.DateTimeFormat {
        constructor(locale, options) {
          if (legacyClock) delete options.hourCycle;
          super(locale, options);
          formatters += 1;
        }
      },
    },
    document: { getElementById: element },
    setInterval(callback, interval) {
      assert.equal(interval, 1000);
      render = callback;
    },
  });
  return {
    element,
    formatters: () => formatters,
    tick() { now += 1000; render(); },
  };
}

test("the web demo matches the iOS reference on August 3 in Tokyo", () => {
  const { element } = countdown("2026-08-02T15:00:00Z");
  assert.equal(String(element("days").textContent), "217");
  assert.match(element("weeks").innerHTML, /^9週0日 /);
  assert.match(element("elapsed").innerHTML, /^63日目 /);
  assert.equal(element("pct").textContent, "22%");
});

test("a live Tokyo midnight tick advances the week and trimester together", () => {
  for (const [instant, week, previous, next] of [
    ["2026-09-06T14:59:59Z", 14, "妊娠初期", "妊娠中期"],
    ["2026-12-13T14:59:59Z", 28, "妊娠中期", "妊娠後期"],
  ]) {
    const view = countdown(instant);
    const check = (weeks, remainder, trimester) => {
      const elapsed = weeks * 7 + remainder;
      assert.ok(view.element("weeks").innerHTML.startsWith(`${weeks}週${remainder}日 `));
      assert.ok(view.element("elapsed").innerHTML.startsWith(`${elapsed}日目 `));
      assert.equal(String(view.element("days").textContent), String(280 - elapsed));
      assert.equal(view.element("trimester").textContent, trimester);
    };
    check(week - 1, 6, previous);
    view.tick();
    check(week, 0, next);
  }
});

test("the last second, due day and first overdue day roll over at midnight JST", () => {
  const before = countdown("2027-03-07T14:59:59Z");
  assert.equal(String(before.element("days").textContent), "1");
  assert.match(before.element("caption").innerHTML, /00時間 00分 01秒/);
  before.tick();
  assert.equal(before.element("days").textContent, "0");
  assert.match(before.element("caption").innerHTML, /今日が予定日/);
  const due = countdown("2027-03-08T14:59:59Z");
  assert.equal(due.element("days").textContent, "0");
  due.tick();
  assert.equal(String(due.element("days").textContent), "1");
  assert.equal(due.element(".unit").textContent, "日目");
  assert.equal(due.element("pct").textContent, "100%");
});

test("the clock reuses its JST formatter while the displayed time advances", () => {
  const view = countdown("2027-03-07T14:58:59Z");
  for (let i = 0; i < 60; i += 1) view.tick();
  assert.match(view.element("caption").innerHTML, /00時間 00分 01秒/);
  assert.equal(view.formatters(), 1);
});

test("the afternoon countdown stays in 24-hour time when hourCycle is unsupported", () => {
  const afternoon = countdown("2027-03-07T04:00:00Z", true);
  assert.match(afternoon.element("caption").innerHTML, /11時間 00分 00秒/);
  const midnight = countdown("2027-03-06T15:00:01Z", true);
  assert.match(midnight.element("caption").innerHTML, /23時間 59分 59秒/);
});

test("progress stays at zero until the first day starts in Tokyo", () => {
  const view = countdown("2026-05-31T14:59:59Z");
  assert.equal(view.element("weeks").textContent, "—");
  assert.equal(view.element("pct").textContent, "0%");
  assert.equal(view.element("fill").style.width, "0%");
  view.tick();
  assert.match(view.element("weeks").innerHTML, /^0週0日 /);
  assert.equal(String(view.element("days").textContent), "280");
  assert.equal(view.element("pct").textContent, "0%");
});
