"""Check the deck's main rule: a sentence only uses its own word and earlier ones."""

import re

from sudachipy import Dictionary, SplitMode

# Parts of speech that count as vocabulary. Everything else (particles, verb
# endings, prefixes, suffixes) is treated as known grammar.
VOCABULARY = {"名詞", "代名詞", "動詞", "形容詞", "形状詞", "副詞", "連体詞", "接続詞", "感動詞"}
# Basic grammar that the tokenizer takes for vocabulary: ～方がいい, ～ように, わけ, みたい,
# 食べなさい, ありがとうございます.
GRAMMAR = {"方", "様", "よう", "訳", "みたい", "為さる", "御座る"}
# Exclamations that need no card, and いえ, which the card for いいえ explains.
EXCLAMATIONS = {"あ", "あっ", "え", "えっ", "わあ", "うーん", "いえ"}
# Phrases that the tokenizer splits up, but that are taught and used as one word.
PHRASES = re.compile(
    "はじめまして|どういたしまして|よろしくお願いします|お世話になりました|お構いなく|行ってきます|行ってらっしゃい|いらっしゃいませ|お邪魔します|お願いします|お待たせ"
    "|あけましておめでとう|おかげさまで|お大事に|ごめんなさい|じゃあね|何曜日|どうも(?=[。、])"
)
# Number phrases such as 三時 are known if they have a card of their own, or if the
# number (三) and the counter (from 何時) have been taught.
NUMBER = "[一二三四五六七八九十百千万何]"
COUNTED = re.compile(f"({NUMBER}+)(か月|時|分|年|月|日|歳|人|回|度|個|枚|本|杯|階|台|匹|泊|秒|円|番)")
# These have irregular readings, so each one needs its own card.
IRREGULAR = re.compile("一番|[一二]人|.つ|[一二三四五六七八九十]日|二十日")
# Words that also count things.
COUNTING_WORDS = {"円", "番", "秒", "ページ", "時間", "週間", "年間", "キロ", "メートル", "センチ", "パーセント"}

tokenizer = Dictionary(dict="core").tokenizer()


def vocabulary(text):
    """Return the vocabulary in the text as (normalised form, dictionary form, start, end).

    The normalised form of a number phrase is "number|counter", such as "三|時".
    """
    found, previous, number = [], "", None
    phrases = [match.span() for match in PHRASES.finditer(text)]
    found += [(text[start:end], text[start:end], start, end) for start, end in phrases]
    for token in tokenizer.tokenize(text, SplitMode.B):
        pos, surface, start, end = token.part_of_speech(), token.surface(), token.begin(), token.end()
        last, previous = previous, surface
        if any(first <= start < after for first, after in phrases):
            number = None
            continue
        if number is not None and (pos[2] in ("助数詞", "助数詞可能") or surface == "人"):
            digits, _, first, _ = found[number]
            if surface == "時半":
                surface = "時"
                found.append(("半", "半", end - 1, end))
                end -= 1
            found[number] = (digits + surface, digits.rstrip("|") + surface, first, end)
            number = None
            continue
        number = None
        counted = pos[0] in ("名詞", "代名詞") and COUNTED.fullmatch(surface)
        if counted:
            found.append(("|".join(counted.groups()), surface, start, end))
        elif pos[1] == "数詞":
            number = len(found)
            found.append((surface + "|", surface, start, end))
        elif pos[0] in VOCABULARY:
            # The いる in 食べている is grammar, unlike the いる in 人がいる.
            is_helper_verb = pos[1] == "非自立可能" and pos[0] == "動詞" and last in ("て", "で")
            is_exclamation = pos[0] == "感動詞" and surface in EXCLAMATIONS
            is_grammar = token.normalized_form() in GRAMMAR
            if not (is_helper_verb or is_exclamation or is_grammar or pos[1] == "固有名詞"):
                found.append((token.normalized_form(), token.dictionary_form(), start, end))
    return sorted(found, key=lambda word: word[2])


def lemmas(text):
    return [lemma for lemma, *_ in vocabulary(text)]


def taught(word):
    """Return everything that a card for this word teaches: its lemmas, and its counter if it has one."""
    found = set(lemmas(word))
    for lemma in list(found):
        number, _, counter = lemma.partition("|")
        if counter and not IRREGULAR.fullmatch(number + counter):
            found.add("|" + counter)
        elif lemma in COUNTING_WORDS:
            found.add("|" + lemma)
    return found


def is_known(lemma, known):
    if lemma in known or "|" not in lemma:
        return lemma in known
    number, _, counter = lemma.partition("|")
    if IRREGULAR.fullmatch(number + counter):
        return False
    return (not counter or "|" + counter in known) and all(d + "|" in known for d in number if d != "何")


def check_progression(cards):
    """Return (errors, number of cards with allowed exceptions).

    `cards` is a list of dicts with id, word, sentence, target (start and end of the
    marked part of the sentence) and allow_unknown (words that a sentence may use
    before they are taught). All texts are plain, without readings.
    """
    errors, exceptions, known = [], 0, set()
    for card in cards:
        word, used = set(lemmas(card["word"])), vocabulary(card["sentence"])
        start, end = card["target"]
        marked = {(lemma, form) for lemma, form, first, last in used if first < end and last > start}
        # The tokenizer can see a word differently in a sentence, such as 側 in こっち側.
        if card["word"] in card["sentence"][start:end] or card["word"] in {form for _, form in marked}:
            word |= {lemma for lemma, _ in marked}
        elif not word <= {lemma for lemma, _ in marked}:
            errors.append(f"{card['id']}: {card['word']} is not what is marked in the sentence")
        known |= word | taught(card["word"])
        allowed = {lemma for text in card["allow_unknown"] for lemma in lemmas(text)}
        unknown = [lemma for lemma, *_ in used if not is_known(lemma, known)]
        not_allowed = [lemma.replace("|", "") for lemma in unknown if lemma not in allowed]
        if not_allowed:
            errors.append(f"{card['id']}: uses words not taught yet: {', '.join(not_allowed)}")
        exceptions += bool(unknown)
    return errors, exceptions
