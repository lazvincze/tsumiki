#!/usr/bin/env python3
"""Suggest the next words to teach, with sentences that only use known words.

Usage: .venv/bin/python tools/candidates.py [number of words, default 25]

Downloads its source data into data/ on the first run (about 110 MB).
The data is not part of the repository; see "Sources" in README.md.
"""

import bz2
import csv
import heapq
import io
import lzma
import sys
import urllib.parse
import urllib.request
import zipfile
from collections import defaultdict, deque
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from build import load_cards, plain  # noqa: E402
from check import SplitMode, is_known, lemmas, taught, tokenizer  # noqa: E402

DATA = ROOT / "data"
TATOEBA = "https://downloads.tatoeba.org/exports/per_language"
CEJC = "https://www2.ninjal.ac.jp/conversation/cejc/data/" + urllib.parse.quote(
    "CEJC短単位語彙表_語彙素のみ_語形別_ver202209.zip")
SOURCES = {
    "jpn_sentences_detailed.tsv.bz2": f"{TATOEBA}/jpn/jpn_sentences_detailed.tsv.bz2",
    "jpn-eng_links.tsv.bz2": f"{TATOEBA}/jpn/jpn-eng_links.tsv.bz2",
    "eng_sentences.tsv.bz2": f"{TATOEBA}/eng/eng_sentences.tsv.bz2",
    "tubelex-ja.tsv.xz": "https://raw.githubusercontent.com/adno/tubelex/main/results/tubelex-ja.tsv.xz",
    "cejc.zip": CEJC,
}
NOT_VOCABULARY = ("助詞", "助動詞", "記号", "補助記号", "空白", "接頭辞", "接尾辞", "感動詞", "言いよどみ")
MAX_LENGTH = 25
SHOWN = 8


def download():
    DATA.mkdir(exist_ok=True)
    for name, url in SOURCES.items():
        if (DATA / name).exists():
            continue
        print(f"Downloading {name} ...", file=sys.stderr)
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        partial = DATA / f"{name}.part"
        with urllib.request.urlopen(request, timeout=120) as response, partial.open("wb") as file:
            while chunk := response.read(1 << 20):
                file.write(chunk)
        partial.rename(DATA / name)


def rows(name):
    with bz2.open(DATA / name, "rt", encoding="utf-8") as file:
        for line in file:
            yield line.rstrip("\n").split("\t")


def to_hiragana(text):
    return "".join(chr(ord(c) - 96) if "ァ" <= c <= "ヶ" else c for c in text)


def list_lemma(row):
    """Return the word-list entry as the lemma that check.py uses, or None.

    The list writes some words in rare kanji that the tokenizer splits up, such
    as 彼の for あの, so fall back to the reading.
    """
    for text in (row["語彙素"], to_hiragana(row["語彙素読み"])):
        if len(tokenizer.tokenize(text, SplitMode.B)) == 1 and lemmas(text) and not lemmas(text)[0].endswith("|"):
            return lemmas(text)[0]
    return None


def next_words(count, known):
    """Return the most frequent conversation words that are neither taught nor skipped."""
    skipped = {line for line in (ROOT / "skipped.txt").read_text(encoding="utf-8").splitlines()
               if line and not line.startswith("#")}
    skipped |= {lemma for line in skipped for lemma in lemmas(line)}
    words, seen = [], set()
    with zipfile.ZipFile(DATA / "cejc.zip") as archive:
        name = next(n for n in archive.namelist() if n.endswith("suw_token.tsv"))
        reader = csv.DictReader(io.TextIOWrapper(archive.open(name), "utf-8-sig"), delimiter="\t")
        for rank, row in enumerate(reader, start=1):
            pos = row["品詞"]
            if not row["語彙素"] or pos.startswith(NOT_VOCABULARY) or "固有名詞" in pos or pos.startswith("名詞-数詞"):
                continue
            if row["語彙素"] in skipped:
                continue
            lemma = list_lemma(row)
            if lemma is None:
                print(f"Not recognised, check by hand: {row['語彙素']} (rank {rank})", file=sys.stderr)
                continue
            if lemma in known | skipped | seen:
                continue
            seen.add(lemma)
            words.append({"lemma": lemma, "reading": row["語彙素読み"], "rank": rank, "pos": pos})
            if len(words) == count:
                break
    return words


def analyse(sentence):
    return (*sentence, frozenset(lemmas(sentence[1])))


def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 25
    download()
    known = {lemma for card in load_cards() for lemma in taught(plain(card["word"]))}
    words = next_words(count, known)
    vocabulary = known | {word["lemma"] for word in words}

    links = defaultdict(list)
    for japanese, english in rows("jpn-eng_links.tsv.bz2"):
        links[japanese].append(english)
    # Sentences without an owner (\N) are unmaintained and less reliable.
    raw = [(r[0], r[2]) for r in rows("jpn_sentences_detailed.tsv.bz2")
           if r[0] in links and r[3] != "\\N" and len(r[2]) <= MAX_LENGTH]
    with Pool() as pool:
        analysed = pool.map(analyse, raw, 1000)
    # Numbers count as known once their digits and counter are taught, see check.py.
    sentences = [(number, text, frozenset(lemma for lemma in used if "|" not in lemma or not is_known(lemma, known)))
                 for number, text, used in analysed]
    sentences = [s for s in sentences if s[2] and s[2] <= vocabulary]
    needed = {english for s in sentences for english in links[s[0]]}
    translations = {r[0]: r[2] for r in rows("eng_sentences.tsv.bz2") if r[0] in needed}
    with lzma.open(DATA / "tubelex-ja.tsv.xz", "rt", encoding="utf-8") as file:
        spellings = dict(line.split("\t")[:2] for line in file)

    # A sentence is ready for its last untaught word once all others are known.
    by_lemma, missing = defaultdict(list), []
    for index, (_, _, used) in enumerate(sentences):
        missing.append(len(used - known))
        for lemma in used:
            by_lemma[lemma].append(index)
    order = {word["lemma"]: index for index, word in enumerate(words)}
    ready = []

    def mark_ready(index):
        if missing[index] == 1:
            lemma = next(iter(sentences[index][2] - known))
            heapq.heappush(ready, order[lemma])

    for index in range(len(sentences)):
        mark_ready(index)

    position = len(load_cards())
    remaining = deque(words)
    while remaining:
        # Take the most frequent word that already has a sentence, else the most frequent one.
        while ready and words[ready[0]]["lemma"] in known:
            heapq.heappop(ready)
        while remaining and remaining[0]["lemma"] in known:
            remaining.popleft()
        if not remaining:
            break
        word = words[heapq.heappop(ready)] if ready else remaining.popleft()
        known.add(word["lemma"])
        for index in by_lemma[word["lemma"]]:
            missing[index] -= 1
            mark_ready(index)
        found = [sentences[i] for i in by_lemma[word["lemma"]] if missing[i] == 0]
        position += 1
        counts = ", ".join(f"{form} {spellings.get(form, 0)}" for form in dict.fromkeys(
            (word["lemma"], to_hiragana(word["reading"]), word["reading"])))
        print(f"\n{position}. {word['lemma']} ({word['pos']}, list rank {word['rank']}) "
              f"spelling counts: {counts}; {len(found)} sentences")
        found.sort(key=lambda s: (-min(len(s[2]), 3), abs(len(s[1]) - 12)))
        for number, text, _ in found[:SHOWN]:
            english = [translations[e] for e in links[number] if e in translations]
            print(f"   tatoeba:{number} {text} = {' / '.join(english[:2])}")


if __name__ == "__main__":
    main()
