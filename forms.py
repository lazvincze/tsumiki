"""Build the forms line shown on the back of a card, such as 食べます・食べて."""

from check import SplitMode, tokenizer

TYPES = ("godan", "ichidan", "irregular", "na", "suru")
GODAN = {
    "う": ("い", "って"), "く": ("き", "いて"), "ぐ": ("ぎ", "いで"),
    "す": ("し", "して"), "つ": ("ち", "って"), "ぬ": ("に", "んで"),
    "ぶ": ("び", "んで"), "む": ("み", "んで"), "る": ("り", "って"),
}
# These end in a verb but are never conjugated.
FIXED = ("こういう", "そういう", "ああいう", "どういう", "ください", "ごめんなさい", "ぶっちゃけ")
# Polite verbs with ～います instead of ～ります.
POLITE_ARU = ("くださる", "下[くだ]さる", "なさる", "いらっしゃる", "おっしゃる")


def verb_type(word):
    """Return the type of a verb according to the dictionary, or None if it is not a verb."""
    if word in FIXED:
        return None
    pos = tokenizer.tokenize(word, SplitMode.B)[-1].part_of_speech()
    if pos[0] != "動詞":
        return None
    if pos[4].startswith("五段"):
        return "godan"
    return "ichidan" if "一段" in pos[4] else "irregular"


def forms(word, kind):
    """Return the forms for a word written with [readings], as in cards/*.yaml."""
    if kind is None:
        return ""
    if kind == "na":
        return word + "な"
    if kind == "suru":
        return word + "する"
    stem, ending = word[:-1], word[-1]
    if kind == "ichidan":
        return f"{stem}ます・{stem}て"
    if kind == "irregular":
        if word.endswith("する"):
            return f"{word[:-2]}します・{word[:-2]}して"
        if word.endswith("来[く]る"):
            return f"{word[:-3]}き]ます・{word[:-3]}き]て"
        raise ValueError(f"unknown irregular verb {word}")
    masu, te = GODAN[ending]
    if word.endswith(POLITE_ARU):
        masu = "い"
    if word.endswith(("行[い]く", "いく")):
        te = "って"
    return f"{stem}{masu}ます・{stem}{te}"
