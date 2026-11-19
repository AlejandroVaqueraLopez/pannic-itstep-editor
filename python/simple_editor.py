import argparse
import os
import shutil
import subprocess
import sys
import tempfile

SILENCE_NOISE_LEVEL = "-35dB"
SILENCE_MINIMUM_SECONDS = 0.4
SILENCE_PADDING_SECONDS = 0.1


def show_status(message):
    print("STATUS: " + message, flush=True)

def run_command(command, working_folder=None):
    result = subprocess.run(
        command,
        cwd=working_folder,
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


#silences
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

    # Si el video termina en silencio, ffmpeg no escribe silence_end
    if silence_start is not None:
        silences.append([silence_start, video_duration])

    return silences


def build_speech_segments(silences, video_duration):
    speech_segments = []
    current_start = 0.0

    for silence in silences:
        # Se deja un poco de silencio en los bordes para que el corte no suene brusco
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


def remove_silences(video_path, output_path, work_folder):
    show_status("Detectando silencios...")
    video_duration = get_video_duration(video_path)
    silences = find_silences(video_path, video_duration)
    segments = build_speech_segments(silences, video_duration)

    show_status("Cortando " + str(len(segments)) + " fragmentos...")
    clip_names = []

    for index in range(len(segments)):
        start = segments[index][0]
        length = segments[index][1] - segments[index][0]
        clip_name = "clip_" + str(index) + ".mp4"
        clip_path = os.path.join(work_folder, clip_name)

        command = [
            "ffmpeg", "-y",#sobreescritura if exists
            "-ss", str(start),#inicio del corte
            "-i", video_path,#video entrada
            "-t", str(length),#duracion
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",#codecs H.264, preset de poca compresion
            "-pix_fmt", "yuv420p",#formato de color
            "-c:a", "aac", "-b:a", "160k",#audio
            clip_path,#archivo salida
        ]
        run_command(command)
        clip_names.append(clip_name)

    list_path = os.path.join(work_folder, "clips.txt")
    with open(list_path, "w", encoding="utf-8") as list_file:
        for clip_name in clip_names:
            list_file.write("file '" + clip_name + "'\n")

    show_status("Uniendo fragmentos...")
    command = [
        "ffmpeg", "-y",
        "-f", "concat",#concat => lee la lista de segmentos y crea un nuevo clip con todos pegados
        "-safe", "0",
        "-i", "clips.txt",
        "-c", "copy",
        output_path,
    ]
    run_command(command, work_folder)



#main
def read_arguments():
    parser = argparse.ArgumentParser(description="Editor simple: recorte de silencios")
    parser.add_argument("input", help="video de entrada")
    parser.add_argument("output", help="video de salida")
    parser.add_argument("--cut-silences", action="store_true", help="eliminar silencios")
    return parser.parse_args()


def main():
    arguments = read_arguments()
    input_path = os.path.abspath(arguments.input)
    output_path = os.path.abspath(arguments.output)

    work_folder = tempfile.mkdtemp()

    try:
        if arguments.cut_silences:
            remove_silences(input_path, output_path, work_folder)
        else:
            shutil.copyfile(input_path, output_path)#default solo copia el mismo video

        show_status("Listo")
    finally:
        shutil.rmtree(work_folder, ignore_errors=True) #elimina la carpeta temporal


if __name__ == "__main__":
    main()
