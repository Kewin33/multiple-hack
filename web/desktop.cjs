const {
  app,
  BrowserWindow,
  Tray,
  Menu,
  screen,
  ipcMain,
  globalShortcut,
} = require("electron");
const path = require("node:path");
const icon = path.join(__dirname, "public/marble.png");
let restart,
  tray,
  panel,
  bubble,
  expanded = false,
  activity = "idle",
  phase = "ready",
  paused = false,
  hint = "",
  label = "",
  page = "console";
let tall = false,
  taskActive = false,
  spotlight = false,
  keys = {},
  clickTimer;
function launch() {
  spotlight = true;
  expand(true);
  bubble.show();
  bubble.focus();
  shortcuts();
}
function position() {
  const { x, y, width, height } = screen.getPrimaryDisplay().workArea;
  const w = spotlight ? 490 : expanded ? 340 : 64,
    h = spotlight ? (tall ? 436 : 64) : expanded ? 156 : 64;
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
      spotlight,
      keys,
      page,
      phase,
      label,
      activity: hint && phase === "ready" ? "review" : activity,
    });
}
let shrink;
function expand(value) {
  if (!value) spotlight = false;
  expanded = value;
  clearTimeout(shrink);
  if (value) position();
  else shrink = setTimeout(position, 320);
  sync();
}
function control(name) {
  if (name === "escape" && (spotlight || taskActive)) {
    bubble.webContents.send("navigate", "stopTask");
    return;
  }
  if (name === "hide") {
    expand(false);
    shortcuts();
    return;
  }
  if (name === "pause" || name === "escape")
    panel.webContents.send("navigate", name);
  if (name === "preview" && !paused) {
    panel.webContents.send("navigate", "completion");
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
  bind(
    "Escape",
    outside && (taskActive || expanded || phase === "running"),
    () => control("escape"),
  );

  bind(
    keys.undo || "Control+Shift+Z",
    outside && !!hint && (expanded || phase === "running"),
    () => panel.webContents.send("navigate", "undo"),
  );
  bind(keys.spotlight || "Alt+Shift+Space", true, launch);
  if (keys.stop && keys.stop !== "Escape")
    bind(
      keys.stop,
      outside && (taskActive || expanded || phase === "running"),
      () => control("escape"),
    );
  bind(keys.preview || "Control+Alt+Space", !paused, () => control("preview"));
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
      click: () => restart(),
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
          restart();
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
  function create(options, hash, owner, reload = false) {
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
    win.webContents.on("did-finish-load", () => {
      if (win === panel || win === bubble) sync();
    });
    if (hash === "bubble")
      owner.webContents.once("did-finish-load", () => {
        const origin = new URL(owner.webContents.getURL()).origin;
        if (origin.startsWith("http://127.0.0.1:"))
          win.loadURL(origin + "/#bubble");
      });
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
      win
        .loadURL(reload ? url.origin + "/" : url.href)
        .catch(() => console.error("Backend unavailable"));
    }
    return win;
  }
  const consoleOptions = { width: 940, height: 690 };
  const dotOptions = {
    transparent: true,
    frame: false,
    alwaysOnTop: true,
    skipTaskbar: true,
    resizable: false,
    hasShadow: false,
  };
  function attachConsole(win) {
    win.on("close", (event) => {
      if (!app.isQuitting) {
        event.preventDefault();
        win.hide();
      }
    });
  }
  app.on("before-quit", () => (app.isQuitting = true));
  panel = create(consoleOptions, "console");
  attachConsole(panel);
  bubble = create(dotOptions, "bubble", panel);
  position();
  screen.on("display-metrics-changed", position);
  bubble.once("ready-to-show", () => bubble.showInactive());
  panel.once("ready-to-show", () => panel.show());
  let restarting = false;
  restart = async () => {
    if (restarting) return;
    restarting = true;
    const next = create(consoleOptions, "console", null, true);
    const dot = create(dotOptions, "bubble", next);
    let timer;
    const ready = (win) =>
      new Promise((resolve, reject) => {
        win.webContents.once("did-finish-load", resolve);
        win.webContents.once("did-fail-load", () =>
          reject(Error("Dashboard unavailable")),
        );
      });
    try {
      await Promise.race([
        Promise.all([ready(next), ready(dot)]),
        new Promise((_, reject) => {
          timer = setTimeout(() => reject(Error("Startup timed out")), 15000);
        }),
      ]);
      const ok = await next.webContents.executeJavaScript(
        "fetch('/api/v1/status').then(r=>r.ok)",
      );
      if (!ok) throw Error("Dashboard session unavailable");
      const oldPanel = panel,
        oldDot = bubble;
      clearTimeout(clickTimer);
      clearTimeout(shrink);
      clickTimer = null;
      panel = next;
      bubble = dot;
      expanded = spotlight = tall = taskActive = false;
      hint = label = "";
      phase = "ready";
      page = "console";
      attachConsole(panel);
      oldPanel.destroy();
      oldDot.destroy();
      position();
      sync();
      bubble.showInactive();
      panel.show();
      panel.focus();
      globalShortcut.unregisterAll();
      shortcuts();
      panel.webContents.send("navigate", "refresh");
    } catch (error) {
      if (next !== panel) next.destroy();
      if (dot !== bubble) dot.destroy();
      require("electron").dialog.showErrorBox(
        "Marble restart failed",
        error.message,
      );
    } finally {
      clearTimeout(timer);
      restarting = false;
    }
  };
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
    if (JSON.stringify(keys) !== JSON.stringify(state.keys || {})) {
      globalShortcut.unregisterAll();
      keys = state.keys || {};
      shortcuts();
    }
    activity = state.activity;
    if (paused !== state.paused) {
      paused = state.paused;
      updateTray();
      shortcuts();
    }
    const id = paused ? "" : state.run || state.hint;
    if (id !== hint) {
      hint = id;
      label = state.label;
      phase = state.run ? "running" : "ready";
      // The backend has already checked the workflow idle delay and safety gates.
      if (!spotlight) expand(Boolean(id));
      else sync();
      shortcuts();
    } else sync();
  });
  ipcMain.on("action", (event, action, value) => {
    switch (action) {
      case "spotSize":
        if (event.sender === bubble.webContents) {
          tall = !!value;
          if (spotlight) position();
        }
        break;
      case "taskActive":
        if (event.sender === bubble.webContents) {
          taskActive = !!value;
          shortcuts();
        }
        break;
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
        open("console");
        panel.webContents.send("navigate", "reveal");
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
      case "dot":
        if (clickTimer) {
          clearTimeout(clickTimer);
          clickTimer = null;
          open("console");
        } else
          clickTimer = setTimeout(() => {
            clickTimer = null;
            if (spotlight) control("hide");
            else launch();
          }, 300);
        break;
      case "restore":
        if (hint) {
          expand(true);
          shortcuts();
        } else open("console");
        break;
      case "escape":

      case "preview":
        control(action);
        break;
    }
  });
});
