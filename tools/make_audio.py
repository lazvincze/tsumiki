#!/usr/bin/env python3
"""Create missing audio clips in media/ and remove clips that are no longer used.

Usage: .venv/bin/python tools/make_audio.py [--check]

The voices sometimes mumble a short word, and every take is a little different.
So speech recognition listens to each take, and unclear ones are recorded again.
With --check, existing clips are checked too, and unclear ones replaced.

Needs a running AivisSpeech Engine; see "Audio" in README.md.
"""

import ctypes
import importlib.util
import io
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

import fugashi
import numpy as np
import soundfile
import soxr

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from audio import PREFIX, SPEAKERS, VOICES, clip_name, voice_for  # noqa: E402
from build import READING, check_format, load_cards, plain  # noqa: E402
from check import tokenizer  # noqa: E402

ENGINE = "http://127.0.0.1:10101"
MODEL_URL = "https://api.aivis-project.com/v1/aivm-models/{}/download?model_type=AIVMX"
MEDIA = ROOT / "media"
# Text (as a pattern) that the engine shortens until it sounds like another word, such as うん for ううん.
# あけまして is here because the engine only stresses it correctly in kanji.
LONGER = {"ううん": "うううん", "うーん": "うーーん", "いいえ(?![ぁ-ん])": "いいいえ", "姪が": "めえいが",
          "^例$": "れええい", "^格好$": "かっこうう", "^食う$": "くうう", "^マナー$": "マナーー",
          "^えー$": "えーーー", "^えー、": "えーーーー、", "^ふーん$": "ふーーーん", "^ふーん、": "ふーーーん、",
          "^有名$": "ゆうめえい", "^苦労$": "くろおう", "^多い$": "おおおい", "^場合$": "ばあああい", "^丁寧$": "てえいねい",
          "^封筒$": "ふうとおう", "^会場$": "かいじょおう", "^両替$": "りょおうがえ", "^姪$": "めえい", "^吸う$": "すうう",
          "^スキー$": "スキーー", "^サッカー$": "サッカーー", "^ラッキー$": "ラッキーー", "^バー$": "バーー", "^一生$": "いっしょうう",
          "あけまして": "明けまして"}
LOUDNESS = 0.1  # same average level for every clip
# How speech recognition listens: speed, and samples of silence before and after the clip. A flaw that it guesses
# correctly at one speed, such as わ-r-いなか for は田舎, often shows at another one.
CONDITIONS = ((1, 8000, 8000), (1, 4000, 2400), (1, 2400, 8000), (0.88, 4000, 2400), (0.88, 2400, 8000),
              (1.14, 4000, 2400), (1.14, 2400, 8000))
VOWELS = {kana: vowel for vowel, row in {
    "ア": "アカサタナハマヤラワガザダバパャァ", "イ": "イキシチニヒミリギジヂビピィ",
    "ウ": "ウクスツヌフムユルグズヅブプュゥヴ", "エ": "エケセテネヘメレゲゼデベペェ",
    "オ": "オコソトノホモヨロヲゴゾドボポョォ",
}.items() for kana in row}


def request(path, body=None, headers=None, **query):
    url = f"{ENGINE}{path}?{urllib.parse.urlencode(query)}"
    with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=headers or {}), timeout=300) as response:
        return response.read()


def post_json(path, body=None, **query):
    data = b"" if body is None else json.dumps(body).encode()
    return request(path, data, {"Content-Type": "application/json"}, **query)


def install_missing_voices():
    installed = {style["id"] for speaker in json.loads(request("/speakers")) for style in speaker["styles"]}
    for voice in (*VOICES.values(), *SPEAKERS.values()):
        if voice["style_id"] not in installed:
            print(f"Installing voice {voice['name']} ...")
            boundary = uuid.uuid4().hex
            form = (f'--{boundary}\r\nContent-Disposition: form-data; name="url"\r\n\r\n'
                    f'{MODEL_URL.format(voice["model"])}\r\n--{boundary}--\r\n').encode()
            request("/aivm_models/install", form, {"Content-Type": f"multipart/form-data; boundary={boundary}"})


def pronunciation(kana):
    """Normalise kana so that different spellings of the same sounds compare equal."""
    kana = kana.replace("Wi-Fi", "ワイファイ")
    kana = "".join(chr(ord(c) + 96) if "ぁ" <= c <= "ゖ" else c for c in kana)
    result = ""
    for c in re.sub(r"[^ァ-ヶー]", "", kana):
        before = VOWELS.get(result[-1:], "")
        if c == "ー" or (c, before) in (("ウ", "オ"), ("イ", "エ")) or (c in "ァィゥェォ" and VOWELS[c] == before):
            c = before
        result += c
    # The particles は and へ are written ハ and ヘ but pronounced ワ and エ, and 言う is pronounced ユー.
    return result.translate(str.maketrans("ヲヅヂワヘ", "オズジハエ")).replace("イウ", "ユウ")


def for_engine(text):
    """Lengthen the words that the engine would shorten."""
    for word, longer in LONGER.items():
        text = re.sub(word, longer, text)
    return text


def same_reading(one, other):
    """Return whether two readings are the same, apart from the longer vowels of for_engine."""
    one, other = (re.sub(r"([アイウエオ])\1+", r"\1", pronunciation(kana)) for kana in (one, other))
    return one == other


def query_with_right_reading(annotated, style_id):
    """Return an audio query whose reading matches the [readings] on the card, or None."""
    reading = READING.sub(r"\2", annotated)
    attempts = [annotated]
    # If the engine misreads something, spell out one word at a time in kana, then all of them.
    attempts += [annotated[:m.start()] + m[2] + annotated[m.end():] for m in READING.finditer(annotated)]
    attempts += [reading]
    for attempt in attempts:
        query = json.loads(post_json("/audio_query", text=for_engine(plain(attempt)), speaker=style_id))
        moras = "".join(mora["text"] for phrase in query["accent_phrases"] for mora in phrase["moras"])
        if same_reading(moras, reading):
            if "うううん" in query["kana"]:  # this accent makes it dip and rise again, as it should
                query["accent_phrases"][0]["accent"] = 1
            elif re.match("えーー|ふーー", query["kana"]):  # flat, unlike the falling ええ for "yes"
                query["accent_phrases"][0]["accent"] = len(query["accent_phrases"][0]["moras"])
            return query
    return None


def set_accents(phrases, notation):
    """Return the phrases regrouped as in `sentence_accent`, such as キ＼レエナ イエ＼デスネ, or None if the sounds differ."""
    moras, result = [mora for phrase in phrases for mora in phrase["moras"]], []
    for part in notation.split():
        rest, group, accent = part.replace("＼", ""), [], None
        while moras and (rest or not re.match("[ァ-ヴー]", moras[0]["text"])):  # a phrase ends with its punctuation
            mora = moras.pop(0)
            if re.match("[ァ-ヴー]", mora["text"]):
                if not rest.startswith(mora["text"]):
                    return None
                rest = rest[len(mora["text"]):]
            group.append(mora)
            if "＼" in part and "".join(m["text"] for m in group) == part.partition("＼")[0]:
                accent = len(group)
        if rest or not group:
            return None
        length = sum(bool(re.match("[ァ-ヴー]", mora["text"])) for mora in group)
        result.append({**phrases[0], "moras": group, "accent": accent or (length if length > 1 else len(group))})  # or flat
    if moras:
        return None
    result[-1]["is_interrogative"] = phrases[-1].get("is_interrogative", False)
    return result


def dictionary_accents(word):
    """Return the accents listed for a word, 0 meaning flat, or an empty set if unknown."""
    tokens = fugashi_tagger(word)
    accents = tokens[0].feature.aType if len(tokens) == 1 else None
    return {int(a) for a in accents.split(",")} if accents and accents != "*" else set()


def load_recogniser():
    """Load the speech recognition model, on the graphics card if there is one."""
    spec = importlib.util.find_spec("nvidia")
    for folder in spec.submodule_search_locations if spec else []:
        for library in sorted(Path(folder).glob("*/lib/lib*.so*")):
            try:
                ctypes.CDLL(str(library), mode=ctypes.RTLD_GLOBAL)
            except OSError:
                pass  # not needed, or needs a library that is loaded later
    import ctranslate2
    from faster_whisper import WhisperModel
    if ctranslate2.get_cuda_device_count():
        return WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")
    print("No graphics card found, checking the clips will be slow")
    return WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")


def spoken_form(text):
    """Return the pronunciation of recognised text, ignoring readings that cannot be told apart in writing."""
    with tokenizer_lock:
        kana = "".join(token.reading_form() if re.search(r"[一-鿿0-9０-９]", token.surface()) else token.surface()
                       for token in tokenizer.tokenize(text))
    return simplify(pronunciation(kana))


def respell(text):
    """Spell recognised text like the cards: 25 as 二十五, 一ヶ月 as 一か月, OK as オッケー, 百g as 百グラム."""
    def spell(match):
        number, result = int(match[0]), ""
        if number > 9999:
            return match[0]
        for value, unit in ((1000, "千"), (100, "百"), (10, "十"), (1, "")):
            digit, number = divmod(number, value)
            if digit:
                result += ("" if digit == 1 and unit else "〇一二三四五六七八九"[digit]) + unit
        return result or "ゼロ"
    for found, spelling in (("%", "パーセント"), ("％", "パーセント"), ("ヶ月", "か月"), ("OK", "オッケー")):
        text = text.replace(found, spelling)
    text = re.sub(r"(?<=[\d十百千])g", "グラム", text)
    return re.sub(r"\d+", spell, text)


def simplify(sounds):
    # 私 and 何 are written the same way however they are read, and 本当 is often heard as ほんと.
    # A small っ at the start cannot be heard.
    sounds = sounds.lstrip("ッ")
    for longer, shorter in (("わたくし", "わたし"), ("なに", "なん"), ("ほんとう", "ほんと")):
        sounds = sounds.replace(pronunciation(longer), pronunciation(shorter))
    return sounds


def is_clear(samples, rate, card, kind, conditions=CONDITIONS):
    """Return whether speech recognition hears exactly what is on the card, and what it heard."""
    reading = READING.sub(r"\2", card[kind])
    expected = {simplify(pronunciation(reading))}
    if kind == "sentence":  # a small っ before a pause cannot be heard, so 痛っ！ is written いた
        expected.add(simplify(pronunciation(re.sub(r"[っッ](?=[！？、。])", "", reading))))
        expected = {sounds.replace("ナア", "ナ") for sounds in expected}  # 〜なあ is often written 〜な
    # Listen several times, because a mumbled word can be understood by luck.
    for speed, before, after in conditions:
        audio = np.pad(soxr.resample(samples, rate * speed, 16000), (before, after)).astype("float32")
        segments, _ = recogniser.transcribe(audio, language="ja", condition_on_previous_text=False)
        heard = respell("".join(segment.text for segment in segments).strip())
        sounds = spoken_form(heard)
        if kind == "sentence":
            sounds = sounds.replace("ナア", "ナ")
        same_text = re.sub(r"\W", "", heard) == re.sub(r"\W", "", plain(card[kind]))
        if not same_text and sounds not in expected:
            return False, heard
    return True, heard


def record(query, style_id):
    samples, rate = soundfile.read(io.BytesIO(post_json("/synthesis", query, speaker=style_id)))
    if samples.ndim > 1:
        samples = samples.mean(axis=1)
    level = np.sqrt(np.mean(samples[np.abs(samples) > 0.01] ** 2))
    return np.clip(samples * LOUDNESS / level, -0.99, 0.99), rate


def make_clip(card, kind):
    """Create one clip and return a warning, or None."""
    style_id = voice_for(card, kind)["style_id"]
    annotated = re.sub(r"[{}]", "", card[kind])
    query = query_with_right_reading(annotated, style_id)
    if query is None:
        return f"{card['id']} {kind}: NOT CREATED, the engine cannot read it as written"
    warning = None
    if kind == "word":
        phrases = query["accent_phrases"]
        if isinstance(card.get("accent"), int):  # one accent for the whole word, also if the engine splits it
            phrases[:] = [{**phrases[0], "moras": [mora for phrase in phrases for mora in phrase["moras"]]}]
        length = len(phrases[0]["moras"])
        if card.get("accent") is not None:
            accents = card["accent"] if isinstance(card["accent"], list) else [card["accent"]]
            if len(accents) != len(phrases):
                warning = f"{card['id']}: {len(accents)} accents, but the engine makes {len(phrases)} parts"
            for phrase, accent in zip(phrases, accents):
                phrase["accent"] = accent or len(phrase["moras"])
        elif len(phrases) > 1:
            warning = f"{card['id']}: check the accent, the engine splits the word"
        else:
            accent = phrases[0]["accent"] % length  # flat words have the accent on the last mora
            known = dictionary_accents(plain(card["word"]))
            if known and accent not in {a % length for a in known}:
                warning = f"{card['id']}: check the accent, engine says {accent}, dictionary says {sorted(known)}"
    elif "sentence_accent" in card:
        sounds = "".join(mora["text"] for phrase in query["accent_phrases"] for mora in phrase["moras"])
        query["accent_phrases"] = set_accents(query["accent_phrases"], card["sentence_accent"])
        if query["accent_phrases"] is None:
            return f"{card['id']} sentence: NOT CREATED, sentence_accent does not have the same sounds as {sounds}"
    query["prePhonemeLength"] = query["postPhonemeLength"] = 0.1
    # The spelling changes how the engine speaks, so unclear clips are also tried in other ones and a little slower.
    written, kana = query["kana"], for_engine(READING.sub(r"\2", annotated))
    katakana = "".join(chr(ord(c) + 96) if "ぁ" <= c <= "ゖ" else c for c in kana)
    spellings = [written, kana] if kind == "sentence" else [kana, katakana]
    if len(kana.rstrip("ー")) > 1:  # the engine fails on a single sound (え, えー) with a full stop
        spellings.append(f"{written}。")
    clip, first, heard = MEDIA / clip_name(card, kind), None, []
    for query["kana"], query["speedScale"] in (
            [(written, 1)] * 3 + [(text, speed) for speed in (1, 1, 0.9) for text in spellings]):
        take = record(query, style_id)
        clear, text = is_clear(*take, card, kind)
        if clear:
            break
        first = first or take
        heard.append(text)
    else:
        take = first
        unclear = f"{card['id']} {kind} ({voice_for(card, kind)['name']}): no clear take, heard {', '.join(heard)}"
        warning = f"{warning}\n{unclear}" if warning else unclear
        if clip.exists():  # with --check: an unclear new take may be worse than the old clip
            return f"{warning}, so the old clip stays"
    soundfile.write(clip, *take, format="MP3")
    return warning


fugashi_tagger = fugashi.Tagger()
tokenizer_lock = Lock()  # clips are made in parallel, but the tokenizer only allows one call at a time
recogniser = None


def main():
    global recogniser
    cards = load_cards()
    if errors := check_format(cards):
        sys.exit("Fix the cards first:\n  " + "\n  ".join(errors))
    clips = {clip_name(card, kind): (card, kind) for card in cards for kind in ("word", "sentence")}
    todo = [clip for name, clip in clips.items() if not (MEDIA / name).exists()]
    if todo or "--check" in sys.argv:
        recogniser = load_recogniser()
    if "--check" in sys.argv:
        for name, (card, kind) in clips.items():
            if (MEDIA / name).exists():
                clear, heard = is_clear(*soundfile.read(MEDIA / name), card, kind, CONDITIONS[:2])
                if not clear:
                    print(f"{card['id']} {kind} ({voice_for(card, kind)['name']}): unclear, heard {heard}")
                    todo.append((card, kind))
    if todo:
        try:
            install_missing_voices()
        except (urllib.error.URLError, ConnectionError) as error:
            sys.exit(f"Cannot reach AivisSpeech Engine at {ENGINE}: {error}")
        with ThreadPoolExecutor(3) as pool:
            for warning in pool.map(lambda clip: make_clip(*clip), todo):
                if warning:
                    print(warning)
    unused = [path for path in MEDIA.glob(f"{PREFIX}*.mp3") if path.name not in clips]
    for path in unused:
        path.unlink()
    print(f"{len(todo)} clips recorded, {len(unused)} unused removed, "
          f"{sum((MEDIA / name).exists() for name in clips)} of {len(clips)} ready")


if __name__ == "__main__":
    main()
