"""Voices and clip names, shared by build.py and tools/make_audio.py."""

import hashlib
import re

# AivisSpeech voices: a young and a mature pair. The IDs come from https://hub.aivis-project.com.
VOICES = {
    "female": {"name": "まお", "model": "a59cb814-0083-4369-8542-f51a29e72af7", "style_id": 888753760},
    "male": {"name": "にせ", "model": "6d11c6c2-f4a4-4435-887e-23dd60f8b8dd", "style_id": 1937616896},
    "mature-female": {"name": "金苗", "model": "1a322ad9-6b7e-4a6d-8d0b-c4cd264538dc", "style_id": 1238228481},
    "mature-male": {"name": "銀芽", "model": "052bb693-112b-45be-b498-8e05aa9d6e5e", "style_id": 38453059},
}
# Special speakers for the few sentences that none of the four voices fits. A card names one in its `speaker` key.
SPEAKERS = {
    "child": {"name": "コハク", "model": "22e8ed77-94fe-4ef2-871f-a86f94e9a579", "style_id": 1878365376},
    "male-announcer": {"name": "阿井田 茂", "model": "47e53151-a378-46f3-abee-ce13aa07feb1", "style_id": 1310138976},
    "female-announcer": {"name": "morioki", "model": "baaae3c0-7b22-4605-8ba5-80c959b41a48", "style_id": 497929760},
}
PREFIX = "tsumiki_"
# Wording that clearly belongs to one kind of speaker.
ONLY_MALE = re.compile(r"俺|僕|(?<!どう)[ぞぜ][。！!？?]*$")
ONLY_FEMALE = re.compile(r"あたし|わよ|かしら")


def voice_for(card, kind):
    """Return the voice of a clip. Only sentences can have a special speaker, never the word itself."""
    return SPEAKERS[card["speaker"]] if kind == "sentence" and "speaker" in card else VOICES[card["voice"]]


def clip_name(card, kind):
    """Return the file name of a clip; kind is "word" or "sentence".

    The name contains a fingerprint of everything that affects the sound, so a
    changed card gets a new name and never plays outdated audio.
    """
    text = re.sub(r"[{}]", "", card[kind])
    accent = card.get("accent" if kind == "word" else "sentence_accent")
    key = f"{voice_for(card, kind)['style_id']}|{text}|{accent}"
    return f"{PREFIX}{card['id']}_{kind}_{hashlib.sha256(key.encode()).hexdigest()[:8]}.mp3"


def check_voice(card, sentence):
    """Return an error message if the voice is missing or clearly wrong, else None."""
    voice = card.get("voice")
    if voice not in VOICES:
        return f"voice must be one of {', '.join(VOICES)}"
    if "speaker" in card and card["speaker"] not in SPEAKERS:
        return f"speaker must be one of {', '.join(SPEAKERS)}"
    female = voice.endswith("female")
    if female and ONLY_MALE.search(sentence):
        return "the sentence sounds male, but the voice is female"
    if not female and ONLY_FEMALE.search(sentence):
        return "the sentence sounds female, but the voice is male"
    return None
