# Learn Japanese with Donkey Kong Country 3

In Japan this game is スーパードンキーコング3, *Sūpā Donkī Kongu Surī*. Its script is a gift for learners. The text has no kanji at all: every
menu, level name and line of dialogue is written in kana, and the lines break where a phrase ends. Learn two sets of 46 signs and you can read
the whole story out loud.

And what a story to read. A grandfather who sounds a hundred years old. A shy bear who stutters. A shopkeeper so polite that he slips
only once. A rude bear from Osaka. In Japanese you can tell who is speaking from the last syllable of the sentence, and this course
is mostly about that syllable.

(Two pictures in the game are not part of the text: the title logo, in katakana, and the health warning at start-up, which does have real kanji.
The warning is the [last exercise](kana.md#13-the-one-page-with-kanji) of the kana chapter.)

## What this translation is like

**It is free.** The Japanese keeps the plot and the hints and rewrites the jokes. English puns are nearly all gone. In their place each character got a
voice. When you compare the two languages, expect the same *scene*, not the same *sentence*.

**It is spoken.** Particles are dropped, verbs shrink, and sounds are stretched with a wave: です becomes “でぇ～す” [#148]. The menus are the exception. They speak clean, neutral
Japanese.

**It is from its time.** Some of the slang belongs to the 1990s. We mark it where we meet it.

## Who talks how

Japanese has many words for 'I' and many sentence endings. Fiction uses them as costumes, and Japanese has a word for this: 役割語 (*yakuwarigo*), role language. Real old men do
not often say じゃ, and real shopkeepers from Osaka do not talk like Blunder. But every reader knows the costumes.

| Who | In Japanese | 'I' | Typical sound | What it signals | Copy it? |
|---|---|---|---|---|---|
| Menus | | | “しますか？” [#8] | neutral, polite | Yes |
| Bazaar | バザー | わたし | “いらっしゃいませ！” [#199] | the perfect shopkeeper | Yes, the です and ます part. The rest is for people behind a counter |
| Swanky | スワンキー | わたくし | “くださいね～。” [#82] | show host, polite and loud | Yes, minus the stretched vowels |
| Bachelor | バチェラー | ぼく | soft, plain | a nice young man in love | Yes, with friends |
| Baffle | バッフル | ボク | “みつかるよ！” [#370] | clever boy | Yes, with friends |
| Blue | ブルー | ぼく | “うれしいよ！” [#313] | shy, stammering | Yes, minus the stammer |
| Dixie, Diddy, Donkey | ディクシー... | わたし, ぼく | plain | friends talking | Yes, with friends |
| Wrinkly | リンクリー | わたくし | “かしら” [#104] | lady of the old school | Understand it. Few people speak so now |
| Bramble | ベラミー | わたし | “わ！” [#252] | refined and feminine | Understand it |
| Banana Queen | バナナクイーン | わたし | “うれしいわ。” [#415] | fairy-tale queen | Understand it |
| Cranky | クランキー | ワシ | “じゃろう” [#187] | old man, grumpy | No. Fun at parties |
| Barnacle | バーナクル | わし | “うれしいわい” [#292] | old man, gentle | No |
| Brigadier Bazooka | バズーカしょうぐん | ワシ | ～である | old soldier | No |
| Barter, Benny | バーター, ベニー | オイラ | “だぜ。” [#342] | cheerful workman | Better not |
| Björn, Boomer | ビヨーン, ブーマー | オレ | “だぜ。” [#373] | rough but harmless | オレ only among male friends |
| Brash | ブラッシュ | オレさま | “きさま” [#306] | bully | Never. きさま starts fights |
| Funky | ファンキー | ミ～ | “でぇ～す” [#148] | comic foreigner | Never. It mocks real people |
| Blunder | ブルンダー | わて | “でっか？” [#236] | Osaka merchant | Real Osaka speech is alive and loved, but this is a stage version |
| Blizzard | ブリザード | オラ | “んだな” [#335] | big, slow, from the country | No |
| KAOS | カオス | none | “やっつける！！” [#395] | robot | Only if you are one |
| The Baron | バロンクルール | オレ | “かくごしろ！” [#402] | villain | No, but practise in the mirror |

A good plan for a beginner: **understand everybody, speak like the menus and Bazaar.**

One name to watch: **Kiddy** is called ディンキー, *Dinkī*, in all the text.

## How to use this course

1. **Learn to read first.** Do [kana.md](kana.md). It teaches both sets with words from the game, and it explains how to read a text without kanji.
2. **Get the basics.** Do parts 1 to 5 of [grammar.md](grammar.md).
3. **Go on a trip.** Read a scene. Say each line aloud. Cover the translation and try again.
4. **Go back and forth.** The scenes link to the grammar, and the grammar takes its examples from the scenes.
5. **Reward yourself** with [oddities.md](oddities.md), any time. It is mostly in English.

**How quotes work.** A line from the game stands in curly quotes with its number, like “はい” [#10]. `[en#10]` is the American English
line. Translations in *italics* or 'single quotes' are ours, and closer to the Japanese than the game's own English is. We quote only small pieces. To
see a whole line in both languages, run this in the main folder of the project:

    python3 tools/learn.py show japanese 199-203
    python3 tools/learn.py find japanese いらっしゃい

The first prints strings by number, the second searches the script.

**How readings work.** We use Hepburn romaji with a line for long vowels: ō, ū, ē. A comic stretch is written with a wave: *de~su*. Lean on
the romaji for the first scene. Then stop looking at it.

**Kanji.** The game does without them, but Japan does not. In the vocabulary lists and in the dictionary you find the normal spelling too, such as 鏡 (かがみ) for the
game's カガミ. You need not learn to write it. Just say hello to it.

## Contents

| | What | Level |
|---|---|---|
| [kana.md](kana.md) | hiragana, katakana, all the little marks, and how to read without kanji | from zero |
| [grammar.md](grammar.md) | 20 points from です to the last ぜ, with exercises | beginner to intermediate |
| [1. Places and menus](scenes/01-places-and-menus.md) | save, delete, map, level names | from zero |
| [2. Wrinkly and Cranky](scenes/02-wrinkly-and-cranky.md) | the old couple | intermediate |
| [3. Funky](scenes/03-funky.md) | how to undo a caricature | beginner words, wild spelling |
| [4. Swanky](scenes/04-swanky.md) | showman's politeness | beginner |
| [5. Bazaar](scenes/05-bazaar.md) | shopping, the most useful chapter | beginner |
| [6. Bachelor and Bramble](scenes/06-bachelor-and-bramble.md) | dates and flowers | beginner to intermediate |
| [7. Barter, Benny and Björn](scenes/07-barter-benny-bjorn.md) | cheerful rough speech | intermediate |
| [8. Brash and Boomer](scenes/08-brash-and-boomer.md) | unfriendly rough speech | intermediate |
| [9. Blunder](scenes/09-blunder.md) | Osaka Japanese, with a converter | intermediate |
| [10. Barnacle, Blizzard and Blue](scenes/10-barnacle-blizzard-blue.md) | three gentle souls | beginner to intermediate |
| [11. The Brigadier and Baffle](scenes/11-brigadier-and-baffle.md) | military speech and a code to break | intermediate |
| [12. Villains, heroes and a queen](scenes/12-villains-and-queen.md) | the end of the story | intermediate |
| [dictionary.md](dictionary.md) | 545 words by theme, with kanji, reading and where to find them | for looking things up |
| [oddities.md](oddities.md) | slips, puzzles, lost jokes and new ones | for fun |

If you have never read a word of Japanese, take this route: kana, scene 1, grammar 1 to 5, scene 5, scene 4, scene 10, then the rest in any order.

## The first ten lines you'll meet

Five short rules for saying them. Every kana gets one beat of the same length. ん is a beat of its own. A small っ is one beat of silence before the next sound. The *u* in です
and ます is nearly silent: *des*, *mas*. は as a particle is said *wa*, を is said *o*.

| Line | Say it | Meaning | Tip |
|---|---|---|---|
| “ゲームをセーブしますか？” [#8] | *Gēmu o sēbu shimasu ka?* | Will you save the game? | か makes the question |
| “はい” [#10] | *hai* | yes | two beats: ha-i |
| “いいえ” [#11] | *iie* | no | three beats: i-i-e |
| “セーブかんりょう！” [#13] | *Sēbu kanryō!* | Saving complete! | *ryo* is one beat, then hold it |
| “いらっしゃいませ！” [#199] | *Irasshaimase!* | Welcome! | wait on the ss. You will hear it in every shop in Japan |
| “うん、ほしい！” [#202] | *Un, hoshii!* | Yeah, I want it! | your own answer. *shii* is long |
| “やっぱり、いらない。” [#203] | *Yappari, iranai.* | On second thought, I don't need it. | やっぱり is a word you will use every day |
| “きにしないで” [#82] | *Ki ni shinaide* | Never mind | *shinai* sounds like *sh'nai* |
| “がんばるのじゃ！” [#178] | *Ganbaru no ja!* | Do your best, I say! | Cranky. Everyone else says がんばって！ |
| “またな！” [#347] | *Mata na!* | See you! | say またね, *mata ne*, if you are not a chairlift bear |

Now open [kana.md](kana.md). がんばって！
