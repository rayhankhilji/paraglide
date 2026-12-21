const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("eco", {
  platform: process.platform,
  on: (name, f) => ipcRenderer.on(`eco:${name}`, (_e, data) => f(data)),
  send: (name, data) => ipcRenderer.send(`eco:${name}`, data),
  invoke: (name, data) => ipcRenderer.invoke(`eco:${name}`, data),
});
