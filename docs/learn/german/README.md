# Learn German with Donkey Kong Country 3

*Willkommen in der Nördlichen Kremisphäre!* This course uses the German script of the European GBA version as a
textbook. The translation is a lively one. It rhymes, it collects ape jokes, and it says what a German speaker would say
rather than what the English says.

It suits beginners who know a few words already, up to intermediate learners. Complete beginners can start with the ten
lines below and the dictionary.

## What this translation is like

German has three words for 'you': *du* for one person you know, *ihr* for several people you know, and *Sie* for polite
distance. In this game nobody ever uses the polite *Sie*. Bears, bosses and royalty all speak to the Kongs like friends
or like children. Dixie and Kiddy travel as a pair, so nearly everybody says *ihr*. When *du* turns up, somebody has
singled out one Kong.

| Speaker | Says to the Kongs | How they talk |
|---|---|---|
| Swanky | *ihr*, then *du* once Dixie runs alone | show host, rhymes like a fairground barker |
| Wrinkly | *du* in the first talk, *ihr* later | grandmotherly, gossipy, slightly deaf |
| Funky | *du* to 'Dixie-Baby' at first, then *ihr* | slang, *Yo*, *cool*, *locker bleiben* |
| Cranky | *ihr* | grumpy, likes grand words, complains about modern games |
| Bazaar | *ihr*, but often avoids 'you' altogether | smooth shopkeeper, longer words than his brothers |
| Barter, Bachelor, Barnacle | *ihr* | friendly, everyday German |
| Blunder, Brash | *ihr* | teasing and sarcastic |
| Bramble | *ihr* | poetic word order, invented Latin |
| Blue | *ihr* | shy, stutters |
| Bazooka | *ihr* | clipped military reports |
| Blizzard, Benny, Björn, Boomer | *ihr* | cheerful; Boomer roars |
| Baffle | *ihr* | puzzled, then backwards |
| K. Rool | *ihr* | theatrical villain |
| Banana Queen | *ihr* | solemn, until she starts insulting K. Rool |
| Dixie and Kiddy | (they say *du* to K. Rool and to the bears) | short, cheeky menu answers |
| The menus | *du*, or no 'you' at all | short commands |

## Your first ten lines

The respelling is only a rough guide for English speakers. Capitals mark the stressed syllable.

| German | Sounds roughly like | Meaning |
|---|---|---|
| “Hallo, guten Tag” [#104] | HAH-loh, GOO-ten TAHK | Hello, good day |
| “Viel Erfolg!” [#180] | feel air-FOLK | Good luck! ('much success') |
| “Keine Lust!” [#62] | KY-nuh LOOST (short, as in 'put') | Don't feel like it! |
| “Was geht, XXXXX?” [#141] | vahss GAYT | What's up? |
| “Auf los geht's los!” [#137] | owf LOHSS gayts LOHSS | On 'go', off we go! |
| “Vielen Dank” [#267] | FEE-len DAHNK | Many thanks |
| “Nie im Leben!” [#205] | nee im LAY-ben | Not on your life! |
| “Finger weg!” [#266] | FING-er VECK | Hands off! |
| “Her damit!” [#214] | hair dah-MIT | Hand it over! |
| “Auf Wiedersehen!” [#102] | owf VEE-der-zay-en | Goodbye |

### Reading German aloud

Spelling and sound match well once you know these:

* *w* is an English v, and *v* is usually an f: *Vogel* starts like 'foe'.
* *z* is always ts, also at the start of a word: *Zeit* is 'tsite'.
* *ei* sounds like 'eye', *ie* like 'ee'. Say the second letter's English name and you have it: *Zeit*, *viel*.
* *eu* and *äu* sound like 'oy': *euch*, *Häuser*.
* *b, d, g* at the end of a word harden to p, t, k: *Tag* ends in k.
* *ch* after *a, o, u, au* is the scrape in Scottish 'loch' (*Bach*). After other sounds it is softer, close to the h in
  'huge' (*ich*).
* *sch* is 'sh'. At the start of a word *sp* and *st* are 'shp' and 'sht': *Spiel* is 'shpeel'.
* *ß* is a sharp s after a long vowel or a diphthong: *Spaß*, *heiß*. After a short vowel you write *ss*: *Fass*.
* *ä* is like the e in 'bed'. For *ö* say 'ay' with rounded lips, for *ü* say 'ee' with rounded lips.

## How to use the course

1. Learn the ten lines above.
2. Read the first five sections of [grammar.md](grammar.md): 'you', nouns, verb-second, modal verbs and separable verbs.
   They unlock most of the script.
3. Pick a scene guide below and read it next to the full scene. `python3 tools/learn.py reader german` writes the whole
   script side by side with the English.
4. Look words up in [dictionary.md](dictionary.md), or search the script with
   `python3 tools/learn.py find german Vogel`. If a long word is not found, the game may have split it with a hyphen at
   the end of a line, as in “Zeit- verschwendung” [#38]. Search for one half.
5. Read [oddities.md](oddities.md) whenever you like. It is the dessert.

Suggested order of scenes, from easy to harder: 1, 4, 9, 2, 3, 6, 8, 10, 5, 7, 11.

## Contents

* [grammar.md](grammar.md): fourteen points taught from the game's lines, with exercises
* Scenes
  1. [Places, menus and messages](scenes/01-places-and-menus.md)
  2. [Swanky](scenes/02-swanky.md)
  3. [Wrinkly](scenes/03-wrinkly.md)
  4. [Funky](scenes/04-funky.md)
  5. [Cranky](scenes/05-cranky.md)
  6. [Bazaar and Barter, the traders](scenes/06-bazaar-barter.md)
  7. [Blunder and Baffle, the secret keepers](scenes/07-blunder-baffle.md)
  8. [Bachelor, Barnacle and Bramble, the bird owners](scenes/08-bachelor-barnacle-bramble.md)
  9. [Brash, Blue, Blizzard and Brigadier Bazooka](scenes/09-brash-blue-blizzard-bazooka.md)
  10. [Benny, Björn and Boomer](scenes/10-benny-bjorn-boomer.md)
  11. [KAOS, K. Rool and the Banana Queen](scenes/11-kaos-krool-queen.md)
* [dictionary.md](dictionary.md): about 400 entries by theme
* [oddities.md](oddities.md): rhymes, level-name jokes, backward text, lost and gained puns, and slips

Citations look like this: “Donner und Doria” [#159] is a quote from string 159 of the German script, and [en#159]
would be the English version of the same string. Single words and short phrases stand in *italics*, sometimes with the
string number behind them. The [main page](../README.md) explains the rest.
