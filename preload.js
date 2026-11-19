const { contextBridge, ipcRenderer, webUtils } = require('electron');

contextBridge.exposeInMainWorld('pannic', {
    getFilePath: (file) => webUtils.getPathForFile(file),
    exportVideo: (options) => ipcRenderer.invoke('export-video', options),
    onStatus: (callback) => {
        ipcRenderer.on('export-status', (event, message) => callback(message));
    }
});
