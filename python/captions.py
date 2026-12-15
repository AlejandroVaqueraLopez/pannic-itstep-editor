import sys

DEFAULT_MODEL = "base"
MAX_WORDS_PER_CAPTION = 4
MAX_SECONDS_PER_CAPTION = 2.5
PAUSE_SECONDS = 0.6
HARD_STOPS = ".?!"
SOFT_STOPS = ",;"


def load_model(model_name):
    try:
        import whisper
    except ImportError:
        sys.stderr.write("pip install openai-whisper\n")
        sys.exit(1)
    return whisper.load_model(model_name)


def uses_gpu():
    try:
        import torch
        return torch.cuda.is_available()
    except ImportError:
        return False


def get_words(result):
    words = []
    for segment in result["segments"]:
        for word in segment.get("words", []):#{"palabra", "valor"}
            text = word["word"].strip()#trim
            if text != "":
                words.append([word["start"], word["end"], text])
    return words


def close_caption(words):
    texts = []
    for word in words:
        texts.append(word[2])
    return [words[0][0], words[-1][1], " ".join(texts)]


def group_words(words):
    captions = []
    current = []

    for word in words:
        if len(current) > 0:
            too_many_words = len(current) >= MAX_WORDS_PER_CAPTION
            too_long = word[1] - current[0][0] > MAX_SECONDS_PER_CAPTION
            long_pause = word[0] - current[-1][1] > PAUSE_SECONDS

            if too_many_words or too_long or long_pause:
                captions.append(close_caption(current))
                current = []

        current.append(word)

        last_character = word[2][-1]
        if last_character in HARD_STOPS or (last_character in SOFT_STOPS and len(current) >= 3):
            captions.append(close_caption(current))
            current = []

    if len(current) > 0:
        captions.append(close_caption(current))

    return captions


def build_captions(result):
    words = get_words(result)

    if len(words) > 0:
        captions = group_words(words)
    else:
        captions = []
        for segment in result["segments"]:
            text = segment["text"].strip()
            if text != "":
                captions.append([segment["start"], segment["end"], text])

    #subtitulos encimados
    for index in range(len(captions) - 1):
        if captions[index][1] > captions[index + 1][0]:
            captions[index][1] = captions[index + 1][0]

    return captions


def format_time(seconds):
    total_milliseconds = int(round(seconds * 1000))
    hours = total_milliseconds // 3600000
    minutes = (total_milliseconds % 3600000) // 60000
    secs = (total_milliseconds % 60000) // 1000
    milliseconds = total_milliseconds % 1000
    return "%02d:%02d:%02d,%03d" % (hours, minutes, secs, milliseconds)#formato .srt


def write_srt(captions, srt_path):
    with open(srt_path, "w", encoding="utf-8") as srt_file:
        for index in range(len(captions)):
            caption = captions[index]
            srt_file.write(str(index + 1) + "\n")
            srt_file.write(format_time(caption[0]) + " --> " + format_time(caption[1]) + "\n")
            srt_file.write(caption[2] + "\n\n")


def create_srt(video_path, srt_path, model_name=DEFAULT_MODEL, language=None, show_status=print):
    show_status("Cargando modelo Whisper (" + model_name + ")...")
    model = load_model(model_name)

    show_status("Transcribiendo...")
    result = model.transcribe(
        video_path,
        language=language,
        word_timestamps=True,
        fp16=uses_gpu()
    )

    captions = build_captions(result)
    if len(captions) == 0:
        return 0

    write_srt(captions, srt_path)
    return len(captions)
