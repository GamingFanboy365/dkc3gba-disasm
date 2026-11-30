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
* Promotion: Nintendo of America's "Where's DK?" web search event from 31 Oct 2005, with charity donations per find.
* A prototype dated 6 May 2005 (cartridge "v0.6", around E3 2005) has been released publicly [ROM: our A5NE dump].

## Story (summary)

* After the second game, Donkey Kong and Diddy go off exploring and don't return.
* Dixie sets out to find them with her toddler cousin Kiddy, who has been staying at Funky's.
* In the Northern Kremisphere they meet the Brothers Bear and uncover KAOS, a robot that is really piloted by
  Baron K. Roolenstein (K. Rool).
* Dixie and Kiddy free DK and Diddy and defeat K. Roolenstein twice: at Kastle Kaos and, in the lost world Krematoa,
  aboard the Knautilus.
* Collecting all Banana Birds frees the Banana Queen.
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

## Enemies (short)

Bazuka (barrel bazooka), Bazza (endless barracudas), Booty Bird, Bounty Bass, Bristles (spiky; jump-proof),
Buzz (mechanical wasp; red ones invincible), Gleamin' Bream (light), Karbine (fire cannon owl), killer bees
(Riverside Race), Klasp (TNT on rope), Knik-Knak (red/yellow beetles), Knocka (Kremling in a barrel), Kobble,
Koco (clownfish), Koin (guards the DK Coin; beaten with a Steel Barrel), Koindozer, Kopter, Kracka (new; TNT barrel,
Stormy Seas only), Krimp, Kroc (Krack Shot Kroc), Krumple, Kuchuka (bomb thrower), Kuff 'n' Klout, Lemguin, Lurchin,
Minkey, missile shell (Barbos), Nibbla, Nid, Re-Koil, Skidda (slips on ice), Sneek, Swoopy, bombs (Kroctopus).

## Items

* Bananas (100 = life), Banana Bunches (10), Extra-Life Balloons (red 1 / green 2 / blue 3), K-O-N-G letters.
* DK Coins: 46 (SNES 41). Bonus Coins: 98. Bear Coins (currency). Cogs (5, Krematoa).
* Banana Birds: 20 (SNES 15). Green bananas and stars appear in bonus rooms.
* Trade items: shell, mirror, box of chocolates (new), flower ("Flupperius Petallus Pongus"), rose, No.6 wrench,
  present, bowling ball, patch (from Arich: Hover Craft), skis (Turbo Ski).
* Funky's vehicles:
  * Motor Boat;
  * Hover Craft (needs the patch; crosses rocks);
  * Turbo Ski (needs the skis; climbs waterfalls);
  * Gyrocopter (needs all DK Coins; flies).

## Worlds and levels (with level type and music)

Level order, record names and music indices are in `docs/levels_*.txt` [ROM]. Track names are in `notes.md`.

1. **Lake Orangatanga**: Lakeside Limbo, Doorstop Dash, Tidal Trouble, Skidda's Row, Murky Mill, Belcha's Barn.
2. **Kremwood Forest**: Springin' Spiders, Riverside Race, Squeals on Wheels, Barrel Shield Bust-Up, Bobbing Barrel Brawl,
   Arich's Ambush. Springin' Spiders and Barrel Shield Bust-Up are swapped relative to the SNES; the prototype still has
   the SNES order.
3. **Cotton-Top Cove**: Bazza's Blockade, Rocket Barrel Ride, Kreeping Klasps, Tracker Barrel Trek, Fish Food Frenzy,
   Squirt's Showdown.
4. **Mekanos**: Fire-Ball Frenzy, Demolition Drain-Pipe, Ripsaw Rage, Blazing Bazukas, Low-G Labyrinth, Kaos Karnage.
5. **K3** (snow world): Krevice Kreepers, Tearaway Toboggan, Barrel Drop Bounce, Krack Shot Kroc, Lemguin Lunge,
   Bleak's House.
6. **Razor Ridge**: Buzzer Barrage, Kong-Fused Cliffs, Floodlit Fish, Pot Hole Panic, Ropey Rumpus, Kroctopus Krush (new boss).
7. **Pacifica** (new world): Dingy Drain-Pipe, Stormy Seas, Sunken Spruce, Cliffside Blast, Ripcurl Reef, Surf's Up,
   Barbos's Barrier.
8. **Kaos Kore**: Konveyor Rope Klash, Creepy Caverns, Lightning Lookout, Koindozer Klamber, Poisonous Pipeline, Kastle Kaos.
9. **Krematoa**: Stampede Sprint, Criss Kross Cliffs, Tyrant Twin Tussle, Swoopy Salvo, Rocket Rush, Knautilus.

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
* Defeating K. Roolenstein on the Knautilus gives a Bear Coin instead of a DK Coin.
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

EXTRAS, AQUA, MUSIC, MONKEY, HARDER, TUFFER, KREDITS. Details are in `notes.md` [ROM: strings present in retail].

## References to other games (reported)

* The title/underwater music arranges DKC's "Aquatic Ambience". The game-over tune arranges the arcade Donkey Kong
  "Opening". Cavern Caprice briefly quotes "Stickerbush Symphony".
* Diddy's sounds come from Diddy Kong Racing. Lanky, Tiny and Chunky appear in Funky's "Protect".
