const zone = document.getElementById('dropzone');
const input = document.getElementById('video-input');
const exportButton = document.getElementById('btn-export');
const fileName = document.getElementById('file-name');
const statusText = document.getElementById('status');
const captionSwitch = document.getElementById('switch-caption');
const cutSilencesSwitch = document.getElementById('switch-cut-silences');

let isExporting = false;

function showStatus(message, kind) {
    statusText.textContent = message;
    statusText.className = 'status ' + (kind || '');
}

function updateInterface() {
    const hasVideo = input.files.length > 0;
    exportButton.disabled = !hasVideo || isExporting;
    fileName.textContent = hasVideo ? input.files[0].name : '';
}

function isValidVideo(file) {
    const name = file.name.toLowerCase();
    return name.endsWith('.mp4') || name.endsWith('.mov');
}

input.addEventListener('change', updateInterface);

['dragenter', 'dragover'].forEach((eventName) => {
    zone.addEventListener(eventName, (event) => {
        event.preventDefault();
        zone.classList.add('over');
    });
});

['dragleave', 'drop'].forEach((eventName) => {
    zone.addEventListener(eventName, (event) => {
        event.preventDefault();
        zone.classList.remove('over');
    });
});

zone.addEventListener('drop', (event) => {
    const files = event.dataTransfer.files;
    if (files.length > 0 && isValidVideo(files[0])) {
        input.files = files;
        updateInterface();
    }
});

window.pannic.onStatus((message) => {
    showStatus(message, '');
});

exportButton.addEventListener('click', async () => {
    isExporting = true;
    updateInterface();
    showStatus('Preparando...', '');

    const result = await window.pannic.exportVideo({
        inputPath: window.pannic.getFilePath(input.files[0]),
        captions: captionSwitch.checked,
        cutSilences: cutSilencesSwitch.checked
    });

    isExporting = false;
    updateInterface();

    if (result.canceled) {
        showStatus('', '');
    } else if (result.ok) {
        showStatus('Video guardado en: ' + result.outputPath, 'done');
    } else {
        showStatus('Error: ' + result.error, 'error');
    }
});
