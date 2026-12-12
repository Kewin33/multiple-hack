const test = require("node:test");
const assert = require("node:assert/strict");
const controls = require("./controls.cjs");
test("double Tab needs a visible suggestion and two quick presses", () => {
  let state, finish;
  const press = controls(
    (s) => (state = s),
    (fn) => {
      finish = fn;
    },
  );
  press("preview");
  press("tab", 0);
  press("tab", 500);
  assert.equal(state.phase, "ready");
  press("hide");
  press("tab", 600);
  press("tab", 750);
  assert.equal(state.expanded, false);
  press("restore");
  press("tab", 800);
  press("tab", 1000);
  assert.equal(state.phase, "running");
  press("preview");
  assert.equal(state.phase, "running");
  finish();
  assert.equal(state.phase, "completed");
  press("escape");
  press("restore");
  assert.equal(state.phase, "completed");
});
test("stop cancels a run, pause suppresses new suggestions", () => {
  let state, cancelled;
  const press = controls(
    (s) => (state = s),
    () => 123,
    (id) => (cancelled = id),
  );
  press("preview");
  press("accept");
  press("escape");
  assert.equal(cancelled, 123);
  assert.equal(state.phase, "stopped");
  assert.equal(state.expanded, false);
  press("pause");
  press("preview");
  press("restore");
  assert.equal(state.expanded, false);
  press("pause");
  press("preview");
  assert.equal(state.expanded, true);
});
