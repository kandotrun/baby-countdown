import assert from "node:assert/strict";
import { test } from "node:test";
import { countdown, html } from "./web_countdown_fixture.mjs";

function renderAt(instant) {
  const element = countdown(instant).element;
  return id => element(id).className;
}

test("web demo exposes a main landmark, hides decorative ring svg, and respects reduced motion", () => {
  assert.match(html, /<main class="wrap">/);
  assert.match(html, /<\/main>/);
  assert.match(html, /<svg[^>]*aria-hidden="true"/);
  assert.match(html, /@media\s*\(prefers-reduced-motion:\s*reduce\)/);
  assert.match(html, /<span id="t4">誕生<\/span>/);
});

test("timeline highlights each milestone and switches to birth on and after the due date", () => {
  const pre = renderAt("2026-05-31T14:59:59Z");
  assert.deepEqual([pre("t1"), pre("t2"), pre("t3"), pre("t4")], ["", "", "", ""]);

  const first = renderAt("2026-05-31T15:00:00Z");
  assert.deepEqual([first("t1"), first("t2"), first("t3"), first("t4")], ["on", "", "", ""]);

  const second = renderAt("2026-09-06T15:00:00Z");
  assert.deepEqual([second("t1"), second("t2"), second("t3"), second("t4")], ["", "on", "", ""]);

  const third = renderAt("2027-03-07T14:59:59Z");
  assert.deepEqual([third("t1"), third("t2"), third("t3"), third("t4")], ["", "", "on", ""]);

  const due = renderAt("2027-03-07T15:00:00Z");
  assert.deepEqual([due("t1"), due("t2"), due("t3"), due("t4")], ["", "", "", "on"]);

  const overdue = renderAt("2027-03-08T15:00:00Z");
  assert.deepEqual([overdue("t1"), overdue("t2"), overdue("t3"), overdue("t4")], ["", "", "", "on"]);
});

test("progress reaches 100% at Tokyo midnight and stays capped past the due date", () => {
  const before = countdown("2027-03-07T14:59:59Z").element;
  assert.equal(before("pct").textContent, "99%");
  assert.equal(String(before("days").textContent), "1");

  for (const [time, days] of [["2027-03-07T15:00:00Z", "0"], ["2027-03-09T15:00:00Z", 2]]) {
    const view = countdown(time).element;
    assert.equal(String(view("days").textContent), String(days));
    assert.equal(view("pct").textContent, "100%");
    assert.equal(view("fill").style.width, "100%");
    assert.equal(view("dot").style.left, "100%");
    assert.equal(view("ring").style.strokeDashoffset, "0");
  }
});
