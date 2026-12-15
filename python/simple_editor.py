import argparse
import os
import shutil
import subprocess
import sys
import tempfile

import captions
import silences

CAPTION_STYLE = (
    "FontName=Arial,FontSize=18,Bold=1,"
    "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
    "BorderStyle=1,Outline=2,Shadow=0,Alignment=2,MarginV=30"
)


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


#aplica los tramos de silences.py al video
def cut_silences(video_path, segments, output_path, work_folder):
    show_status("Cortando " + str(len(segments)) + " fragmentos...")
    clip_names = []

    for index in range(len(segments)):
        start = segments[index][0]
        length = segments[index][1] - segments[index][0]
        clip_name = "clip_" + str(index) + ".mp4"
        clip_path = os.path.join(work_folder, clip_name)

        command = [
            "ffmpeg", "-y",
            "-ss", str(start),
            "-i", video_path,
            "-t", str(length),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k",
            clip_path,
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
        "-f", "concat",#pega todos los clips de la lista
        "-safe", "0",
        "-i", "clips.txt",
        "-c", "copy",
        output_path,
    ]
    run_command(command, work_folder)


#incrusta el .srt de captions.py en el video
def burn_captions(video_path, srt_name, output_path, work_folder):
    #ruta relativa del srt para evitar problemas con rutas de windows en el filtro
    video_filter = "subtitles=" + srt_name + ":force_style='" + CAPTION_STYLE + "'"
    command = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-vf", video_filter,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k",
        output_path,
    ]
    run_command(command, work_folder)


def read_arguments():
    parser = argparse.ArgumentParser(description="Editor simple: recorte de silencios y subtitulos")
    parser.add_argument("input", help="video de entrada")
    parser.add_argument("output", help="video de salida")
    parser.add_argument("--cut-silences", action="store_true", help="eliminar silencios")
    parser.add_argument("--caption", action="store_true", help="agregar subtitulos automaticos (Whisper)")
    return parser.parse_args()


def main():
    arguments = read_arguments()
    input_path = os.path.abspath(arguments.input)
    output_path = os.path.abspath(arguments.output)

    work_folder = tempfile.mkdtemp()

    try:
        current_path = input_path

        if arguments.cut_silences:
            show_status("Detectando silencios...")
            segments = silences.get_speech_segments(input_path)

            if len(segments) == 0:
                show_status("No se detecto voz, se omite el recorte")
            else:
                #si luego hay subtitulos, el recorte es intermedio
                if arguments.caption:
                    cut_path = os.path.join(work_folder, "sin_silencios.mp4")
                else:
                    cut_path = output_path
                cut_silences(input_path, segments, cut_path, work_folder)
                current_path = cut_path

        if arguments.caption:
            #los subtitulos se generan sobre el video ya recortado
            srt_name = "captions.srt"
            srt_path = os.path.join(work_folder, srt_name)
            caption_count = captions.create_srt(current_path, srt_path, show_status=show_status)

            if caption_count == 0:
                show_status("No se detecto voz, se omiten los subtitulos")
            else:
                show_status("Incrustando " + str(caption_count) + " subtitulos...")
                burn_captions(current_path, srt_name, output_path, work_folder)
                current_path = output_path

        if current_path != output_path:
            shutil.copyfile(current_path, output_path)

        show_status("Listo")
    finally:
        shutil.rmtree(work_folder, ignore_errors=True)


if __name__ == "__main__":
    main()
