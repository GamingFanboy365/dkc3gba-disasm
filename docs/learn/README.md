# Learn a language with Donkey Kong Country 3

*Donkey Kong Country 3* (GBA) was translated into five languages, and the translators had fun with it. Swanky speaks in
rhymes (except in Spanish), Funky speaks in slang, Blue stutters, and Baffle the code-cracking bear speaks backwards. That
makes the script a good, silly textbook: short sentences, strong characters, and one English text to compare them all
with.

| Course | Text comes from | What it's good for |
|---|---|---|
| [Japanese](japanese/README.md) | Japanese ROM | reading kana (the script has no kanji at all), role language, sound words |
| [French](french/README.md) | European ROM | spoken French, contractions, *tu* and *vous* |
| [German](german/README.md) | European ROM | word order, compound words, *du* and *ihr* |
| [Spanish](spanish/README.md) | European ROM | commands, the subjunctive, idioms |
| [Italian](italian/README.md) | European ROM | polite *Lei*, pronouns, colloquial speech |

Each course has the same parts:

* `README.md`: what the translation is like, how to use the course, and a table of contents
* `grammar.md`: the grammar you need for this script, taught from lines in the game
* `scenes/`: a walk through the script, character by character, with phrases explained
* `dictionary.md`: words from the game with their meaning and where to find them
* `oddities.md`: jokes, wordplay, slang, mistakes and changes from the English

The Japanese course also has `kana.md`, on the writing system.

## Read the whole script

These guides quote short pieces only, because the script belongs to its owners. To read everything side by side with the
English, put your own ROMs in the repository root (`baserom_eu.gba`, and `baserom_jp.gba` with `baserom_us.gba` for
Japanese) and run:

```bash
python3 tools/learn.py reader all
```

It writes one file per scene to `extracted/learn/<language>/`, which git ignores. Three more commands help while you
study:

```bash
python3 tools/learn.py find german Geschenk
```

```bash
python3 tools/learn.py show french 136-140
```

```bash
python3 tools/learn.py words italian
```

`find` lists every line that contains a word, `show` prints lines by number, and `words` writes a word list with counts.

## How to read the citations

* “…” [#136] is a quote from string 136 of the language you are learning.
* “…” [en#136] is the English version of the same string.
* [...] inside a quote means that something was left out.
* `XXXXX` is where the game puts the player's name. `XX` and `YY` are numbers.

String numbers are the same in French, German, Spanish and Italian. The Japanese ROM lacks two strings about choosing a
language, so its later numbers are 2 lower.

`python3 tools/learn.py check` compares every quote and every dictionary row with the ROM.

Translations, readings and explanations are ours. Where the reason for a joke or a mistake is a guess, the text says so.
