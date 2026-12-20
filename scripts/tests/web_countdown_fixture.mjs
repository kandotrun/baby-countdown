import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

export function countdownScript(html) {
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

export const html = readFileSync(new URL("../../web/public/index.html", import.meta.url), "utf8");
const source = countdownScript(html);

export function countdown(instant, legacyClock = false) {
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
