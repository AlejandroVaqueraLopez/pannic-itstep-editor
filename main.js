const electron = require('electron');
const childProcess = require('child_process');//para ejecutar venv scripts y python
const fs = require('fs');
const path = require('path');

const app = electron.app;
const BrowserWindow = electron.BrowserWindow;
const ipcMain = electron.ipcMain;
const dialog = electron.dialog;


function findPythonPath() {//entorno .venv
    if (process.env.PANNIC_PYTHON) {
        return process.env.PANNIC_PYTHON;
    }

    const windowsVenv = path.join(__dirname, '.venv', 'Scripts', 'python.exe');
    if (fs.existsSync(windowsVenv)) {
        return windowsVenv;
    }

    const unixVenv = path.join(__dirname, '.venv', 'bin', 'python');
    if (fs.existsSync(unixVenv)) {
        return unixVenv;
    }

    return 'python';
}


function createWindow() {
    const window = new BrowserWindow({
        width: 762,
        height: 430,
        useContentSize: true,
        autoHideMenuBar: false,
        resizable:false,
        webPreferences: {
            preload: path.join(__dirname, 'preload.js'),
            contextIsolation: true,
            nodeIntegration: false
        }
    });

    window.loadFile('index.html');
}


function buildScriptArguments(inputPath, outputPath, options) {
    const scriptPath = path.join(__dirname, 'python', 'simple_editor.py');
    const scriptArguments = [scriptPath, inputPath, outputPath];

    if (options.cutSilences) {
        scriptArguments.push('--cut-silences');
    }

    if (options.caption) {
        scriptArguments.push('--caption');
    }

    return scriptArguments;
}


function sendStatusLines(event, text) {
    const lines = text.split('\n');

    for (let index = 0; index < lines.length; index++) {
        const line = lines[index];

        if (line.startsWith('STATUS:')) {
            const message = line.substring(7).trim();
            event.sender.send('export-status', message);
        }
    }
}


function runPython(event, inputPath, outputPath, options) {
    return new Promise(function (resolve) {
        const pythonPath = findPythonPath();
        const scriptArguments = buildScriptArguments(inputPath, outputPath, options);

        process.env.PYTHONUNBUFFERED = '1';
        process.env.PYTHONIOENCODING = 'utf-8';

        //script de python + flags
        const child = childProcess.spawn(pythonPath, scriptArguments);

        let errorText = '';

        child.stdout.on('data', function (chunk) {
            sendStatusLines(event, chunk.toString('utf8'));
        });

        child.stderr.on('data', function (chunk) {
            errorText = errorText + chunk.toString('utf8');
        });

        child.on('error', function (error) {
            resolve({ ok: false, error: 'error en python: ' + error.message });
        });

        child.on('close', function (exitCode) {
            if (exitCode === 0) {
                resolve({ ok: true, outputPath: outputPath });
            } else {
                resolve({ ok: false, error: errorText.slice(-600) });
            }
        });
    });
}


function exportVideo(event, options) {
    const parsedPath = path.parse(options.inputPath);
    const suggestedPath = path.join(parsedPath.dir, parsedPath.name + '_editado.mp4');

    const outputPath = dialog.showSaveDialogSync({
        title: 'Guardar video',
        defaultPath: suggestedPath,
        filters: [{ name: 'Video MP4', extensions: ['mp4'] }]
    });

    if (outputPath === undefined) {
        return { canceled: true };
    }

    return runPython(event, options.inputPath, outputPath, options);
}


ipcMain.handle('export-video', exportVideo);

app.whenReady().then(createWindow);

app.on('window-all-closed', function () {
    app.quit();
});
