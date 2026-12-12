const {
  app,
  BrowserWindow,
  Tray,
  Menu,
  screen,
  ipcMain,
  powerMonitor,
  globalShortcut,
} = require("electron");
const path = require("node:path");
const icon = path.join(__dirname, "public/marble.png");
let tray,
  panel,
  bubble,
  expanded = false,
  phase = "ready",
  paused = false,
  delivered = false,
  page = "console",
  delay = 1.5;
function position() {
  const { x, y, width, height } = screen.getPrimaryDisplay().workArea;
  const w = expanded ? 340 : 64,
    h = expanded ? 156 : 64;
  bubble.setBounds({
    x: x + width - w - 36,
    y: y + height - h - 36,
    width: w,
    height: h,
  });
}
function sync() {
  for (const win of [panel, bubble])
    win.webContents.send("state", { paused, expanded, page, phase });
}
let shrink;
function expand(value) {
  expanded = value;
  clearTimeout(shrink);
  if (value) position();
  else shrink = setTimeout(position, 320);
  sync();
}
const control = require("./controls.cjs")((state) => {
  const changed = paused !== state.paused;
  paused = state.paused;
  phase = state.phase;
  if (changed) {
    delivered = false;
    tray.setContextMenu(menu());
  }
  if (state.expanded) delivered = true;
  expand(state.expanded);
  shortcuts();
});
function bind(key, enabled, callback) {
  if (enabled && !globalShortcut.isRegistered(key)) {
    if (!globalShortcut.register(key, callback))
      console.warn("Shortcut unavailable", key);
  } else if (!enabled) globalShortcut.unregister(key);
}
function shortcuts() {
  const outside = !BrowserWindow.getFocusedWindow();
  bind("Escape", outside && (expanded || phase === "running"), () =>
    control("escape"),
  );
  bind("Tab", outside && expanded && phase === "ready", () => control("tab"));
  bind("Control+Alt+Space", !paused, () => control("preview"));
}
function open(target) {
  page = target;
  panel.webContents.send("navigate", target);
  control("hide");
  panel.show();
  panel.focus();
}
function menu() {
  return Menu.buildFromTemplate([
    { label: "Open Marble Console", click: () => open("console") },
    { label: "Preferences", click: () => open("General") },
    { type: "separator" },
    {
      label: "Restart",
      click: () => {
        app.relaunch();
        app.quit();
      },
    },
    { label: paused ? "Resume" : "Pause", click: toggle },
    { label: "Quit", click: () => app.quit() },
  ]);
}
function toggle() {
  control("pause");
}
app.on("will-quit", () => globalShortcut.unregisterAll());
app.whenReady().then(() => {
  function create(options, hash) {
    const win = new BrowserWindow({
      show: false,
      icon,
      autoHideMenuBar: true,
      ...options,
      webPreferences: {
        sandbox: true,
        contextIsolation: true,
        preload: path.join(__dirname, "preload.cjs"),
      },
    });
    win.webContents.on("will-navigate", (event) => event.preventDefault());
    win.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
    win.webContents.on("did-finish-load", sync);
    win.loadFile(path.join(__dirname, "dist/index.html"), { hash });
    return win;
  }
  panel = create({ width: 940, height: 690 }, "console");
  panel.on("close", (event) => {
    if (!app.isQuitting) {
      event.preventDefault();
      panel.hide();
    }
  });
  app.on("before-quit", () => (app.isQuitting = true));
  bubble = create(
    {
      transparent: true,
      frame: false,
      alwaysOnTop: true,
      skipTaskbar: true,
      resizable: false,
      hasShadow: false,
    },
    "bubble",
  );
  position();
  screen.on("display-metrics-changed", position);
  bubble.once("ready-to-show", () => bubble.showInactive());
  panel.once("ready-to-show", () => panel.show());
  tray = new Tray(icon);
  tray.setToolTip("Marble");
  tray.setContextMenu(menu());
  tray.on("click", () => open("console"));
  shortcuts();
  app.on("browser-window-focus", shortcuts);
  app.on("browser-window-blur", () => setImmediate(shortcuts));
  ipcMain.on("action", (_, action, value) => {
    switch (action) {
      case "sync":
        sync();
        break;
      case "menu":
        menu().popup({ window: bubble });
        break;
      case "review":
        open("review");
        break;
      case "console":
        open("console");
        break;
      case "later":
        control("hide");
        break;
      case "pause":
        toggle();
        break;
      case "restore":
      case "tab":
      case "escape":
      case "accept":
      case "preview":
        control(action);
        break;
      case "delay":
        if (Number.isFinite(value) && value >= 1 && value <= 3600) {
          delay = value;
          if (phase !== "running") {
            delivered = false;
            control("hide");
          }
        }
        break;
    }
  });
  // Electron reports whole idle seconds. Time the fractional remainder
  // from the first observed idle second, resetting on new input.
  let firstIdleTick;
  setInterval(() => {
    if (paused || delivered) {
      firstIdleTick = undefined;
      return;
    }
    const seconds = powerMonitor.getSystemIdleTime();
    if (seconds < 1) {
      firstIdleTick = undefined;
      return;
    }
    const now = performance.now();
    if (
      firstIdleTick === undefined ||
      now - firstIdleTick >= (seconds + 1) * 1000
    ) {
      firstIdleTick = now - seconds * 1000;
    }
    if (seconds >= delay || now - firstIdleTick >= delay * 1000) {
      delivered = true;
      control("preview");
    }
  }, 50);
});
