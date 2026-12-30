#!/usr/bin/env python3
"""Check the cards and build the Anki package."""

import re
import sys
from pathlib import Path

import genanki
import yaml

from audio import check_voice, clip_name
from check import check_progression
from forms import TYPES, forms, verb_type

ROOT = Path(__file__).resolve().parent
REQUIRED = ("id", "word", "meaning", "sentence", "translation", "voice")
OPTIONAL = ("type", "note", "speaker", "accent", "sentence_accent", "source", "allow_unknown", "tags", "sentence_note")
FIELDS = (
    "Word", "WordFurigana", "Meaning",
    "Sentence", "SentenceFurigana", "Translation",
    "Note", "WordAudio", "SentenceAudio", "Forms", "SentenceNote",
)
KANJI = r"[一-鿿々〆ヶ0-9０-９]"
READING = re.compile(rf"({KANJI}+)\[([^\]]+)\]")
TARGET = re.compile(r"\{([^{}]+)\}")
SOURCE = re.compile(r"tatoeba:\d+")


def plain(text):
    """Remove readings and the {} around the word being taught."""
    return re.sub(r"[{}]", "", READING.sub(r"\1", text))


def furigana(text):
    """Convert to Anki's furigana syntax, which needs a space before the kanji."""
    return READING.sub(r" \1[\2]", text).strip()


def highlight(text):
    return TARGET.sub(r"<b>\1</b>", text)


def unbroken(note):
    """Add an invisible joiner after 〜, so that a line does not end between it and its word."""
    return note.replace("〜", "〜\u2060")


def load_cards():
    cards = []
    for path in sorted((ROOT / "cards").glob("*.yaml")):
        cards += yaml.safe_load(path.read_text(encoding="utf-8")) or []
    return cards


def check_format(cards):
    errors, seen = [], set()
    for number, card in enumerate(cards, start=1):
        name = card.get("id") or f"card {number}"
        missing = [key for key in REQUIRED if not card.get(key)]
        errors += [f"{name}: missing {key}" for key in missing]
        errors += [f"{name}: unknown key '{key}'" for key in card.keys() - {*REQUIRED, *OPTIONAL}]
        if name in seen:
            errors.append(f"{name}: id is used more than once")
        seen.add(name)
        if missing:
            continue
        if len(TARGET.findall(card["sentence"])) != 1:
            errors.append(f"{name}: mark the word in the sentence once, like {{this}}")
        for key in ("word", "sentence"):
            if re.search(r"[一-鿿]", READING.sub("", card[key])):
                errors.append(f"{name}: kanji without a [reading] in the {key}")
        kind, expected = card.get("type"), verb_type(plain(card["word"]))
        if kind and kind not in TYPES:
            errors.append(f"{name}: type must be one of {', '.join(TYPES)}")
        elif expected and kind != expected:
            errors.append(f"{name}: type is {kind or 'missing'}, but the dictionary says {expected}")
        elif not kind and card["meaning"].startswith("to "):
            errors.append(f"{name}: type is missing, but the meaning is a verb")
        if voice_error := check_voice(card, plain(card["sentence"])):
            errors.append(f"{name}: {voice_error}")
        if "source" in card and not SOURCE.fullmatch(str(card["source"])):
            errors.append(f"{name}: source must be 'tatoeba:<number>' or left out")
    return errors


class SubdeckCard(genanki.Card):
    """A card that goes into its own subdeck instead of the note's deck."""

    def __init__(self, ord, subdeck_id):
        super().__init__(ord)
        self.subdeck_id = subdeck_id

    def write_to_db(self, cursor, timestamp, deck_id, note_id, id_gen, due=0):
        super().write_to_db(cursor, timestamp, self.subdeck_id, note_id, id_gen, due)


def main():
    config = yaml.safe_load((ROOT / "deck.yaml").read_text(encoding="utf-8"))
    cards = load_cards()

    errors, exceptions = check_format(cards), 0
    if not errors:
        errors, exceptions = check_progression([{
            "id": card["id"],
            "word": plain(card["word"]),
            "sentence": plain(card["sentence"]),
            "target": [len(plain(card["sentence"][:card["sentence"].index(c)])) for c in "{}"],
            "allow_unknown": card.get("allow_unknown") or [],
        } for card in cards])
    if errors:
        sys.exit("Build failed:\n  " + "\n  ".join(errors))

    def template(name):
        return (ROOT / "templates" / name).read_text(encoding="utf-8")

    subdecks = config["subdecks"]
    model = genanki.Model(
        config["note_type"]["id"],
        config["note_type"]["name"],
        fields=[{"name": name} for name in FIELDS],
        templates=[
            {"name": subdeck["name"], "qfmt": template(f"{kind}.html"), "afmt": template("back.html")}
            for kind, subdeck in subdecks.items()
        ],
        css=template("style.css"),
    )
    media, missing_audio = [], 0
    description = f"{config['description']}<br><br>Version {config['version']} ({config['date']})"
    deck = genanki.Deck(config["deck_id"], config["name"], description)
    for position, card in enumerate(cards, start=1):
        sentence = card["sentence"]
        values = {
            "Word": plain(card["word"]),
            "WordFurigana": furigana(card["word"]),
            "Meaning": card["meaning"],
            "Sentence": highlight(READING.sub(r"\1", sentence)),
            "SentenceFurigana": highlight(furigana(sentence)),
            "Translation": card["translation"],
            "Note": unbroken(card.get("note") or ""),
            "SentenceNote": unbroken(card.get("sentence_note") or ""),
            "Forms": furigana(forms(card["word"], card.get("type"))),
        }
        for kind, field in (("word", "WordAudio"), ("sentence", "SentenceAudio")):
            clip = ROOT / "media" / clip_name(card, kind)
            if clip.exists():
                values[field] = f"[sound:{clip.name}]"
                media.append(str(clip))
            else:
                missing_audio += 1
        note = genanki.Note(
            model=model,
            fields=[values.get(name, "") for name in FIELDS],
            tags=card.get("tags") or [],
            guid=genanki.guid_for(config["deck_id"], card["id"]),
            due=position,
        )
        note.cards = [SubdeckCard(ord, subdeck["id"]) for ord, subdeck in enumerate(subdecks.values())]
        deck.add_note(note)

    decks = [deck] + [genanki.Deck(sub["id"], f"{config['name']}::{sub['name']}") for sub in subdecks.values()]
    output = ROOT / "build" / config["output"]
    output.parent.mkdir(exist_ok=True)
    genanki.Package(decks, media_files=media).write_to_file(str(output))
    print(f"Built {output.relative_to(ROOT)}, version {config['version']}: {len(cards)} words, {len(subdecks) * len(cards)} cards")
    print(f"Sentences using only known words: {len(cards) - exceptions} of {len(cards)}")
    if missing_audio:
        print(f"WARNING: {missing_audio} audio clips are missing, run tools/make_audio.py")


if __name__ == "__main__":
    main()
