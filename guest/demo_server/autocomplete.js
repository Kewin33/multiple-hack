// First browser adapter. Only ask other visible, same-origin scenario windows
// for matching text. No captured page text is persisted or sent to a provider.
(() => {
  const channel = new BroadcastChannel("marble-completions");
  const fields = "input[type=text], textarea";
  let shortcuts, lastTrigger;
  window.marbleMatches = (e, name) => {
    const key =
      e.code === "Space"
        ? "Space"
        : e.key.length === 1
          ? e.key.toUpperCase()
          : e.key;
    const combo = [
      e.ctrlKey && "Control",
      e.altKey && "Alt",
      e.shiftKey && "Shift",
      key,
    ]
      .filter(Boolean)
      .join("+");
    return (
      !e.metaKey &&
      combo ===
        (shortcuts?.[name] ?? (name === "undo" ? "Control+Shift+Z" : "Tab"))
    );
  };
  let delay = 0,
    timer,
    pending,
    ghost,
    lastTab,
    undo;

  function clear() {
    clearTimeout(timer);
    if (
      pending?.field.getAttribute("aria-description") ===
      "Marble inline completion available"
    )
      pending.field.removeAttribute("aria-description");
    pending = undefined;
    lastTab = undefined;
    ghost?.remove();
    ghost = undefined;
  }

  async function settings() {
    let next = 0;
    try {
      const response = await fetch("/autocomplete/settings", {
        cache: "no-store",
        signal: AbortSignal.timeout(1500),
      });
      const { delay_ms, shortcuts: keys, trigger = 0 } = await response.json();
      shortcuts = keys;
      if (
        delay_ms &&
        delay &&
        lastTrigger !== undefined &&
        trigger > lastTrigger &&
        document.hasFocus()
      ) {
        const field = document.activeElement;
        if (
          field?.matches(fields) &&
          !field.readOnly &&
          field.value.trim().length >= 3
        )
          suggest(field, 0);
      }
      lastTrigger = trigger;
      if (Number.isInteger(delay_ms) && delay_ms >= 100 && delay_ms <= 3600000)
        next = delay_ms;
    } catch {
      // Fail closed when the settings service is unavailable.
    }
    if (delay !== next) {
      clear();
      delay = next;
    }
    setTimeout(settings, 450);
  }
  settings();

  function match(prefix) {
    if (!delay || document.hidden) return;
    const walker = document.createTreeWalker(
      document.body,
      NodeFilter.SHOW_TEXT,
    );
    // Try the longest trailing phrase first, then shorter word-boundary matches.
    const phrases = Array.from(prefix.matchAll(/[\p{L}\p{N}]+/gu), (m) =>
      prefix.slice(m.index),
    )
      .filter((part) => part.trim().length >= 3)
      .slice(-12);
    let best;
    while (walker.nextNode()) {
      const node = walker.currentNode;
      const text = node.data.trim().split(" · ")[0];
      const lower = text.toLowerCase();
      const part = phrases.find((p) => lower.startsWith(p.toLowerCase()));
      if (
        !part ||
        text.length <= part.length ||
        node.parentElement.closest(
          "script,style,input,textarea,button,[aria-hidden=true]",
        )
      )
        continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      const r = range.getBoundingClientRect();
      if (
        !r.width ||
        !r.height ||
        r.bottom <= 0 ||
        r.top >= innerHeight ||
        r.right <= 0 ||
        r.left >= innerWidth ||
        getComputedStyle(node.parentElement).visibility !== "visible"
      )
        continue;
      const suffix = text.slice(part.length, part.length + 180);
      if (
        !best ||
        part.length > best.score ||
        (part.length === best.score && suffix.length < best.suffix.length)
      )
        best = { score: part.length, suffix };
    }
    return best;
  }

  function current() {
    const f = pending?.field;
    return (
      !!delay &&
      document.hasFocus() &&
      document.activeElement === f &&
      f.value === pending.prefix &&
      f.selectionStart === f.value.length &&
      f.selectionEnd === f.value.length
    );
  }

  function show(id, candidate) {
    if (
      !pending ||
      id !== pending.id ||
      !candidate ||
      !current() ||
      lastTab !== undefined
    )
      return;
    const { score, suffix } = candidate;
    if (
      ghost &&
      (score < pending.score ||
        (score === pending.score && suffix.length >= pending.suffix.length))
    )
      return;
    ghost?.remove();
    pending.score = score;
    const f = pending.field;
    const rect = f.getBoundingClientRect();
    const style = getComputedStyle(f);
    ghost = document.createElement("div");
    ghost.setAttribute("aria-hidden", "true");
    Object.assign(ghost.style, {
      position: "fixed",
      left: rect.left + "px",
      top: rect.top + "px",
      width: rect.width + "px",
      height: rect.height + "px",
      font: style.font,
      lineHeight: style.lineHeight,
      letterSpacing: style.letterSpacing,
      padding: style.padding,
      color: "transparent",
      border: style.borderWidth + " solid transparent",
      boxSizing: "border-box",
      whiteSpace: f.tagName === "TEXTAREA" ? "pre-wrap" : "pre",
      overflowWrap: "break-word",
      overflow: "hidden",
      pointerEvents: "none",
      zIndex: 2147483646,
    });
    ghost.textContent = f.value;
    const tail = document.createElement("span");
    tail.style.color = style.color;
    tail.style.opacity = "0.45";
    tail.textContent = suffix;
    ghost.append(tail);
    document.body.append(ghost);
    ghost.scrollTop = f.scrollTop;
    ghost.scrollLeft = f.scrollLeft;
    pending.suffix = suffix;
    f.setAttribute("aria-description", "Marble inline completion available");
  }

  channel.onmessage = ({ data }) => {
    if (!delay) return;
    if (data.prefix) {
      const candidate = match(data.prefix);
      if (candidate) channel.postMessage({ id: data.id, candidate });
    } else show(data.id, data.candidate);
  };

  document.addEventListener("input", (e) => {
    clear();
    undo = undefined;
    const f = e.target;
    if (
      !e.isTrusted ||
      !delay ||
      e.isComposing ||
      !f.matches(fields) ||
      f.readOnly ||
      f.value.trim().length < 3 ||
      !e.inputType?.startsWith("insert")
    )
      return;
    suggest(f, delay);
  });
  function suggest(f, wait) {
    clear();
    pending = { id: crypto.randomUUID(), field: f, prefix: f.value };
    timer = setTimeout(() => {
      if (!current()) return;
      const { id } = pending;
      const prefix = pending.prefix.slice(-240);
      channel.postMessage({ id, prefix });
      show(id, match(prefix));
    }, wait);
  }

  document.addEventListener("keydown", (e) => {
    const f = e.target;
    if (
      undo &&
      window.marbleMatches(e, "undo") &&
      f === undo.field &&
      f.value === undo.value
    ) {
      e.preventDefault();
      f.setRangeText("", undo.start, f.value.length, "end");
      undo = undefined;
      f.dispatchEvent(new Event("input", { bubbles: true }));
      return;
    }
    if (!window.marbleMatches(e, "accept") || !ghost || !current()) {
      clear();
      return;
    }
    e.preventDefault();
    if (e.repeat) return;
    const now = performance.now();
    if (shortcuts?.accept && shortcuts.accept !== "Tab") lastTab = now;
    if (lastTab === undefined) {
      lastTab = now;
      timer = setTimeout(clear, 350);
      return;
    }
    if (now - lastTab > 350) return clear();
    const start = f.value.length;
    f.setRangeText(pending.suffix, start, start, "end");
    clear();
    f.dispatchEvent(new Event("input", { bubbles: true }));
    undo = { field: f, start, value: f.value };
  });
  for (const name of [
    "blur",
    "pointerdown",
    "resize",
    "scroll",
    "visibilitychange",
  ])
    window.addEventListener(name, clear, true);
})();
