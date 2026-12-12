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
  activity = "idle",
  phase = "ready",
  paused = false,
  hint = "",
  label = "",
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
    win.webContents.send("state", {
      paused,
      expanded,
      page,
      phase,
      label,
      activity,
    });
}
let shrink;
function expand(value) {
  expanded = value;
  clearTimeout(shrink);
  if (value) position();
  else shrink = setTimeout(position, 320);
  sync();
}
function control(name) {
  if (name === "hide") {
    expand(false);
    shortcuts();
    return;
  }
  if (name === "pause" || name === "escape")
    panel.webContents.send("navigate", name);
  if (name === "preview" && !paused) {
    panel.webContents.send("navigate", "refresh");
    if (hint) expand(true);
    else open("console");
  }
  shortcuts();
}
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

  bind(
    "Control+Shift+Z",
    outside && !!hint && (expanded || phase === "running"),
    () => panel.webContents.send("navigate", "undo"),
  );
  bind("Control+Alt+Space", !paused, () => control("preview"));
}
function open(target) {
  page = target;
  panel.webContents.send("navigate", target);
  control("hide");
  if (panel.isMinimized()) panel.restore();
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
let xfceTray;
function updateTray() {
  if (xfceTray?.stdin.writable)
    xfceTray.stdin.write(paused ? "paused\n" : "active\n");
  if (tray) tray.setContextMenu(menu());
}
function electronTray() {
  tray = new Tray(icon);
  tray.setToolTip("Marble");
  tray.on("click", () => open("console"));
  updateTray();
}
function startTray() {
  if (
    process.platform !== "linux" ||
    !process.env.XDG_CURRENT_DESKTOP?.toLowerCase().includes("xfce")
  )
    return electronTray();
  const child = require("node:child_process").spawn(
    "/usr/bin/python3",
    [path.join(__dirname, "xfce-tray.py"), icon],
    { stdio: ["pipe", "pipe", "inherit"] },
  );
  xfceTray = child;
  child.on("error", (err) => console.warn(err.message));
  child.stdin.on("error", (err) => console.warn(err.message));
  require("node:readline")
    .createInterface({ input: child.stdout })
    .on("line", (cmd) => {
      switch (cmd) {
        case "console":
          open("console");
          break;
        case "prefs":
          open("General");
          break;
        case "pause":
          toggle();
          break;
        case "restart":
          app.relaunch();
          app.quit();
          break;
        case "quit":
          app.quit();
          break;
      }
    });
  child.once("close", () => {
    xfceTray = undefined;
    if (!app.isQuitting) electronTray();
  });
  app.once("before-quit", () => child.stdin.end());
  updateTray();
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
    if (hash === "bubble")
      win.loadFile(path.join(__dirname, "dist/index.html"), { hash });
    else {
      const url = new URL(
        process.env.MARBLE_AUTH_URL || "http://127.0.0.1:8790/",
      );
      if (
        url.protocol !== "http:" ||
        url.hostname !== "127.0.0.1" ||
        !["/", "/api/v1/auth"].includes(url.pathname)
      )
        throw Error("Expected local dashboard bootstrap URL");
      win.webContents.on("will-redirect", (e, dest) => {
        if (new URL(dest).origin !== url.origin) e.preventDefault();
      });
      win.loadURL(url.href).catch(() => console.error("Backend unavailable"));
    }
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
  startTray();
  shortcuts();
  app.on("browser-window-focus", shortcuts);
  app.on("browser-window-blur", () => setImmediate(shortcuts));
  const keyStatus = require("./keys.cjs")(path.resolve(__dirname, "../.env"));
  ipcMain.handle("key-status", (event, provider, value) => {
    if (
      event.sender !== panel.webContents ||
      event.senderFrame !== panel.webContents.mainFrame
    )
      throw new Error("Unavailable");
    return keyStatus(provider, value);
  });
  ipcMain.on("report", (event, state) => {
    if (event.sender !== panel.webContents) return;
    activity = state.activity;
    if (paused !== state.paused) {
      paused = state.paused;
      updateTray();
    }
    const id = paused ? "" : state.run || state.hint;
    if (id !== hint) {
      hint = id;
      label = state.label;
      phase = state.run ? "running" : "ready";
      delivered = false;
      expand(false);
      shortcuts();
    } else sync();
  });
  ipcMain.on("action", (event, action, value) => {
    switch (action) {
      case "undo":
        panel.webContents.send("navigate", "undo");
        break;
      case "minimize":
        if (event.sender === panel.webContents) {
          control("hide");
          panel.minimize();
        }
        break;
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
        if (hint) {
          delivered = true;
          expand(true);
          shortcuts();
        } else open("console");
        break;
      case "escape":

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
    if (!hint || paused || delivered) {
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
      expand(true);
      shortcuts();
    }
  }, 50);
});
