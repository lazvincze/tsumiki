# Tsumiki: Japanese Conversation Vocabulary

An Anki deck of about 2,700 words that are regularly used in everyday Japanese
conversation, where each example sentence uses only words you have already learned.

積み木 (*tsumiki*) means "building blocks": every sentence builds on the words before it.

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/card-dark.png">
  <img src="docs/card.png" width="900" alt="The card for 遊ぶ. The Reading front shows the word and the sentence 明日、うちに遊びに来ない？. The Listening front only has two play buttons. The back of both adds the readings, the verb forms, the meaning, the translation (Do you want to come over to my place tomorrow?) and a short note.">
</picture>
</p>

**Status:** complete, with 2,754 words, two cards each, and audio for every word and
sentence.

## Download

Get the deck from [AnkiWeb](https://ankiweb.net/shared/info/906789010), or download
[tsumiki.apkg](https://github.com/lazvincze/tsumiki/releases/latest/download/tsumiki.apkg)
from GitHub (about 90 MB). Both are the same deck, but the AnkiWeb page can be unavailable for a
day after an update.

Import the file into Anki: File > Import on a computer, or open it with Anki on your phone. See
[Suggested way to study](#suggested-way-to-study) for how to start.

Importing a newer version updates your cards and keeps your review history. If a
new version adds a field to the cards, set two options in Anki's import window:
turn on "Merge note types" and set "Update notes" to "Always".

The deck description in Anki shows which version you have imported.

## How it was made

I am a software engineer learning Japanese, and I made this deck with AI for my own study. In
other decks, I often ran into sentences with several words I didn't know yet, and the difficulty
went up and down. Here, a script checks every sentence for unknown words, so there are no
exceptions.

AI wrote the meanings, the translations, the notes and most of the sentences. This is how they
were checked:

- Several AI models reviewed the cards in several rounds, one of them only for natural Japanese
  and one only for the English translations. I also checked part of the cards myself and chose
  the voices by ear. About 700 sentences were rewritten.
- The pitch accent of the words was compared with a dictionary (UniDic), and the accent of over
  300 sentences was corrected.
- Every recording was checked with speech recognition, and unclear ones were recorded again.

[Sources](#sources) lists where the words, sentences and voices come from.

## Who it is for

Learners who can read hiragana and katakana, know some basic grammar (for example, what
particles like は and の do, or how a simple sentence is built), and want to understand
everyday conversation. You do not need to know any words: the deck starts with そう and はい
and includes greetings, numbers, counters and dates. Sentence endings that set the tone,
such as よ, ね and けど, are explained on the first card that uses them. In recorded
conversations, the deck's words together with grammar, fillers and names make up about 95%
of everything said.

## How it works

- **One new word at a time.** A sentence contains its new word plus earlier ones.
- **Two ways to practice**, each in its own subdeck: *Reading* (the front shows the word and
  its sentence) and *Listening* (the front only plays their audio). See
  [Suggested way to study](#suggested-way-to-study).
- **Natural spelling.** Words appear in their most common form, in kanji or kana.
  Readings are on the back.
- **Dictionary form plus the forms you need.** Verbs show their -masu and -te
  forms on the back (入ります・入って), because the dictionary form alone does not
  always tell you how a verb conjugates. Other forms and tenses appear in the
  example sentences.
- **Audio.** The back of each card plays the word and its sentence in one of four
  voices: a young woman, a young man, a mature woman or a mature man. Four sentences that
  none of them would say, such as station announcements, have a voice of their own. All
  voices are AI-generated.

## Suggested way to study

This plan is meant for beginners, but there are other good ways to use the deck. If you already
know some Japanese, you can start with *Listening* right away, study both subdecks from the
first day, or use the deck just to keep your vocabulary fresh. Each subdeck teaches all words on
its own, so you can also study only one of them.

1. Start with *Reading*.
2. After two to three weeks, add *Listening*. It has the same words in the same order, so you
   only hear words you have already met. It is worth adding if you want to follow
   conversations, because knowing a word on paper does not mean that you catch it by ear.

Some tips that help either way:

- Open the subdeck itself, not the main Tsumiki deck, where Anki's default settings would not
  show you any new *Listening* cards.
- Keep new cards in deck order, because the sentences build on earlier words.
- If you study both subdecks, turn on "Bury new siblings" and "Bury review siblings" in the deck
  options, so that you do not see the same word in both on one day.
- If reviews pile up, pause new cards for a while: in the options of the subdeck, set
  "New cards/day" to 0 for "This deck".

## Feedback

Found a mistake, a sentence that sounds unnatural or audio that is hard to understand? Please
[open an issue](https://github.com/lazvincze/tsumiki/issues) and name the word, so that the card
is easy to find.

## Build the deck

You only need this if you want to change the deck. It takes Python 3.12 or newer.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python build.py
```

Then import `build/tsumiki.apkg` into Anki (File > Import).

## Project layout

| Path | Purpose |
| --- | --- |
| `cards/*.yaml` | The cards, in the order they are taught |
| `deck.yaml` | Version, deck names and IDs |
| `templates/` | Card HTML and CSS (both subdecks share `back.html`) |
| `media/` | Audio clips, made by `tools/make_audio.py` |
| `docs/` | The card picture in this README |
| `build.py` | Checks the cards and writes `build/tsumiki.apkg` |
| `check.py` | Checks that sentences only use words taught so far |
| `forms.py` | Builds the verb forms shown on the back |
| `audio.py` | The voices and the names of the clips |
| `tools/candidates.py` | Suggests the next words and sentences |
| `tools/make_audio.py` | Records and checks missing audio |
| `skipped.txt` | Frequent items that are deliberately not taught |
| `AGENTS.md` | Rules and workflow for AI coding agents |

## Card format

```yaml
- id: hairu                   # unique, never changes
  word: 入[はい]る             # reading in [] right after the kanji
  type: godan                 # see below, leave out for other words
  meaning: to enter, to go in; to fit in
  sentence: どうやって{入[はい]った}んですか？   # {} marks the word being taught
  translation: How did you get in?
  source: tatoeba:12760031    # only if taken from or based on a Tatoeba sentence
  voice: female               # or male, mature-female, mature-male
  speaker: child              # optional: special voice for the sentence, see audio.py
  note: Optional, about the word. Shown under its meaning.
  sentence_note: Optional, about the sentence. Shown under its translation.
  allow_unknown: [魚]          # optional: words used before they are taught
  accent: 2                   # optional: corrects the word's pitch accent (0 = flat),
                              # or a list if the word has several parts: [2, 1]
  sentence_accent: ド＼オヤッテ ハ＼イッタンデスカ  # optional: corrects the pitch of the sentence, see "Audio"
  tags: [food]                # optional: tags for the note in Anki
```

`type` controls the forms shown on the back:

| Type | Use for | Shows |
| --- | --- | --- |
| `godan` | 飲む, 入る | 飲みます・飲んで |
| `ichidan` | 食べる, 見る | 食べます・食べて |
| `irregular` | する, 来る and their compounds | 来ます・来て |
| `na` | な-adjectives, such as 大変 | 大変な |
| `suru` | nouns that become verbs, such as 電話 | 電話する |

It is required for verbs, and the build compares it with a dictionary.

The build fails if a sentence uses a word that has not been taught, unless it is
listed in `allow_unknown`. Particles, verb endings, names and exclamations such as
あ and え are treated as known. A number with a counter (三時) is known once the
number (三) and any card with that counter (何時) have been taught. Irregular ones
such as 一人, 一つ and 二日 need a card of their own.

To find the next words, run `.venv/bin/python tools/candidates.py`. The first run
downloads about 110 MB of source data into `data/`, which is not committed.

## Audio

You only need this to record new clips; the finished ones are in `media/`. The
voices run in [AivisSpeech Engine](https://github.com/Aivis-Project/AivisSpeech-Engine),
here in a container (use `docker` or `podman`). Set it up once:

```bash
.venv/bin/python -m pip install -r requirements-audio.txt
IMAGE=ghcr.io/aivis-project/aivisspeech-engine:cpu-latest
FOLDER=/home/user/.local/share/AivisSpeech-Engine-Dev
docker run --rm --entrypoint sh -v tsumiki-aivis:/data $IMAGE -c 'chown -R user:user /data'
docker run -d --name tsumiki-aivis -p 127.0.0.1:10101:10101 -v tsumiki-aivis:$FOLDER $IMAGE
```

After that:

```bash
docker start tsumiki-aivis                # wait until it has loaded, about a minute
.venv/bin/python tools/make_audio.py      # record missing clips, delete unused ones
.venv/bin/python build.py
docker stop tsumiki-aivis
```

With an Nvidia graphics card, the engine is about six times faster: use the image
`nvidia-latest` and give the container access to the card (`--gpus all`, or on WSL
without the Nvidia toolkit `--device /dev/dxg -v /usr/lib/wsl:/usr/lib/wsl:ro
-e LD_LIBRARY_PATH=/usr/lib/wsl/lib`). The first clip then takes a few minutes.

The first run downloads the voices and a speech recognition model (1.6 GB).
The tool checks that:

- the engine reads each text exactly as the card's readings say,
- each word has the pitch accent given in the UniDic dictionary. It cannot check words that
  are not listed there, such as お金 and most set phrases,
- speech recognition understands each clip every time, also when it is played a little
  slower and faster. If not, the clip is recorded again, up to 12 times, also from the
  kana spelling and a little slower.

The accent of sentences is not checked, and the engine sometimes gets it wrong (お母さん,
食べたい, もう一つ). Correct it with `sentence_accent`: the whole sentence as it sounds, in
katakana with long vowels written out (センセエ), `＼` where the pitch drops, and a space
between phrases. Each phrase has one drop, or none if it is flat.

The tool prints a warning for anything it could not solve. Add `--check` to listen to the
existing clips again as well, only at normal speed. It replaces an unclear one if a new
recording is clear. The checks are fast with an Nvidia graphics card
and slow without one.

## Sources

- **Word choice:** based on the frequency list of the *Corpus of Everyday
  Japanese Conversation* (『日本語日常会話コーパス』短単位語彙表 ver.2022.09,
  NINJAL). It is free for research and education, but the list itself may not be
  redistributed, so it is not included here. Commercial use needs NINJAL's
  permission. Reference: Koiso et al., "Design and Evaluation of the Corpus of
  Everyday Japanese Conversation", LREC 2022, pp. 5587-5594.
- **Spelling choice:** [TUBELEX](https://github.com/adno/tubelex) (BSD-3-Clause).
- **Sentences:** [Tatoeba](https://tatoeba.org) ([CC BY 2.0
  FR](https://creativecommons.org/licenses/by/2.0/fr/)) for about one in six.
  About half of these were adapted, mostly to sound more like casual conversation or to
  fit the words taught so far. Their numbers are in the card files (`source`). All other
  sentences, and the adaptations, are AI-written.
- **Meanings and notes:** AI-written for this deck.
- **Audio:** made with AivisSpeech. The young voices are
  [まお](https://hub.aivis-project.com/aivm-models/a59cb814-0083-4369-8542-f51a29e72af7)
  and [にせ](https://hub.aivis-project.com/aivm-models/6d11c6c2-f4a4-4435-887e-23dd60f8b8dd),
  the mature ones
  [AI声優-金苗](https://hub.aivis-project.com/aivm-models/1a322ad9-6b7e-4a6d-8d0b-c4cd264538dc)
  and [AI声優-銀芽](https://hub.aivis-project.com/aivm-models/052bb693-112b-45be-b498-8e05aa9d6e5e).
  Four sentences use
  [コハク](https://hub.aivis-project.com/aivm-models/22e8ed77-94fe-4ef2-871f-a86f94e9a579),
  [阿井田 茂](https://hub.aivis-project.com/aivm-models/47e53151-a378-46f3-abee-ce13aa07feb1) or
  [morioki](https://hub.aivis-project.com/aivm-models/baaae3c0-7b22-4605-8ba5-80c959b41a48).
  金苗 and 銀芽 have their [own terms](https://aiseiyou.com/), all others are under the Aivis
  Common Model License (ACML) 1.0.

## License

- **Code** (everything except `cards/` and `media/`): [MIT](LICENSE).
- **Cards** (`cards/`): [CC BY 4.0](cards/LICENSE). Credit "Tsumiki" with a link to this
  repository. Sentences with a `source` come from Tatoeba, so credit Tatoeba as well.
- **Audio** (`media/`): you may use the clips for anything that the terms of the voices
  allow, also commercially.
  - Cards with `voice: mature-female` or `mature-male`: the [terms of AI声優](https://aiseiyou.com/)
    ask for the credit "AI声優-金苗" or "AI声優-銀芽". They forbid, among other things, use in
    works for adults only or for extreme political or religious messages.
  - All other clips need no credit. The [ACML](https://github.com/Aivis-Project/ACML) forbids,
    among other things, using them to deceive or attack people, for political or religious
    campaigns, or in a way that looks official.
