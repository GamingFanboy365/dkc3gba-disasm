# Game facts (source material for the wiki articles)

Plain facts about *Donkey Kong Country 3* (GBA) gathered for the planned MediaWiki articles, written in our own words.
Technical findings live in `notes.md`. Anything verified in the ROMs is marked **[ROM]**.

## Release

* Developer Rare, publisher Nintendo. 2005 remake of the 1996 SNES game *Dixie Kong's Double Trouble!*.
* Released 3 Nov 2005 (North America), 4 Nov 2005 (Europe), 7 Nov 2005 (Australia), 1 Dec 2005 (Japan).
  The Japanese title is *Super Donkey Kong 3* (スーパードンキーコング3).
* Serials AGB-BDQE-USA, AGB-BDQP-EUR, AGB-BDQJ-JPN, AGB-BDQU-AUS. Internal title `RAREDKC3` [ROM].
* 1-2 players. 4 Kbit EEPROM saves: 3 slots x 120 bytes plus 136 bytes of shared data [ROM, debug log].
* Languages: EU English/French/German/Spanish/Italian; US English; JP Japanese.
* Ratings: ESRB E, PEGI 3+, CERO All ages, USK All ages, ACB G.
* New soundtrack by David Wise (the SNES score was mostly Eveline Novakovic/Fischer's). An option to also include the
  original SNES score was reportedly dropped for time and space.
* Reviews: IGN 7.5/10, Eurogamer 7/10, GameSpot 7.8/10; Metacritic 77.
* Promotion: Nintendo of America's "Where's DK?" web search event ran from 31 Oct to 21 Nov 2005. Each find gave a
  dollar to a primate sanctuary, up to $10,000. A Flash game, "Barrel-Blastapalooza", ran on the official site; both
  sites are gone.
* A prototype dated 6 May 2005 (cartridge "v0.6", around E3 2005) has been released publicly [ROM: our A5NE dump].

## Story (summary)

* After the second game, Donkey Kong and Diddy leave a note saying they have gone exploring, and don't come back.
* On the third day Dixie swims across to the Northern Kremisphere. Wrinkly asks her to look out for Banana Birds.
  At Funky's she finds her toddler cousin Kiddy chewing a spare tyre, and he joins her.
* In the Northern Kremisphere they meet the Brothers Bear and uncover KAOS, a robot that is really piloted by
  Baron K. Roolenstein (K. Rool).
* Dixie and Kiddy free DK and Diddy and defeat K. Roolenstein twice: at Kastle Kaos and, in the lost world Krematoa,
  aboard the Knautilus.
* Collecting all Banana Birds frees the Banana Queen. After the Knautilus the Baron escapes. In the ending the Banana
  Queen drops a huge eggshell on him. The manual tells more of the story than the game does.
* The remake has no story intro. Its boot sequence shows the Knautilus charging the Nintendo and Rare logos,
  seen through a diving mask [ROM: "Diddymask Frontend"].

## Playable and supporting characters

* **Dixie Kong**: lead character; hair-spin glide.
* **Kiddy Kong**: Dixie's toddler cousin; heavier and stronger; can throw Dixie upwards.
* **Funky Kong**: Funky's Rentals (vehicles) and four minigames ("Destroy", "Disarm", "Protect", "Race").
* **Cranky Kong**: runs Cranky's Dojo (new in the remake), which replaces the SNES Wrinkly save caves.
* **Wrinkly Kong**: Wrinkly's Retreat (new), where rescued Banana Birds are kept.
* **Swanky Kong**: Swanky's Dash (new), a running minigame for Dixie only.
* **Donkey Kong, Diddy Kong**: captured; used as KAOS's power source.
* **Candy, Chunky, Lanky, Tiny Kong**: cameo in Funky's "Protect" challenge.
* **Banana Queen**: mother of the Banana Birds, sealed in the clouds.

## Animal friends

| name | role | first / last level |
|------|------|--------------------|
| Ellie | elephant (replaces Rambi); picks up barrels, sprays water, scared of Sneeks | Lakeside Limbo / Stampede Sprint |
| Enguarde | swordfish, with supercharge | Tidal Trouble / Poisonous Pipeline |
| Squawks | parrot; carries the Kongs and spits eggs | Springin' Spiders / Swoopy Salvo |
| Quawks | purple parrot; carries barrels, no eggs | Low-G Labyrinth / Buzzer Barrage |
| Squitter | spider; web shots and web platforms | Fire-Ball Frenzy / Tyrant Twin Tussle |
| Parry | "parallel bird" that flies above the Kongs | Squeals on Wheels / Stampede Sprint |
| Nibbla | friendly Nibbla that must be fed (Fish Food Frenzy only) | Fish Food Frenzy |

## Brothers Bear (hut, role)

| bear | hut | role |
|------|-----|------|
| Bachelor (new; record name "Batchelor Bear") | Bachelor Pad, Lake Orangatanga | wants a rose and chocolates |
| Bazaar | General Store | sells shell, mirror, chocolates |
| Barnacle (moved to Pacifica) | Barnacle's Island | trades a shell for a Banana Bird |
| Barter | Swap Shop | mirror for the No.6 wrench |
| Baffle | Code Room, Kaos Kore | code puzzle (needs the mirror) |
| Bazooka | Brigadier Bazooka Bear, Mekanos | cannon "Big Bessie" (needs a bowling ball) |
| Benny / Björn | chairlifts, Razor Ridge | Björn needs the No.6 wrench |
| Blizzard | Basecamp, K3 | gives a present for Blue (now a grizzly bear) |
| Blue | Beach Hut, Cotton-Top Cove | birthday; gives a bowling ball |
| Blunder | Booth | hints about Krematoa |
| Boomer | Bomb Shelter, Krematoa | opens paths for Bonus Coins; machine needs 5 cogs |
| Bramble | Bungalow | botanist; flower and rose trade |
| Brash | Stadium (prototype: "Cabin"), Kremwood Forest | Riverside Race record |

## Bosses

| boss | level | world |
|------|-------|-------|
| Belcha | Belcha's Barn | Lake Orangatanga |
| Arich | Arich's Ambush | Kremwood Forest |
| Squirt | Squirt's Showdown | Cotton-Top Cove (as Ellie; harder in the remake) |
| KAOS | Kaos Karnage | Mekanos |
| Bleak | Bleak's House | K3 (snowball fight) |
| Kroctopus (new) | Kroctopus Krush | Razor Ridge |
| Barbos | Barbos's Barrier | Pacifica (moved from Razor Ridge; as Enguarde) |
| KAOS Mk. II + Baron K. Roolenstein | Kastle Kaos | Kaos Kore |
| Baron K. Roolenstein | Knautilus | Krematoa |

## Enemies

Reported first and last appearance (main game), plus how each one is dealt with.

| enemy | first / last level | notes |
|-------|--------------------|-------|
| Bazuka | Blazing Bazukas / Tyrant Twin Tussle | barrel-firing bazooka; Switch Barrels change what it fires; one fires straight up in Criss Kross Cliffs |
| Bazza | Bazza's Blockade / Ripcurl Reef | barracuda that swims in endless lines |
| bomb | Kroctopus Krush | dropped in the Kroctopus fight; the claws must be lured onto them |
| Booty Bird | Lakeside Limbo / Swoopy Salvo | fat bird, still or moving; drops an item when beaten; Parry can beat it by touch |
| Bounty Bass | Bazza's Blockade / Ripcurl Reef | only Enguarde can beat it; in Pacifica it also appears without Enguarde and behaves like a large Koco |
| Bristles | Springin' Spiders / Swoopy Salvo | hedgehog; beaten with a barrel or a roll from the front; while rolling only barrels hurt it |
| Buzz | Doorstop Dash / Rocket Rush | green: barrel or animal; red: only TNT or invincibility |
| Gleamin' Bream | Floodlit Fish | light-giving fish lit by Enguarde's attack |
| Karbine | Fire-Ball Frenzy | owls in the background that track the Kongs; cannot be beaten |
| killer bees | Riverside Race | red swarm; cannot be beaten |
| Klasp | Kreeping Klasps / Criss Kross Cliffs | rides along ropes |
| Knik-Knak | Tidal Trouble / Criss Kross Cliffs | beetle; red when airborne, yellow on the ground |
| Knocka | Tidal Trouble / Creepy Caverns | Kremling in a barrel; can knock the Kongs into pits |
| Kobble | Lakeside Limbo / Kreeping Klasps | basic Kremling foot soldier |
| Koco | Tidal Trouble / Poisonous Pipeline | fish; red ones swim freely, green ones swim back and forth |
| Koin | Lakeside Limbo / Rocket Rush | holds the DK Coin as a shield; beaten by a Steel Barrel bounced off a wall into its back |
| Koindozer | Koindozer Klamber | shielded chaser; raises its shield (a platform) when the Kongs are above it |
| Kopter | Buzzer Barrage / Pot Hole Panic | cannot be beaten |
| Kracka (new) | Stormy Seas | Knocka inside a TNT barrel; blows up on touch, or can be thrown |
| Kremling boaters | Funky's minigames | |
| Krimp | Skidda's Row / Tyrant Twin Tussle | dangerous from the front |
| Kroc | Krack Shot Kroc | never seen; a crosshair shows where it is aiming; cannot be beaten; shields protect the Kongs |
| Krumple | Rocket Barrel Ride / Creepy Caverns | big Kremling; needs a barrel, Kiddy's jump or an animal |
| Kuchuka | Pot Hole Panic | throws bombs; cannot be beaten |
| Kuff 'n' Klout | Stampede Sprint / Tyrant Twin Tussle | pair that leapfrogs or charges; beaten with webs or barrels |
| Lemguin | Lemguin Lunge | its beak stops rolls |
| Lurchin | Tidal Trouble / Poisonous Pipeline | spiny urchin |
| Minkey | Barrel Shield Bust-Up / Sunken Spruce | throws acorns; cannot be beaten |
| missile shell | Barbos's Barrier | lure it into the wall or into a Lurchin |
| Nibbla (enemy) | Bobbing Barrel Brawl / Lightning Lookout | cannot be beaten |
| Nid | Springin' Spiders / Barrel Shield Bust-Up | harmless spider with a plank on its back; yellow ones hop all the time, purple ones only when stood on |
| Re-Koil | Murky Mill / Criss Kross Cliffs | bounces on its tail |
| Skidda | Skidda's Row / Lemguin Lunge | slides on ice |
| Sneek | Lakeside Limbo / Stampede Sprint | rat; Ellie is afraid of it; some turn wheels that keep doors shut |
| Swoopy | Springin' Spiders / Swoopy Salvo | woodpecker that dives; can stick in a tree and act as a platform |

Projectiles: acorns, bombs, eggs, fireballs, snowballs, Barbos's stingers, venom, water jets, webs.

## Boss tactics

* **Belcha**: throw the yellow Knik-Knaks that come out of his barrels into his mouth; each burp pushes him back
  until he falls into the pit.
* **Arich**: four barrel hits to the face; he spits venom. Drops the patch (Hover Craft).
* **Squirt**: fought as Ellie, who refills from the waterfall and sprays Squirt's eyes; more attacks than on the SNES.
* **KAOS** (Kaos Karnage): flames first, then spinning blades used as platforms to reach its head; it punches; the
  head comes off and fires a laser.
* **Bleak**: snowball fight. Hit his amulet. Later his hat launches giant snowballs.
* **Kroctopus** (new): lure its claws onto the bombs; it turns redder as it takes damage.
* **Barbos**: fought as Enguarde. Spear a Lurchin into her shell, then strike the exposed body. She also fires
  missile shells and spikes.
* **KAOS Mk. II / Baron K. Roolenstein** (Kastle Kaos): KAOS has a new head with a bomb launcher, one hit per phase.
  Then the Baron flies with a jetpack and electricity; pull the ceiling lever to get a barrel and hit his jetpack.
* **Baron K. Roolenstein** (Knautilus): fireball turret, electricity and a conveyor. A Steel Barrel thrown into the
  overhead vent drops onto him.

## Animal friend details

* Ellie picks up and sucks in barrels with her trunk and sprays water. Squirt is fought with her.
* Enguarde has a charged dash. Barbos is fought with him.
* Nibbla must be kept fed with Kocos; its colour shows its mood, and unfed it turns bright red and bites.
* Parry flies above the Kongs. Touching a Booty Bird beats it; touching anything else (Buzzes especially) loses Parry.
  Bringing Parry to the No Animal Sign gives a bigger prize (for example a blue balloon or a Bonus Barrel).
* Squawks' eggs beat green Buzzes. Quawks is purple, has no eggs and carries a barrel.
* Squitter is in every factory level and all through Krack Shot Kroc.
* Animal Barrels turn the Kongs into an animal that survives two hits.

## Brothers Bear quest details

* **Bachelor** lives on the island in the middle of Lake Orangatanga. He wants a rose and a box of chocolates for a
  girlfriend, and gives the flower.
* **Bazaar** (store left of Funky's) sells the shell (5 Bear Coins), the box of chocolates (20) and the mirror (50).
* **Barnacle** (Pacifica) takes the shell and gives a Banana Bird. The shell was found on the lake bed.
* **Barter** (swap shop near K3) swaps the mirror for the No.6 wrench.
* **Baffle** (Kaos Kore code room): the mirror unscrambles a code giving a secret cave's location.
  The mirror once belonged to Cranky's great-grandfather and can be traded back.
* **Bazooka** (Mekanos) is a war veteran. With the bowling ball, his cannon Big Bessie fires the Kongs to a secret cave.
* **Benny and Björn** run the Razor Ridge chairlifts. The wrench fixes Björn's lift, which leads to a cave.
* **Blizzard** (K3) cannot go to Blue's party and sends a present instead.
* **Blue** (Cotton-Top Cove beach hut) is upset that nobody came to his birthday. He swaps the present for the
  bowling ball.
* **Blunder** (cabin west of Kremwood Forest) is optional and gives hints about Krematoa.
* **Boomer** (Krematoa) blows up the boulder in front of each level for Bonus Coins. His machine takes the 5 cogs.
* **Bramble** (botanist near Cotton-Top Cove) is upset by Mekanos's pollution. He swaps the rose for the flower and
  gives a Banana Bird once KAOS has been beaten.
* **Brash** (Kremwood Forest) holds the Riverside Race record. Beating it makes him stamp in anger, which knocks a log
  down as a bridge to a cave.

## Other Kongs' roles

* Cranky's Dojo (1 Bear Coin for the first course, 2 for the rest [ROM]): deflect curled-up Bristles to win a Banana Bird. Cranky also explains the cave
  minigame and says where to go after each boss.
* Swanky won't let Kiddy race because he is too young.
* Funky gives a Banana Bird when all of his minigames are cleared. The minigames on offer depend on the vehicles rented.
* Wrinkly's Retreat sits just before Funky's Rentals.
* Secret caves: four coloured crystals light up in a sequence; hit them in the same order to free a Banana Bird.

## Barrels

* Normal barrel, Steel Barrel (rideable; beats Koins), TNT Barrel (also breaks walls).
* DK Barrel: at least two per level, at the start and after the Star Barrel.
* Star Barrel: mid-level checkpoint. Bonus Barrel: two or three per level, none in Rocket Rush.
* Barrel Cannon, Auto-Fire Barrel, Blast Barrel, Tracker Barrel, Booster Barrel (lifted by flames).
* Boo Barrel: Creepy Caverns only; fades in and out.
* Rocket Barrel: Rocket Rush. The fuel drains faster when it scrapes walls. Fuel drums refill it; the Ignition Barrel
  launches it.
* Warp Barrels: hidden in every level of the first two worlds; most need a team throw.
* Switch Barrel: only in Blazing Bazukas, Criss Kross Cliffs and Koindozer Klamber.
* Invincibility Barrel; Animal Barrel; Barrel Shield; tumbling barrels in Barrel Drop Bounce.

## Objects and hazards

* Animal crates. No Animal Signs (end of an animal section).
* Big Bessie. Boulders (Krematoa). Molten cauldrons. Chairlifts.
* Cracked planks that only Kiddy breaks, when Dixie throws him.
* Secret-cave crystals. Currents (Ripcurl Reef). Electricity. Lightning (Lightning Lookout).
* The flame that runs along the rope in Kong-Fused Cliffs.
* The grinder in Belcha's Barn takes the lead Kong, then counts as a pit.
* Levers and handles. Kroc start and end signs. Lifts and trapdoors in mills. Metal doors.
* Mines (Funky's "Disarm"). The Ripsaw (Ripsaw Rage). Toboggans.
* Ropes: vertical and horizontal, some moving. Shields (Krack Shot Kroc).
* Spiked obstacles (Swanky's Dash). Wheels turned by Sneeks.
* Knautilus: conveyor, overhead vent and turret.
* Level flags on the map show which Kong finished a level, and whether all its secrets were found.

## Items

* Bananas (100 = life), Banana Bunches (10), Extra-Life Balloons (red 1 / green 2 / blue 3), K-O-N-G letters
  (collected in order).
* DK Coins: 46 (SNES 41), one in every non-boss level, held by a Koin. Collecting them all unlocks the Gyrocopter.
* Bonus Coins: 98, from bonus rooms and some bosses; spent at Boomer's to open Krematoa.
* Bear Coins: currency, replacing the previous game's Banana Coins. Cogs: 5 (Krematoa).
* Banana Birds: 20 (SNES 15), from caves and characters.
* Green bananas: 15 needed in a bonus room; they appear and vanish. Stars: in bonus rooms and Swanky's Dash.
* Trade items: shell, mirror, box of chocolates (new), flower ("Flupperius Petallus Pongus"), rose, No.6 wrench,
  present, bowling ball, patch (from Arich: Hover Craft), skis (after KAOS and Squirt: Turbo Ski).
* Funky's vehicles:
  * Motor Boat;
  * Hover Craft (needs the patch; crosses rocks);
  * Turbo Ski (needs the skis; climbs waterfalls);
  * Gyrocopter (needs all DK Coins; flies).

## Worlds and levels (with level type and music)

Level order, record names and music indices are in `docs/levels_*.txt` [ROM]. Track names are in `notes.md`.
Reported level type, track and bonus-room count (check against the ROM music index before quoting):

| # | level | type | track | bonus rooms |
|---|-------|------|-------|-------------|
| 1 | Lakeside Limbo | stilt | Stilt Village | 2 |
| 2 | Doorstop Dash | mill | Mill Fever | 2 |
| 3 | Tidal Trouble | stilt | Stilt Village | 2 |
| 4 | Skidda's Row | snow | Frosty Frolics | 2 |
| 5 | Murky Mill | mill | Mill Fever | 2 |
| 6 | Belcha's Barn | mill | Boss Boogie | 0 |
| 7 | Springin' Spiders | tree | Treetop Tumble | 2 |
| 8 | Riverside Race | riverbank | River Ambience / Enchanted Riverbank | 2 |
| 9 | Squeals on Wheels | mill | Mill Fever | 2 |
| 10 | Barrel Shield Bust-Up | tree | Treetop Tumble | 2 |
| 11 | Bobbing Barrel Brawl | riverbank | River Ambience / Enchanted Riverbank | 2 |
| 12 | Arich's Ambush | tree | Arich Boss | 0 |
| 13 | Bazza's Blockade | coral / cave | Water World / Cave Ambience | 2 |
| 14 | Rocket Barrel Ride | falls | Cascade Capers | 2 |
| 15 | Kreeping Klasps | stilt | Stilt Village | 2 |
| 16 | Tracker Barrel Trek | falls | Cascade Capers | 2 |
| 17 | Fish Food Frenzy | coral / cave | Water World / Cave Ambience | 2 |
| 18 | Squirt's Showdown | falls | Boss Boogie | 0 |
| 19 | Fire-Ball Frenzy | factory | Nuts and Bolts | 2 |
| 20 | Demolition Drain-Pipe | pipe | Jangle Bells | 2 |
| 21 | Ripsaw Rage | tree | Treetop Tumble | 2 |
| 22 | Blazing Bazukas | factory | Nuts and Bolts | 2 |
| 23 | Low-G Labyrinth | pipe | Pokey Pipes | 2 |
| 24 | Kaos Karnage | factory | Boss Boogie | 0 |
| 25 | Krevice Kreepers | cliff | Rockface Rumble | 2 |
| 26 | Tearaway Toboggan | snow | Jangle Bells | 2 |
| 27 | Barrel Drop Bounce | falls | Cascade Capers | 2 |
| 28 | Krack Shot Kroc | factory | Nuts and Bolts | 2 |
| 29 | Lemguin Lunge | snow | Frosty Frolics | 2 |
| 30 | Bleak's House | snow | Boss Boogie | 0 |
| 31 | Buzzer Barrage | cave | Cavern Caprice | 2 |
| 32 | Kong-Fused Cliffs | cliff | Rockface Rumble | 2 |
| 33 | Floodlit Fish | coral / cave | Water World / Cave Ambience | 2 |
| 34 | Pot Hole Panic | cave | Cavern Caprice | 2 |
| 35 | Ropey Rumpus | cliff | Rockface Rumble | 2 |
| 36 | Kroctopus Krush | falls | Arich Boss | 0 |
| 37 | Dingy Drain-Pipe | pipe | Pokey Pipes | 2 |
| 38 | Stormy Seas | stilt | Stilt Village | 2 |
| 39 | Sunken Spruce | tree | Treetop Tumble | 2 |
| 40 | Cliffside Blast | cliff | Rockface Rumble | 2 |
| 41 | Ripcurl Reef | coral / cave | Water World / Cave Ambience | 2 |
| 42 | Surf's Up | pipe | Jangle Bells | 2 |
| 43 | Barbos's Barrier | coral | Boss Boogie | 0 |
| 44 | Konveyor Rope Klash | jungle | Jungle Jitter | 2 |
| 45 | Creepy Caverns | cave | Cavern Caprice | 2 |
| 46 | Lightning Lookout | riverbank | River Ambience / Enchanted Riverbank | 2 |
| 47 | Koindozer Klamber | jungle | Jungle Jitter | 2 |
| 48 | Poisonous Pipeline | pipe | Pokey Pipes | 2 |
| 49 | Kastle Kaos | castle | Boss Boogie | 0 |
| 50 | Stampede Sprint | jungle | Banana Queen / Chase | 3 |
| 51 | Criss Kross Cliffs | cliff | Rockface Rumble | 2 |
| 52 | Tyrant Twin Tussle | cave | Cavern Caprice | 3 |
| 53 | Swoopy Salvo | tree | Treetop Tumble | 3 |
| 54 | Rocket Rush | cliff | Jangle Bells | 0 |
| 55 | Knautilus | Knautilus | Boss Boogie | 0 |

Track titles are kept from the SNES, but every composition is new; several levels use a different track than on the
SNES. Jangle Bells, Chase and the Arich boss theme have no SNES counterpart.

After Mekanos and Cotton-Top Cove, K3, Razor Ridge and Pacifica can be played in any order (all three are required).

## Changes from the SNES original (summary)

* New world Pacifica (6 levels + Barbos). New boss Kroctopus for Razor Ridge. New bear Bachelor; Barnacle moved.
* Save anywhere. Checkpoints are saved.
* Wrinkly's Retreat, Cranky's Dojo and Swanky's Dash replace the SNES save caves and Swanky's Sideshow.
  Funky has 4 minigames.
* No Dixie's Photo Album (cast roll), so most enemies are never named in-game.
  [ROM: the room list still has the photo-album-era "End Sequence"/credits records.]
* Bramble gives his Banana Bird any time after Mekanos. Koins' DK Coins are collected automatically.
* Squirt is harder. Rocket Rush is harder (green and red Buzzes, no Star Barrel, different crash rule).
* Beating K. Roolenstein on the Knautilus gives a Bear Coin instead of a DK Coin, so every DK Coin and Banana Bird can
  be collected before the Knautilus is cleared. The Banana Birds only fly the Kongs to the Banana Queen after the Knautilus is won.
* The one-way return trip after a boss only remains in Cotton-Top Cove.
* Rocket Rush: touching green or red Buzzes damages the rocket, and the exhaust no longer beats red ones. The rocket
  does not explode from falling too fast. Instead, running out of fuel while touching a wall costs a life.
* Krematoa's backgrounds no longer turn red once the Knautilus opens.
* Squawks' hurt sprite, unused on the SNES, is used here.
* Bonus Barrels only warp the Kongs, with the shrinking "B"; none launch them upward.
* Green bananas appear silently. Enemy sounds are largely shared with the previous two GBA remakes.
* New intro and title screen. The game was coded from scratch.
* The US release reportedly comes from an earlier, buggier build than the European one.
* The world maps are redrawn and more zoomed in, with banana-peel markers.
* Belcha's Barn has a mill background (the SNES had a factory). Kastle Kaos is redesigned.
* The Brothers Bear and their houses are redesigned; Blizzard is a grizzly.
* Kiddy somersaults during Dixie's helicopter spin. The Kongs stand still after bonus rooms.
* Sound:
  * new lighter soundtrack;
  * Arich and Kroctopus share a boss theme;
  * one theme for all bear huts, Funky, Wrinkly, Swanky and the Banana Queen;
  * no death jingle;
  * Kong voices largely reused from Donkey Kong 64.

## Cheat codes (Options > Enter Cheat)

* EXTRAS: all minigames are playable from the main menu.
* AQUA: a new file starts with all 98 Bonus Coins.
* MUSIC: music test.
* MONKEY: 50 extra lives.
* HARDER: no Star Barrels.
* TUFFER: no DK Barrels and no Star Barrels; new game only.
* KREDITS: plays the credits.

Implementation details are in `notes.md` [ROM: strings present in retail].

## References to other games (reported)

* The title/underwater music arranges DKC's "Aquatic Ambience". The game-over tune arranges the arcade Donkey Kong
  "Opening". Cavern Caprice briefly quotes "Stickerbush Symphony".
* Diddy's sounds come from Diddy Kong Racing. Re-Koil reuses some of Krunch's sounds.
* Lanky, Tiny and Chunky appear in Funky's "Protect".
* When Cranky is hit in the Dojo, and when Kiddy falls in a toboggan level, the game plays Diddy's falling scream from
  Donkey Kong 64.

## Quotes (sample)

* Cranky grumbles that boss fights used to need more than one attack pattern.
* Funky's Hover Craft challenge: all the Kongs went swimming right outside the Kremling stronghold.
* Wrinkly asks Dixie to watch out for the strange Banana Birds.
