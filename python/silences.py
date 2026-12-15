import subprocess
import sys

SILENCE_NOISE_LEVEL = "-35dB"#umbral
SILENCE_MINIMUM_SECONDS = 0.4
SILENCE_PADDING_SECONDS = 0.1


def run_command(command):
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        sys.stderr.write(result.stderr)
        sys.exit(1)
    return result


def get_video_duration(video_path):
    command = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        video_path,
    ]
    result = run_command(command)
    return float(result.stdout.strip())


#[[inicio, fin],...]
def find_silences(video_path, video_duration):
    audio_filter = "silencedetect=noise=" + SILENCE_NOISE_LEVEL + ":d=" + str(SILENCE_MINIMUM_SECONDS)
    command = ["ffmpeg", "-i", video_path, "-vn", "-af", audio_filter, "-f", "null", "-"]
    result = run_command(command)

    silences = []
    silence_start = None

    for line in result.stderr.splitlines():
        if "silence_start:" in line:
            text = line.split("silence_start:")[1].strip()
            silence_start = float(text)
        if "silence_end:" in line:
            text = line.split("silence_end:")[1].split("|")[0].strip()
            silence_end = float(text)
            if silence_start is not None:
                silences.append([silence_start, silence_end])
                silence_start = None

    if silence_start is not None:
        silences.append([silence_start, video_duration])

    return silences


#tramos con voz
def build_speech_segments(silences, video_duration):
    speech_segments = []
    current_start = 0.0

    for silence in silences:
        cut_start = silence[0] + SILENCE_PADDING_SECONDS
        cut_end = silence[1] - SILENCE_PADDING_SECONDS

        if cut_end - cut_start < 0.05:
            continue

        if cut_start - current_start > 0.05:
            speech_segments.append([current_start, cut_start])
        current_start = cut_end

    if video_duration - current_start > 0.05:
        speech_segments.append([current_start, video_duration])

    return speech_segments


def get_speech_segments(video_path):
    video_duration = get_video_duration(video_path)
    silences = find_silences(video_path, video_duration)
    return build_speech_segments(silences, video_duration)
