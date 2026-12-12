const { contextBridge, ipcRenderer } = require("electron");
contextBridge.exposeInMainWorld("marble", {
  keyStatus: (provider, value) =>
    ipcRenderer.invoke("key-status", provider, value),
  report: (state) => ipcRenderer.send("report", state),
  action: (name, value) => ipcRenderer.send("action", name, value),
  navigate: (callback) =>
    ipcRenderer.on("navigate", (_, page) => callback(page)),
  listen: (callback) => {
    ipcRenderer.on("state", (_, state) => callback(state));
    ipcRenderer.send("action", "sync");
  },
});
