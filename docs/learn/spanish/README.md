# Learn Spanish with Donkey Kong Country 3

The Spanish script of *Donkey Kong Country 3* (GBA) is written in the Spanish of Spain, and it is chatty. The bears say
*vale*, Funky says things are *guay*, a robot talks in scraps, and a race-obsessed bear tells you that you run slower
than the bad guy's horse. It is short, spoken, funny Spanish: good material for a beginner with some patience and even
better for somebody at A2 or B1 level.

## What this translation is like

**It is Spain's Spanish.** You will meet *vosotros*, *coger*, *vale*, *gafas*, *molar* and *mogollón*. A reader from
Mexico or Argentina understands nearly all of it, but would say many things differently. The course points out where.

**It likes idioms.** Where the English has a pun that can't be kept, the Spanish often puts an idiom in its place.
Examples: chocolates that “se venden como churros” [#217], a proverb about Seville in a chairlift hut, and a very
Spanish way to say no: “Pues va a ser que no...” [#411].

**It flattens some voices.** Swanky's rhymes, Barnacle's pirate talk and Björn's odd English mostly become normal
Spanish. Funky, Brash and Baffle keep their style.

**It has real mistakes.** A few level names and song titles were translated in the wrong sense, and there are some
typos. They are fun, and they teach you something. See [oddities.md](oddities.md).

### Who says *tú*, *vosotros* and *usted*

Spanish has four words for 'you'. In Spain:

| | one person | several people |
|---|---|---|
| friendly | tú | vosotros (vosotras if all are female) |
| formal | usted | ustedes |

In Latin America *vosotros* is not used in everyday speech: *ustedes* covers both boxes on the right. Several countries,
Argentina among them, also use *vos* for *tú*.

| Character | How they address you | Example |
|---|---|---|
| Almost everybody | tú, even though two Kongs are standing there | “¿Quieres probar?” [#61] |
| Blunder | tú, while asking for a title himself | “tú llámame Sr. Blunder” [#236] |
| Wrinkly | tú, with one slip into the plural when she grumbles about young people | “os hacen falta” [#120] (*you lot need*) |
| KAOS | vosotros | “¡¡¡Debo... DESTRUIROS!!!” [#397] |
| K. Rool | starts with tú, then vosotros when he threatens both Kongs | “¡Deberíais temblar!” [#407] |
| The Banana Queen | tú to you, vosotros to her children | “¡Cantad conmigo!” [#416] |
| You, to Brigadier Bazooka | usted, because he outranks you. His hut is the only place in the game with *usted* | “No dispare, brigadier.” [#327] |

### Boy or girl?

You can play as Dixie or as Kiddy, so the text should not decide whether you are *cansado* or *cansada*. The translator
is good at dodging this. Wrinkly doesn't call you tired, she says you have a tired look: “Tienes aspecto cansado.”
[#109] The adjective belongs to *aspecto*, so it is always masculine. One bear does slip: see
[oddities.md](oddities.md#dixie-in-the-masculine).

## The first 10 lines you'll meet

Capital letters show the stressed syllable. In most of Spain *c* before *e* or *i*, and *z*, sound like the *th* in
'think'. In Latin America (and parts of southern Spain) they sound like *s*. *J*, and *g* before *e* or *i*, are a rough
*h*. *H* is silent. *V* sounds the same as *b*.

| Line | Say it | Meaning |
|---|---|---|
| “Pulsa START para continuar.” [#5] | POOL-sa start PA-ra kon-tee-NWAR | Press START to continue. |
| “¿Quieres guardar?” [#8] | KYEH-res gwar-DAR | Do you want to save? |
| “¡PREPÁRATE!” [#29] | preh-PA-ra-teh | Get ready! |
| “¡YA!” [#30] | ya | Go! (literally 'now!') |
| “¡Toma, un pájaro plátano!” [#90] | TO-ma, oon PA-ha-ro PLA-ta-no | Here, a Banana Bird! |
| “Lo siento, te faltan monedas” [#81] | lo SYEN-to, teh FAL-tan mo-NEH-das | Sorry, you're short of coins |
| “¡Buena suerte!” [#180] | BWEH-na SWEHR-teh | Good luck! |
| “¡Vuelve a intentarlo!” [#99] | BWEL-beh a een-ten-TAR-lo | Try again! |
| “Hasta luego.” [#161] | AS-ta LWEH-go | See you later. |
| “Choca esos cinco.” [#165] | CHO-ka EH-sos THEEN-ko | High five. (literally 'bump those five') |

Two rules give you the stress of any Spanish word. If it ends in a vowel, *n* or *s*, stress the second-last syllable:
*moNEdas*. If it ends in another consonant, stress the last: *guarDAR*. Every exception gets a written accent: *PÁjaro*,
*boTÓN*.

## How to use the course

1. Learn the ten lines above.
2. Read parts 1 to 5 of [grammar.md](grammar.md): punctuation, gender, commands, *ser* and *estar*.
3. Play a stretch of the game in Spanish (European cartridge, Options > *Idioma*) or open the side-by-side script. Build
   it with `python3 tools/learn.py reader spanish`; see [the main page](../README.md).
4. Read the scene file for the characters you have just met.
5. Look words up in [dictionary.md](dictionary.md). Each row tells you where the word occurs.
6. Come back to the grammar for the subjunctive. The script is full of it, so you will want it soon.
7. Read [oddities.md](oddities.md) whenever you need a reward.

`python3 tools/learn.py find spanish vuelve` lists every line with a word in it. That is the best way to see a word at
work.

## Contents

* [grammar.md](grammar.md): 17 short topics from easy to hard, with exercises
* [dictionary.md](dictionary.md): words by theme, with false friends and Spain/Latin America differences
* [oddities.md](oddities.md): jokes, slang, mistranslations, typos, and Baffle's backward lines decoded

Suggested reading order for the scenes, easiest first:

| Scene file | Who | Level | Good for |
|---|---|---|---|
| [02 Menus](scenes/02-menus.md) | the game itself | beginner | *pulsa*, *elige*, *¿seguro que...?* |
| [01 Places](scenes/01-places.md) | levels and songs | beginner | nouns, *de*, colours, K spelling |
| [03 Swanky](scenes/03-swanky.md) | Swanky Kong | beginner | money, luck, *ganar* |
| [07 The traders](scenes/07-bazaar-and-barter.md) | Bazaar, Barter | beginner to A2 | shopping, prices, sales talk |
| [10 Mountain and beach bears](scenes/10-blue-blizzard-bazooka-benny-bjorn.md) | Blue, Blizzard, Bazooka, Benny, Björn | A2 | small talk, favours |
| [08 The collectors](scenes/08-bachelor-barnacle-bramble.md) | Bachelor, Barnacle, Bramble | A2 | swapping things, pronoun pairs |
| [04 Wrinkly](scenes/04-wrinkly.md) | Wrinkly Kong | A2 | family talk, past tenses |
| [05 Funky](scenes/05-funky.md) | Funky Kong | A2 to B1 | slang, plans, *para que* |
| [06 Cranky](scenes/06-cranky.md) | Cranky Kong | B1 | complaining, *ya no* |
| [09 The show-offs](scenes/09-blunder-brash-boomer.md) | Blunder, Brash, Boomer | B1 | insults, idioms, conditionals |
| [11 Baffle](scenes/11-baffle.md) | Baffle | B1 | backward Spanish |
| [12 Villains and the Queen](scenes/12-kaos-krool-queen.md) | KAOS, K. Rool, Donkey, the Banana Queen | B1 | *vosotros*, threats |

Quotes work as described on [the main page](../README.md#how-to-read-the-citations): curly double quotes with a number
are the game's text. *Italics* and 'single quotes' are our own examples and translations.
