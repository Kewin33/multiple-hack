// No backend writes here. Electron runs the presentation fixture.
function controls(render, schedule = setTimeout, cancel = clearTimeout) {
  let state = { paused: false, expanded: false, phase: "ready" },
    timer,
    lastTab;
  function update(changes) {
    lastTab = undefined;
    state = { ...state, ...changes };
    render(state);
  }
  return function handle(name, now = performance.now()) {
    if (name === "pause") {
      cancel(timer);
      update({ paused: !state.paused, expanded: false, phase: "ready" });
      return;
    }
    if (state.paused) return;
    if (name === "escape") {
      cancel(timer);
      update({
        expanded: false,
        phase: state.phase === "running" ? "stopped" : state.phase,
      });
      return;
    }
    if (name === "restore") {
      update({ expanded: true });
      return;
    }
    if (name === "hide") {
      update({ expanded: false });
      return;
    }
    if (state.phase === "running") return;
    if (name === "preview") {
      update({ expanded: true, phase: "ready" });
      return;
    }
    if (!state.expanded || state.phase !== "ready") return;
    if (name === "tab") {
      const delta = now - (lastTab ?? -Infinity);
      lastTab = now;
      if (delta < 55 || delta > 350) return;
    } else if (name !== "accept") return;
    update({ phase: "running" });
    timer = schedule(() => update({ phase: "completed" }), 3000);
  };
}
module.exports = controls;
