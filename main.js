const { app, BrowserWindow, ipcMain, dialog } = require('electron');
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

function findPythonPath() {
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
        autoHideMenuBar: true,
        webPreferences: {
            preload: path.join(__dirname, 'preload.js'),
            contextIsolation: true,
            nodeIntegration: false
        }
    });
    window.loadFile('index.html');
}

function runPython(event, inputPath, outputPath, options) {
    return new Promise((resolve) => {
        const pythonPath = findPythonPath();
        const scriptPath = path.join(__dirname, 'python', 'simple_editor.py');
        const scriptArguments = [scriptPath, inputPath, outputPath];

        if (options.cutSilences) {
            scriptArguments.push('--cut-silences');
        }
        if (options.captions) {
            scriptArguments.push('--captions');
        }

        console.log('Usando Python:', pythonPath);

        const child = spawn(pythonPath, scriptArguments, {
            env: { ...process.env, PYTHONUNBUFFERED: '1', PYTHONIOENCODING: 'utf-8' }
        });

        let pendingText = '';
        let errorText = '';

        child.stdout.on('data', (chunk) => {
            pendingText = pendingText + chunk.toString('utf8');
            const lines = pendingText.split('\n');
            pendingText = lines.pop();

            for (const line of lines) {
                if (line.startsWith('STATUS:')) {
                    event.sender.send('export-status', line.slice(7).trim());
                }
            }
        });

        child.stderr.on('data', (chunk) => {
            errorText = errorText + chunk.toString('utf8');
        });

        child.on('error', (error) => {
            resolve({ ok: false, error: 'No se pudo iniciar Python: ' + error.message });
        });

        child.on('close', (exitCode) => {
            if (exitCode === 0) {
                resolve({ ok: true, outputPath: outputPath });
            } else {
                resolve({ ok: false, error: errorText.slice(-600) });
            }
        });
    });
}

ipcMain.handle('export-video', async (event, options) => {
    const parsedPath = path.parse(options.inputPath);
    const suggestedPath = path.join(parsedPath.dir, parsedPath.name + '_editado.mp4');

    const saveResult = await dialog.showSaveDialog({
        title: 'Guardar video',
        defaultPath: suggestedPath,
        filters: [{ name: 'Video MP4', extensions: ['mp4'] }]
    });

    if (saveResult.canceled) {
        return { canceled: true };
    }

    return runPython(event, options.inputPath, saveResult.filePath, options);
});

app.whenReady().then(createWindow);

app.on('window-all-closed', () => {
    app.quit();
});
