# Research notes

All addresses are GBA bus addresses (ROM = `0x08000000` + file offset) unless stated.

## ROM header

* All three: internal title `RAREDKC3`, maker `01` (Nintendo), version 0, 16 MiB (128 Mbit).
* Header checksums: US `0xA5`, EU `0x9A`, JP `0xA0` (all valid).
* Save type: Nintendo save library `EEPROM_V124` string in every version.
  The 4 bytes after it are `00 00 02 00`.

## ROM usage / padding (64 KiB granularity)

| ver | data | FF padding | data |
|-----|------|------------|------|
| us | `0x000000-0xFC0000` | `0xFC0000-0xFD0000` | `0xFD0000-0x1000000` |
| eu | `0x000000-0x1000000` (no free 64 KiB block) | n/a | n/a |
| jp | `0x000000-0xF40000` | `0xF40000-0xFE0000` | `0xFE0000-0x1000000` |

The EU 5-language ROM is completely full. The data at the very end of every ROM is debugger leftovers;
see "Debugger leftovers" below.

## crt0 / startup (identical in all versions)

* `0x08000000`: `b 0x080000C0`
* `0x080000C0`: ARM crt0. Sets IRQ mode SP = `0x03007F00` and System mode SP = `0x03007FA0`,
  stores the IRQ handler into `0x03007FFC`, then `bx` to **main at `0x08000260` (Thumb)**.
  If main returns, the code loops back to reset.
* `0x080000FC` / `0x08000114`: tiny ARM helpers that clear / set the CPSR I bit (enable / disable IRQs).
* `0x0800012C`: ARM IRQ dispatcher. Reads IE&IF and dispatches by priority through a
  handler table in IWRAM at `0x03000350`, checking bits in this order:
  VCount(2), VBlank(1), HBlank(4), Serial/Timer3 mask `0xC0`, Timer0(8), Timer1(0x10),
  Timer2(0x20), Timer3(0x40), DMA0(0x100), ...

## Code region

* Game code is Thumb and lives in roughly the first `0xE0000` bytes of every ROM.
  (code ends about `0x080AF000` in US; `0x080D0000`-`0x080E0000` is data). Found by BL scan: about 2650 called functions (US 2651, EU 2662, JP 2664). Leaf
  functions and functions only called through a pointer are not counted.
* The code is **not** at the same addresses across versions. EU and JP already differ from US
  at `0x08000E68` (shift `+0x14C`), and the shift grows to `+0xDD4` by `0x08090000`.
  `tools/funcmatch.py` matches about 80% of functions uniquely (US↔EU 2138, US↔JP 2144).
  Unmatched functions are either really changed or have duplicate fingerprints.
* Right after the code is a pool of developer-facing ASCII strings (US `0x080E20AC`..`0x080E38A3`)
  followed by the `EEPROM_V124` library.

## Level / screen descriptor table

Fixed-size **0x9C-byte** records, indexed by record number (`base + n * 0x9C`).
Code example: `0x08002EF4` (US) loads the base, multiplies the index by `0x9C`, and checks `+0x0A` against `0xFFFF`.
Code also uses the end-of-table address (US `0x087000E4`).

| ver | table base | entries |
|-----|------------|---------|
| us | `0x086F6EA4` | 240 |
| eu | `0x08714AE4` | 244 |
| jp | `0x086FD258` | 240 |

### Record layout (US offsets, same in all versions)

| off | type | meaning |
|-----|------|---------|
| `+0x00` | u32 | record index; copied into gBackground `+6` as the current room |
| `+0x04` | ptr | internal developer name (ASCII; never read) |
| `+0x08` | u16 | **BG palette id** (`BgPalette_Load`); a level and its bonus rooms share it |
| `+0x0A` | u16 | **object list** (archive type 5; `0xFFFF` = none) |
| `+0x0C` | u16 | **actor placement list** (type 6); not range-checked (see Trev's Test Level) |
| `+0x0E` | u16 | **map data** (type 7; `0xFFFF` = none) |
| `+0x10` | u8 | **BG streaming mode**: 0 all layers loaded, 1 layer 0 streamed, 2 layers 0 and 1 streamed |
| `+0x14` | u32 | **flags** (below) |
| `+0x18` | s32 | no reader; 0, or -1 on four screens |
| `+0x1C` | s32 | **level number** including bosses (level-status slot); `-1` = none |
| `+0x20` | s32 | **parent room**: a level's world-map room (153-162); a bonus/exit room's level |
| `+0x24` | s32 | no reader; 1 on four underwater levels and two of their exit rooms (not a complete underwater mark) |
| `+0x28` | s32 | **DK Coin id** (level number without bosses; exit rooms share their level's) |
| `+0x2C` | s32 | **Bonus Coin id** (bosses have ids too) |
| `+0x30` / `+0x34` | u32 | **name**: text id and line |
| `+0x38` | u32 | **music track** (index into the 31 songs) |
| `+0x3C` | s32 | **default OBJ priority** for the room's sprites (`gSpriteDefaultOrder` -> OAM attr2 bits 10-11) |
| `+0x40` | u32 | **bonus-room type** (below) |
| `+0x44` | u32 | bonus-room time limit in seconds |
| `+0x48` | u32 | bonus-room target count |
| `+0x4C`, `+0x60`, `+0x74`, `+0x88` | 4 x 0x14 | BG layer blocks: `u16 fours, chars, map, flags; u8 priority; u16 scroll ratio (8.8) @+0xA; s32 x offset @+0xC; s32 y offset @+0x10` (see Backgrounds) |

All 58 functions that read the table use the same offsets in all four versions. The full evidence for each field
is in *Level record: evidence* below.

Evidence for `+0x38` = music: all bosses share 8; all Brothers Bear huts plus Funky, Swanky and Wrinkly share 9;
all world maps share 2; Cranky's Dojo 1-9 share `0x1B`; the credits and HEROPAGE screens share `0x1E`; mill levels
(Doorstop Dash, Murky Mill, Squeals on Wheels) share 1; treetop levels share `0xB`. Values range 0-30, which
matches the 31 song headers exactly.

Bonus types: the prompt text at US `0x08692980` is one list:
`BASH THE BADDIES! / FIND THE COIN! / COLLECT XX STARS! / LEVEL WARP! / COLLECT XX BANANAS!`.
Confirmed in code (see *Level record: evidence*): **1 collect stars, 2 bash the baddies, 3 find the coin, 4 collect
green bananas, 5 level warp** (has an intro but no gameplay, and no room uses it). Earlier notes had 1 and 4 swapped.

### Level record: evidence [ROM]

#### Fields

- `+0x00` room id: LoadBackground `0x0800FD98` copies it into the layer descriptor, and Background_Init `0x0800F8E0` stores it in gBackground+6 (the "current room" that most Room_* helpers read).
- `+0x04` name string pointer: copied into the descriptor, never read afterwards (only debug value).
- `+0x08` BG palette id:
  - Background_Init passes it to BgPalette_Load `0x080086F0`, and RoomFxSnow_GetLevelPalette `0x08080CC4` returns it.
  - RoomFxSnow_GetAltPalette `0x08080C6C` maps 0x173→0x174, 0x18A→0x18B and 0x18E→0x18F.
  - A level and its bonus rooms share a palette.
- `+0x0A` type-5 object list (Room_LoadObjectList `0x08002EF4`).
- `+0x0C` type-6 actor/placement list (Room_LoadType6 `0x08006654`), read by EnterWorldMap, ReturnToWorldMap, EnterGameMode6, EnterCrankysDojo, EnterLevel, EnterGameMode3 and Frontend_RunFrame. The value is not range-checked: 0xFFFF reaches PlacementList_Load `0x08006478`, which then loops forever (see Trev's below).
- `+0x0E` type-7 data (Room_LoadType7 `0x080057E0`). Only the map rooms, vehicle levels and Cobra Track have one.
- `+0x10` background streaming mode. It is read as a **byte** into gBackground+4.
  - Values: US 0×76, 1×47, 2×117. e3 record 206 has 0xFF.
  - Mode 0: all 4 layers go through Background_LoadLayer.
  - Mode 1: layer 0 streams its tiles from the RAM char set at gBackground+0, through Resource_LoadUnpacked and Background_LoadLayerMap.
  - Mode 2: layers 0 and 1 both stream. LoadBackground copies layer 0's tile-set id to layer 1 (around `0x0800FE60`), and Background_Init sets layer1+0x1C = layer0+0x1C.
- `+0x14` flags. See the next section.
- `+0x18` has **no reader** in any version. It is 0, except -1 on SPRITE GRID, SAVE PAGE, WORLDMAP PAUSE and FRONTEND.
  - Checked by following every register derived from gLevelTable through the code of all four versions (offsets read: 0x00-0x10, 0x14, 0x1C-0x20, 0x28-0x48 and the layer blocks; no record pointer is stored to memory), and in the emulator with read watches on the US table (rooms 2, 14, 20, 36, 41, 45, 57, 141, 151, 153). Neither +0x18 nor +0x24 is read.
- `+0x1C` level number (status slot): Room_SetLevelStatus `0x080A3DE4`, Room_GetLevelStatus `0x080A3E30`, LevelStatus_SetAll `0x080A3E78` and FindRoomByLevelNumber `0x080A7970` (which returns 0 when nothing matches and is used only by the status counters).
- `+0x20` parent room. A level holds its world-map room (153-162); a bonus/exit room holds its level's room.
  - Readers: WorldMap_GetAreaOfRoom `0x0808FC24` (walks the chain up to a map room), Room_GetParentMapIndex `0x0808FCB0`, WorldMap_GetNodeLevelIndex `0x0808FB44` (the first boss record whose +0x20 is the map), CountRoomsInGroup `0x080A779C` and CountCollectedBonusCoinsInGroup `0x080A77D0` (used by Level_AllBonusCoinsCollected).
  - Data anomaly: Exit Fish Food Frenzy (room 151) has +0x20 = 1 (Trev's Test Level) instead of its level.
  - Data anomaly: BR3 Stampede Sprint (233) has +0x20 = 233 (itself), so it is never counted for Stampede Sprint (51). WorldMap_GetAreaOfRoom(233) would never end, but the world map is never entered from a bonus room, so it cannot happen.
- `+0x24` has **no reader** in any version. The value is 1 only on Bazza's Blockade, Fish Food Frenzy, Ripcurl Reef, Floodlit Fish, Exit Fish Food Frenzy (151) and Exit Ripcurl Reef (228), the same in all four versions.
  - It is not a complete underwater mark: Exit Bazza's Blockade (150) and Exit Floodlit Fish (152) have 0, although their records match 151 and 228 in everything else (flags 0xC, palette 0x194, song 20), and so does Barbos's Barrier (38). The underwater effects are chosen by room number (RoomFx_Init `0x08085070`). Its purpose is unknown.
- `+0x28` DK Coin id (Room_GetDkCoinId `0x080A7768`, Room_IsDkCoinCollected `0x08034EF0`). It equals the level number with bosses skipped; Exit rooms share their parent's id.
- `+0x2C` Bonus Coin id (Room_GetBonusCoinId `0x080A7754`).
  - Readers: BonusCoin_*, the Barbos/Belcha/KRoolenstein/Kroctopus reward code, Boss_UpdateVictory and the group counter above.
  - Bosses also have ids: Belcha 10, Barbos 62, Kroctopus 85, Kastle Kaos 73. Frontend screens hold 4 as filler.
- `+0x30`/`+0x34` name text id and line (Room_GetNameTextRef `0x080A56E0`, WorldMap_CreateNameText `0x0808F660` → TextSprite_CreateFromLine).
  - Text ids: 1 levels, 0 maps, 2 bear huts, 3 caves and credits, 4 Funky/Wrinkly and similar, 441 Dojo/Swanky.
- `+0x38` song (Room_PlayMusic `0x08085B6C`). EnterFrontend also loads `gLevelTable+0x38` directly as a literal (`0x086F6EDC`).
- `+0x3C` default OBJ priority. It is copied into gSpriteDefaultOrder `0x03000320` (e3 `0x03000428`) by EnterLevel `0x080A6B18` (around `0x080A6D50`), EnterGameMode3 `0x080AB804` and HutScreen_Init `0x080A1818` (around `0x080A1930`).
  - New sprites copy it into +0x21, and Sprite_Draw `0x0800B190` writes +0x21 into OAM attr2 bits 10-11.
  - US values: 0×20, 1×190, 2×26, 3×3, -1×1.
  - 0 on Bleak's House, Buzzer Barrage, Creepy Caverns, Tyrant Twin Tussle and the screens. 3 on Stormy Seas and its 2 bonus rooms. EU adds 5 records with -1 (warning pages).
- Background layer blocks (4 per record, copied by LoadBackground):
  - +8: BG priority 0-3, copied to layer +0x2D.
  - +0xA, +0xC and +0x10: copied to layer +0x30, +0x34 and +0x38. +0xA takes the values 0, 32 … 256 [tentative: parallax/scroll rate].

### Flags (+0x14)

- `0x20` = the bonus room keeps the animal buddy. Room_TestFlag20 `0x080AC520` is called only by EnterGameMode3: on entry it calls Player_RemountSavedAnimal, and on return Player_SaveRiddenAnimal.
- `0x100` = the room has rope/hook grabbing. It gates the whole grab block in PlayerKong_UpdateOnLand `0x08036564` and Kiddy_PhysicsLand `0x080482B0`. That block covers Zones_IsRopeDropAt (zone type 6, which no version uses), Zones_GetClimbRope (type 5) and type-7 ropes.
  - 33 of the 35 flagged rooms have type-5/7 zones. Kong-Fused Cliffs and Trev's have the flag but no zones. Krack Shot Kroc has a type-5 zone but no flag.
- `0x2000` and `0x4000` are always tested together and have the same effect. Readers: PlayerKong_UpdateOnLand, Dixie_StateClimb `0x0803F7B0` (around `0x0803F930`), the Kiddy twins and Zones_GetHangRopeRow `0x08084A20`.
  - Every reader, in all four versions (the prototype too), is `if (flag 0x2000) {X} else if (flag 0x4000) {X}` with the same X. No code tells them apart.
  - Grab from a jump: with either flag, the rope grab y (y-27 px) snaps to the nearest 24-px grid line, plus 1. Without them it floors and adds 13.
  - Climb up into a hanging rope (Dixie/Kiddy_StateClimb): floors, then +1 px with a flag, +13 px without. Zones_GetHangRopeRow: row offset -1 with a flag, 11 without.
  - So the flags shift the type-7 rope rows by 12 px. The data match: the type-7 zone tops lie at y0 mod 24 = 16/18 in the flagged rope rooms (Fire-Ball Frenzy, Blazing Bazukas, Konveyor Rope Klash, Koindozer Klamber, BR1/BR2 Konveyor Rope Klash) and at 4/6/8 in the unflagged rope rooms (Lakeside Limbo, Kreeping Klasps, Krevice Kreepers, Stormy Seas, Ropey Rumpus, Criss Kross Cliffs). Either way the Kong ends 12 px below the rope top.
  - Kaos Karnage, Krack Shot Kroc (a type-5 zone only), Stampede Sprint and the other flagged bonus rooms have no type-7 zones, so the flag does nothing there.
  - Why there are two flags is unknown. The 0x4000 rooms include the conveyor-rope rooms (class 54 ConveyorRope in Konveyor Rope Klash, Koindozer Klamber and BR1/BR2 Konveyor Rope Klash) [tentative: once meant for moving ropes].
  - 0x2000: Fire-Ball Frenzy, Blazing Bazukas, Kaos Karnage, Krack Shot Kroc, and their bonus rooms.
  - 0x4000: Konveyor Rope Klash, Koindozer Klamber, Stampede Sprint, and their bonus rooms.
- `0x40000` = Ellie can draw and squirt water (water count +0x14D → Dixie_StateEllieSquirt).
  - Readers: Ellie idle/walk/run/jump, PlayerKong1_Update and the StateBlasted code.
  - Rooms: Trev's, Bobbing Barrel Brawl, Tracker Barrel Trek, Squirt's Showdown, BR2 Tracker Barrel Trek.
- In retail all used flags OR to 0x1FFFFF. e3 record 206 holds 0xFFFFFFFF.

### Bonus types (record +0x40), confirmed in code

- BonusIntro_Init `0x080AC028` switches on the type and picks a line of text id 7 and an intro background room:

  | type | text line | background room | meaning |
  |---|---|---|---|
  | 1 | 2 "COLLECT XX STARS" (count from +0x48) | 164 | collect stars |
  | 2 | 0 "BASH" | 166 | defeat enemies |
  | 3 | 1 "FIND THE COIN" | 165 | find the coin |
  | 4 | 4 "COLLECT XX BANANAS" | 163 | collect green bananas |
  | 5 | 3 "LEVEL WARP" | 168 | level warp |

- Bonus_IsChallengeComplete `0x080AC450`: types 1 and 4 are won when gs+0x70 reaches 0. Type 2 calls BonusRoom_IsEnemyGoalMet. Type 3 always returns true (touching the coin ends the room).
- BonusRoom_Init `0x080ABB20` sets gs+0x70 = target (+0x48) for types 1 and 4. Type 4 also calls BonusRoom_SpawnNextGreenBanana.
- Hud_Init shows HudGreenBanana for type 4 and HudEnemyCount for type 2.
- Banana_GetAnim `0x080AD270` uses anim bank 0x6E (stars, checked by rendering) for type 1, and 0x1A otherwise.
- Data check: each of the 30 type-1 rooms has target equal to its banana-layout count.
- Room counts (US): type 1 = 30, type 2 = 16, type 3 = 24, type 4 = 23. No record uses type 5, and nothing else handles it.

### Placement fields for class-specific objects

- Class 48 ExitRoomWarp (ExitRoomWarp_HandleMessage `0x080558D0`, EU `0x08055F78`, JP `0x080566C8`, e3 `0x08055270`): on message 1, placement +8 is copied to player data +0x34A.
  - PlayerKong1_Update (around `0x080358D2`) then sets gCurrentRoom from it with next mode 1.
  - The pairs are identical in all 4 versions: room 14→150, 18→151, 36→228 and 41→152 (the four "Exit …" rooms).
- Class 16 BonusBarrel (BonusBarrel_Init `0x0801E39C`, BonusBarrel_HandleMessage `0x0801E4CC`):
  - +8: target room, written to gGameMode3Room `0x030003BC`.
  - +0xA: return marker, written to gReturnMarkerId.
  - +0xC: 1 = sits on the back plane.
  - +0xE: non-zero = starts hidden.
  - With no placement data the defaults are 0xFFFF / -1. Room 0x2B uses 0x80 and room 0x33 uses 0x8C, both with marker 2.
- Class 3 player start (EnterLevel around `0x080A6ECC`, PlayerKongs_Spawn `0x08061C98`):
  - +8: marker id.
  - +0x10/+0x12: camera point. -1 means none; otherwise it goes to player data +0x60/+0x64 with camera style 8.
  - +0x16: start animal. 0-4 give classes 0x16-0x1A; 5 means none.
  - Placement flag bit 0 clear = facing flipped.
  - +0x14: **no reader** in any version. Class 3 has no init or update callback, so it is never spawned; its entries are read only by Placement_FindClass3ById (+8), the hut code (+4/+6), EnterLevel / EnterGameMode3 / HutScreen_Init (+0, +4, +6, +0x10, +0x12) and PlayerKongs_Spawn (+0x16). PlayerKongs_Spawn stores the entry pointer in the player and partner actors' +0x14, but no player or partner code reads placement +0x14 (the classes that do are ArrowBarrel, Barrel32, Buzz80, GhostBarrel, Karbine, KuffNKlout154, RotatableBarrel and WaterCurrent). Emulator (US Lakeside Limbo, read watch on the class-3 entries): reads at +0, +2, +4, +6, +8, +0x10, +0x12, +0x16 only.
    * Values: US 300 entries, 0 ×120, 1 ×179, 2 ×1 (Exit Ripcurl Reef); e3 302 entries, 0 ×122, 1 ×179, 2 ×1. Levels mostly have marker 0 = 0 and markers 1/2 = 1, with exceptions; no link to the marker id, flags, camera point or animal. Meaning unknown.
- Dixie_StateWarpBarrel `0x0803E764` and Kiddy_StateWarpBarrel `0x0804C078` would copy placement +0x16/+0x18 into +0x34A/+0x34E, but **nothing can reach them**.
  - The stack slot they depend on (sp+0x20/+0x24 in PlayerKong_ResolveContacts) is cleared and never set by PlayerKong_ScanSensorHits.
  - The contact group for Tracker, Ghost and Rocket barrels (0x5D) fills sp+0x40/0x44 instead.

### Reachability: SPRITE GRID (room 0) and Trev's Test Level (room 1)

- Neither room can be reached in normal play, in any version:
  - No world-map node room is 0 or 1, and no class-16 or class-48 target is 0 or 1.
  - No call to GameMode_GoToRoom, Frontend_GoToScreen, EnterFrontendScreen, GoToScreenOrMainMenu, PushScreen or SetNextRoom passes a constant 0 or 1 as a room. The SPRITE GRID screen number (0x32; e3 0x30) is never passed either.
  - The 1 and 2 that GameOverScreen pushes are screen numbers (title: e3 1, US 2).
  - Cheats lead only to the credits (0xE8), screen 18 and screen 16. The prototype's build-date screen only waits for a key.
  - The level-slot table at `0x087000EC` lists room 1 last, but only Room_GetLevelSlot `0x080A76F8` reads it, as a lookup.
- What reaches SPRITE GRID: gCurrentRoom = 0 when the world map exits.
  - EnterWorldMap `0x0808DA84` calls GameMode_GoToRoom(gCurrentRoom). IsFrontendRoom `0x080A31BC` matches room 0, so screen 50 (e3 48) runs.
  - Checked in the emulator: a cyan grid with two sprites.
  - gGameMode3Room = 0 also shows it, as the existing EnterGameMode3 comment says.
- What reaches Trev's: GameMode_GoToRoom(1) selects mode 1 (EnterLevel), but EnterLevel then hangs.
  - Record 1 has +0x0C = 0xFFFF, which Room_LoadType6 passes on unchecked, so PlacementList_Load loops on a null list and the screen stays black (checked in the emulator).
  - Forcing it as a mode-3 room (gGameMode3Room = 1) also gives a black screen: its bonus type is 0, so BonusIntro takes no case and leaves LoadBackground(-1).
  - To make it playable, record 1 +0x0C would need a real placement list, or EnterLevel would need to skip 0xFFFF.

#### Still unknown

- `+0x18` and `+0x24`: no instruction reads them in any version (static scan and emulator), so their meaning can only be guessed from the data. `+0x24` is not a full underwater mark (see above).
- Layer block +0xA/+0xC/+0x10: copied to layer +0x30/+0x34/+0x38, but those layer fields' consumers were not traced [tentative: scroll factors].
- Why 0x2000 and 0x4000 both exist: every reader tests them together with identical effect (a 12-px shift of the hanging-rope rows), in the prototype too. They may have differed in an earlier build.
- Class 3 placement +0x14: no reader in any version (values 0, 1, 2).
- BR2 Ropey Rumpus (128) and BR2 Stampede Sprint (140) have no placed bonus barrel. They are reached through Parry's No Animal Sign prize instead. `NoAnimalSignPrize_SpawnItem` turns prize type 10 into class 16 (Bonus Barrel) with no placement data, and `BonusBarrel_Init` then picks the target from the current room: room 0x2B (Ropey Rumpus) → 0x80, room 0x33 (Stampede Sprint) → 0x8C.
- Bonus type 5 (level warp) has intro text and a background but no gameplay handler, and no record uses it.

### Names

* **`SPRITE GRID`** (entry 0) and **`Trev's Test Level`** (entry 1) are leftover debug/test rooms in all three
  versions. Trev's Test Level reuses Tidal Trouble's `+0x08` id and has no level number.
* World maps (entries 153-162): `Main World Map`, `Lake Orangatanga`, `Kremwood Forest`, `Cotton-Top Cove`,
  `Mekanos`, **`K3`** (the snow world), `Pacifica`, `Razor Ridge`, `Kaos Kore`, `Krematoa`.
* `BR1 ...` / `BR2 ...` = Bonus Room 1/2 of each level; `Exit ...` = exit sublevels;
  `Cave ...` = Brothers Bear caves/secret areas; `Cranky's Dojo 1-9`, `Swankys World 1-8`,
  `Cobra Track 0-4` (Funky's rentals racing), `HEROPAGE 1-3`, `Diddymask Frontend`,
  `Warning Page`, `SAVE PAGE`, `Game Over Page`, `WORLDMAP PAUSE`, `DK Hut for intro`.
* Developer typos are kept: `BR 3 Tyrant Twin Tussle ` (trailing space), `BR1  Krevice Kreepers`,
  `Arichs's Ambush - Boss`, `Belchas' Barn - Boss`, `funky  backdrop`.
* `BR3 Stampede Sprint` / `BR 3 Tyrant Twin Tussle` are the only third bonus rooms.

### Version differences

* US and JP have **the same 240 entries in the same order**. EU adds **4 extra `Warning Page` entries**
  (240-243), giving 5 in total, one per language. The EU debug log (below) shows record **241** being loaded.
* **EU**: 41 records differ from US, all inside the background-layer blocks. The affected records are the world
  maps, Cobra Track 0 and Blunder Bear, which are screens with on-screen text, so the graphics are probably localised.
* **JP**: nearly every record differs, but only at layer-block `+0x02` (the chars id), and always by **+2** for
  values >= 5. JP's type-4 bank has 129 entries instead of 127: two JP-only tile sets inserted at index 5.

## Sound / music

* The game has its own sequencer.
* **31 song headers** (US `0x08701B3C`, EU `0x0871F9EC`, JP `0x08707EF0`), each 0x14 bytes:
  `{u32 track_count, u32 480, ptr track_list, ptr channel_map, ptr instrument_table}`.
  480 is the classic MIDI PPQN (ticks per quarter note), so this is a MIDI-derived format.
  An array of 31 pointers to the headers sits right before them.
* Track counts: 9 9 9 8 8 9 9 6 7 5 5 8 10 9 8 7 10 7 7 7 9 8 9 8 4 7 9 8 7 3 9, which is **238 tracks** in total.
  The 238 track pointers are one contiguous list (US `0x0871E354`) pointing to **byte-aligned** streams
  (US `0x08E970ED`-`0x08F2D0C5`; `0x08F2C6CF` is where the last stream starts). EU `0x08EB4F9D`-`0x08F4AF75`,
  JP `0x08E9D4A1`-`0x08F33479`, e3 `0x08EC3BFA`-`0x08F526F9`. After them (4-aligned) come two u32: the song count and
  the sfx count (US `0x08F2D0C8`: 31, 203; e3 `0x08F526FC`: 32, 194). Retail code does not read them; the e3 driver
  reads its copy (around `0x080A8F30` and `0x080A95F0`).
* All songs share one instrument pool, `gInstrumentTable` (US `0x08700154`): a pointer array of 1627 entries
  (prototype 1618) to 0x44-byte instrument records (see *Sound driver formats* below).
* The music sequence data is **byte-identical in all three versions**. Only its address changes.
* An ARM block at US `0x080ADB00` is copied to IWRAM `0x03002A20` by code whose literals also
  hit `SOUNDCNT_H` (`0x04000082`) and `SOUNDBIAS` (`0x04000088`). This is most likely the software mixer.
* `tools/songs.py` lists the headers.

### Sound driver formats [ROM]

Confirmed from the driver code while writing `tools/extract_audio.py` (US addresses).

#### Driver tables (how they are found, version independent)

* `Snd_Init` (US 0x080AED90, address from symbols/<ver>.sym) stores two ROM pointers: the song header pointer list
  (into 0x03003D34; US 0x08701AC0 = gSongHeaderPtrs) and the sfx table (into 0x03001370; US 0x08701794). `tools/extract_audio.py`
  scans Snd_Init's literal pool and keeps the pointer whose target is a list of song headers (`+4 == 480`) and the
  one whose target is a list of sample records. The counts come from walking the lists (the sfx table ends where the
  song pointer list starts).
* `Snd_ProcessSongRequest` (US 0x080AEE82) loads a song header (0x14 bytes):
  `+0` track count -> 0x03001290, `+4` PPQN (480) -> 0x030013E0, `+8` track pointer list (16 words copied to
  0x030013A0, the per-track stream pointers), `+0xC` **program map** -> 0x0300129C, `+0x10` **instrument pool**
  -> 0x03002A10. All songs share the same map and pool.
* **Correction** (earlier notes said "1658 x 0x44-byte records"): `gInstrumentTable` (US 0x08700154) is a
  **pointer array** (1627 pointers in retail, 1618 in the prototype) to 0x44-byte instrument records. Programs, the
  key-split sub-lists (record `+0x20`) and the sfx table are all slices of this one array (US: sub-list of program 0
  starts at pool index 1203, sfx table at pool index 1424). The header `+0xC` "channel map" is the program map:
  byte per MIDI program = pool index, 0xFF = unused (programs 0-116 are defined).

#### Sequence (track stream) format: confirmed

`SndArm_UpdateSong` (US 0x080AE314, runs from IWRAM 0x03003234 once per frame): for each track it subtracts the
per-frame time from the track's 64-bit timer (0x030027D0[track]) and, while the timer is negative, reads an event
byte and jumps through `gSndSongEventTable` (US 0x080AE3E4, 13 offsets relative to the table). Low nibble = event,
**high nibble = MIDI channel** (per-channel state: program 0x03001470[ch], volume 0x03001380[ch], bend
0x03001420[ch], vibrato 0x030012F0[ch], mono 0x030014B0[ch]; voices: 6 per channel at 0x030014C0 + ch*0xF0).
All multi-byte values are little-endian.

| low nibble | bytes | handler (US) | meaning |
|---|---|---|---|
| 0 | 1+3 | SndArm_SongEvTempo 0x080AE084 | microseconds per quarter note (24-bit) -> SndArm_SetTempo |
| 1 / 2 / 3 | 1+1 / 1+2 / 1+3 | SndArm_SongEvWait8/16/24 | delta time in ticks (480 PPQN); converted to us with the current tempo and added to the track timer |
| 4 | (1+2) | retail: same handler as 5; prototype: Snd_Error stub | never used in the data |
| 5 | 1+2 | SndArm_SongEvNoteOn 0x080AE228 | key, velocity (voice volume = velocity + 1) |
| 6 | 1+2 | SndArm_SongEvNoteOff 0x080AE4F8 | key, velocity: every playing voice of the channel with that key -> release (state 0x12) |
| 7 | 1+2 | SndArm_SongEvControl 0x080AE550 | controller, value (below) |
| 8 | 1+1 | SndArm_SongEvProgram 0x080AE680 | program: pool[programMap[p]] -> 0x03001470[ch]; clears the envelope overrides |
| 9 | 1+1 | SndArm_SongEvSkip1 | skips one byte (never used) |
| 10 | 1+2 | SndArm_SongEvPitchBend 0x080AE6CC | 14-bit value, centre 0x2000 (stored to 0x03001420[ch]) |
| 11 | 1 | SndArm_SongEvEndTrack | end of track (counted; when all ended, the song stops) |
| 12 | 1 | SndArm_SongEvNop | nothing |

Controllers (SndArm_SongEvControl): 1 vibrato depth; 7 channel volume; 0x14/0x15/0x16/0x17 per-channel overrides of
attack / decay rate / sustain level / release rate (>= 0x80 = use the instrument's value); 0x64 -> 0x030013F0 (never
used); **0x66 loop start** (saves the stream pointer, per track) and **0x67 loop jump** (restores it; loops forever);
**0x68 section marker** (no effect while playing; `Snd_SeekToSection` skips each track to the marker whose value is
gSongSection, used for bonus-room restarts); 0x7E / 0x7F mono on / off. Controller 0x18 occurs (twice) but is ignored.
`gSongEventLengths` (US 0x080AF67C, used by Snd_SeekToSection) says event 4 is 5 bytes and event 9 is 3 bytes; neither
occurs in any song, and with the lengths above every one of the 238 (prototype 250) tracks parses to its end event.

Timing: `SndArm_SetTempo` stores the tempo in gSndTempo and sets the per-frame time to 60000000/3600 us (16666.67 us =
one 60 Hz frame) regardless of tempo; wait events convert ticks to us with the tempo current when they are read. So
the stream is ordinary MIDI timing (PPQN 480 + tempo), quantised to frames. Only track 0 holds tempo events.

#### Instrument record (0x44 bytes): confirmed

| off | field | evidence |
|---|---|---|
| +0x00 | type: 0x20 sample (0x21 same), 0x22 drum kit, 0x23 key split | SndArm_SongEvNoteOn compares 0x20/0x21/0x22/0x23 |
| +0x04 | loop type: 1/3 one-shot, 2/4 loop (-1 in key maps) | SndArm_StartChannel stores it at voice +1; SndArm_HandleSampleEnd 0x080AEB28 |
| +0x08 | sample rate in Hz at the base note (13379 for most, 11025/8000/12000/...) | SndArm_CalcChannelStep: step = pitch * (rate * 2^38/mixrate >> 14) >> 24 |
| +0x0C | base note (MIDI key at which the sample plays at +0x08 Hz) | CalcChannelStep: index = voice note - base + bend; drum kits play every key at the sub-record's base note |
| +0x10 | sample start (ROM pointer, byte aligned) | SndArm_StartChannel: voice +0xC = position |
| +0x14 | loop length in bytes; the loop is the last loop_len bytes | HandleSampleEnd: position -= loop_len |
| +0x18 | sample end (ROM pointer, exclusive) | MixChannelSamples: `cmp pos, [inst+0x18]` |
| +0x1C | key map (128 bytes: key -> sub-list index, 0xFF none) | NoteOn for 0x22/0x23 |
| +0x20 | sub-list: pointer into the pool | NoteOn |
| +0x24..+0x30 | attack, decay, sustain, release (0-99) | SndArm_EnvAttack/Decay/Release 0x080ADE5C.. |
| +0x34 | fine tune in cents (signed) | CalcChannelStep multiplies by 0x028F5C29 = 2^32/100 |
| +0x38 | pitch-bend range in semitones (read from the program record) | CalcChannelStep: (bend - 0x2000) * range * 0x80000 |
| +0x3C | vibrato rate (phase step per frame, 24-bit phase) | Snd_UpdateVibratoPhases 0x080AF074 |
| +0x40 | vibrato depth scale (100 typical) | CalcChannelStep: (depth+1) * gSndVibratoTable[phase>>16] * scale |

Pitch: semitones = note - base + fine/100 + (bend-0x2000)/0x2000 * range + vibrato; playback rate = rate *
2^(semitones/12) (gSndPitchTable, entry 64 = 1.0, linearly interpolated between semitones). Mix rate 13379 Hz
(`Snd_SetMixRate(0x3443)`), 23-bit fractional sample position, linear interpolation.

Envelope (per frame, level 0..0x80000): attack frames = (99-attack)*32/99 (+1); 0 = instant. Decay to sustain level
sustain/99 at gSndEnvRateTable[decay] (+1) frames; release from the current level to 0 in
gSndEnvRateTable[release] (+1) frames, the voice stops below 1/128. Almost every record is A=99 D=99 S=99, R=90
(about 8 frames).

Voice volume: music volume (Snd_SetMusicVolume; Music_GetVolume gives 0x46 for most songs) x (channel volume+1)/128 x
channel mix factor 0x03001400[ch]/128 x (velocity+1)/128 x envelope; each voice adds sample*vol>>7 to a 16-bit buffer
that is clipped to 8 bits (SndArm_Mix). Only 8 voices are mixed per frame (Snd_SetMaxMixChannels(8)); the rest only
advance.

#### Samples

Signed 8-bit PCM, mono, byte aligned, from `+0x10` to `+0x18`. Loop types 2/4 loop the last `+0x14` bytes, 1/3 stop at
the end (no meaning found for 3/4 vs 1/2: only SndArm_HandleSampleEnd and SndArm_AdvanceChannel read the field).
The WAV `smpl` chunk gives unity note = base - fine/100 (as note + fraction) and the loop as
`[length - loop_len, length - 1]`. The sample data lies at US 0x0871E70C-0x08E970ED (7.9 M points, 1388 samples),
EU 0x0873C5BC-0x08EB4F9D, JP 0x08724AC0-0x08E9D4A1, e3 0x0875A960-0x08EC3BFA (1384); ends exclusive. Every sample is
followed by one guard byte that is not part of it (US: 170 of 171 looped samples repeat their loop-start byte, one-shots
repeat their last byte (683) or have 0 (534)); the last guard byte is US 0x08E970EC, and the streams follow it.

#### Sound effects

Not sequences. `PlaySfx(id, volume, pitch)` (US 0x080AF2F2) -> `Snd_AllocSfxChannel` (0x080AF0D0) takes
`sfxTable[id]` (an ordinary 0x20 record) and starts a voice at the record's base note (`sb = [rec+0xC]`), so an sfx
is its sample played at its rate, scaled by the 16.16 pitch argument. 5 sfx voices (0x03003C60, 0x28 bytes each).
Looping sfx (34 in retail) have loop type 2/4 and are stopped by Sfx_Release / Sfx_Stop.

### Prototype sound data [ROM]

Same formats (header, events, records, samples, sfx); `tools/extract_audio.py` handles it unchanged. Driver differences that do not
affect the data: debug checks that call `Snd_Error` (event >= 13, event 4, key with map 0xFF, too many notes, ...),
0x30-byte sfx voices, no track-pan reset, other RAM addresses. Content: 32 songs / 250 tracks, 194 sfx, 1618 pool
records, 1384 samples. The prototype has no Music Player list, so names come from matching track streams against
the US ROM (`name_source` in songs/index.json): identical songs anchor the alignment, unmatched songs between two
anchors are paired in order. Result: 0-5, 7, 9-11, 14-20, 23-26, 28-30 are identical to retail (from 14 on, retail id
= e3 id - 1); 6, 12, 21, 22, 27, 31 have different data (named "... (proto)"); 13 has no retail counterpart ("Cut song
13"); this matches docs/notes.md. New detail: song 8 (Boss Boogie) differs in one byte: one note velocity in track 3
(0x70 in e3, 0x30 in retail).

### Sound: open questions

* Loop types 3/4 only mark sound-effect samples (every sfx record has 3 or 4, every music instrument 1 or 2); the
  driver treats 3 like 1 (no loop) and 4 like 2 (loop).
* Controller 0x18 falls through `SndArm_SongEvControl` with no effect in every version; only song 2 uses it (track 1,
  channel 0, tick 60; track 8, channel 7, tick 61; value 100). Both times it comes right after 0x15 = 0, 0x16 = 0x50 and
  0x17 = 0 (ticks 30, 40, 50) [tentative: a fifth envelope override that was never implemented].
  Controller 0x64 stores to `0x030013F0[channel]` (prototype `0x030014C0`), which nothing in any version reads (one
  literal per version; emulator read watch over 1200 frames: no reads, while the mix factors at `0x03001400` are read
  by the IWRAM mixer), and no song uses it. Their intended purposes are unknown.
* MIDI cannot express the driver's "wait uses the tempo at read time" rule; with constant tempos (all songs) it makes
  no difference.


## Resource archive and compression

**Correction:** an earlier version of these notes said the game makes no BIOS calls. That was wrong: the scan
only covered `0x08000000-0x080B0000`. The game's BIOS wrapper library is at **`0x080DD900`** (US):

| addr | SWI | wrapper |
|------|-----|---------|
| `0x080DD900` | `0x0A` | ArcTan2 |
| `0x080DD904` | `0x0C` | CpuFastSet |
| `0x080DD908` | `0x0B` | CpuSet |
| `0x080DD90C` / `0x080DD910` | `0x07` | DivArm (quotient / remainder) |
| `0x080DD918` | `0x13` | HuffUnComp |
| `0x080DD91C` / `0x080DD920` | `0x12` / `0x11` | LZ77UnComp Vram / Wram |
| `0x080DD924` / `0x080DD928` | `0x15` / `0x14` | RLUnComp Vram / Wram |
| `0x080DDCD0`... | n/a | `bx r1` .. `bx r4` call veneers |

### Archive

All graphics and level data go through one archive (US: directory `0x080E3A10`, base `0x080E3A38`;
EU `0x080E4BD8`, JP `0x080E5050`, prototype `0x080E1E38`):

```
GetResource(type, index)        @ 0x080028E8
    sub = base + dir[type]                  ; dir = 10 x u32 offsets
    return base + u32[sub + 4 + index*4]    ; u32[sub] = entry count
```

Every entry of types 1-9 starts with a BIOS-style header: `u32 = size << 8 | method << 4`.
`LoadResource(dest, type, index, *size)` @ `0x08002908` and `AllocLoadResource(type, index, heap, *size)`
@ `0x080029F8` switch on the method:

| method | meaning | implementation |
|--------|---------|----------------|
| `0x00` | stored | BIOS CpuSet |
| `0x10` | LZ77 (BIOS format) | SWI 0x11 / 0x12 |
| `0x20` | Huffman (BIOS format) | SWI 0x13, **never used by data** |
| `0x30` | RLE (BIOS format) | SWI 0x14 / 0x15 |
| `0x40` | stored. The 19 type-1 entries using it are animation banks that the sprite code (e.g. `0x08009A90`) detects and reads **in place** | same path as `0x00` |
| `0x50` | **static Huffman, Mark Nelson *HUFF.C* layout**: count runs `first,last,counts...` (0-terminated), EOS = `0x100`, tree built with strict `<` and sentinel node `0x201`, bits LSB-first from 32-bit words, then 4-byte aligned | Thumb setup `0x08015330`, ARM decoder `0x08015970` / `0x080159D0` |
| `0x60` | **adaptive Huffman (no LZ)**, see below | Thumb setup `0x08015000`, ARM decoder `0x080155E0` (bytes) / `0x08015660` (halfwords, VRAM) |

Jump table in `LoadResource` (`0x0800293C`): `[0]=stored [1]=LZ77 [2]=Huff [3]=RLE [4]=stored [5]=static Huffman [6]=adaptive Huffman`.
(Earlier versions of these notes had 0x40 and 0x50 swapped. The size-only test could not catch it, because a stored
entry always "matches" its header size. The test now also checks that stored entries exactly fill their slot.)

`IsVramAddress` (`0x080144E4`) picks the byte or halfword-writing decoder. The ARM decoders are copied
into RAM before running.

### Method 0x60: adaptive Huffman

* Workspace `0x1224` bytes: `+0` source pointer, `+4` next free node, `+8` symbol->node map (`0x102` x s16),
  `+0x20C` node array (`0x203` x 8 bytes: `u32 weight, s16 parent, u16 child`).
  `child` bit 15 set = leaf with symbol in the low bits; otherwise the node's children are `child` (bit 0) and `child+1` (bit 1).
* Initial tree: root(weight 2) -> leaf `0x100` (end of stream, weight 1), leaf `0x101` (escape, weight 1). Next free node = 3.
* Bits are read **LSB-first from little-endian 32-bit words**.
* Escape: the next 8 bits are a literal, most significant bit first. A new symbol is added by splitting the
  **last** node (index `free-1`) into a copy of itself plus the new leaf (weight 0).
* After each output symbol: if root weight >= `0x8000`, rescale (halve leaf weights rounding up, rebuild);
  then FGK-style update: increment, swap with the lowest-index node of the same old weight, move to parent.
* `tools/decompress.py` has a 1:1 Python port.

### Verification

`tools/decompress.py <ver> --test` decompresses every entry of types 1-9 and checks the output size against
the header; stored entries must also exactly fill the space up to the next entry or directory. **Every entry passes
in all four versions** (US 1542, EU 1559, JP 1546, prototype 1546 entries). See `docs/resources_*.txt`.

### Resource types (partly identified)

| type | count US/EU/JP/proto | contents |
|------|----------------------|----------|
| 0 | 482/482/482/468 | **palettes**, no common header (see Backgrounds) |
| 1 | 444/444/444/456 | sprite/animation banks (code checks the method nibble) |
| 2 | 122/126/122/120 | **"fours"**: BG metatile definitions (layer block `+0x00`) |
| 3 | 425/429/426/421 | **BG maps** (layer block `+0x04`) |
| 4 | 127/131/129/125 | **BG "chars"**: 4bpp tile graphics (layer block `+0x02`) |
| 5 | 189/189/189/190 | per-room **object list** (record `+0x0A`): terrain, zones, camera lines and walls (see *Room object lists* below) |
| 6 | 194/194/194/195 | per-room **actor placement list** (record `+0x0C`; see Actor system) |
| 7 | 30/31/31/29 | world-map data (record `+0x0E`) |
| 8 | 2/6/2/2 | **text banks**: entry 0 = main text (EU: one entry per language), entry 1 = secondary bank for ids >= 10000 (see Text) |
| 9 | 9/9/9/8 | **Swanky's Dash graphics**, all LZ77: 256x256 8bpp floor textures (retail 0-7, prototype 0-6; retail texture 0 is used by no room) and, last, the 76800-byte floor projection table. `SwankyDash_LoadGraphics` picks the texture per room; `SwankyDash_LoadCommonData` loads the table. The courses are a ROM table, `gSwankyCourses` (see docs/subsystems.md) |

### Room object lists, banana layouts and world-map nodes [ROM]

Decoded for `tools/extract_levels.py` (US addresses).

* **Object list (type 5)**: `Room_LoadObjectList` (`0x08002EF4`) -> `ObjectList_Build` (`0x0808433C`).
  * Layout: s16 count, then entries `{u16 type, s16 x, s16 y, s16 point count, ...}` sized by
    `gObjectTypeSizes[type] +0xC`; then, aligned to 4, each entry's points in entry order.
  * The 28 types and their meanings, the point normals, edge classes, flags and wall heights are in the details below.
* **Map data (type 7)**: `Room_LoadType7` (`0x080057E0`): s16 count, entries grouped by type and sized by
  `gMapDataTypeInfo +4`: `{s16 type, x, y, id, links...}`; links index entries of the same type (details below).
* **Banana layouts**: the jump table of `Bananas_InitForRoom` (case = room - 1) gives each room's layout:
  `{u16 cells, u16 bananas, ptr cell[]}`, cell `{s16 x0, x1, y0, y1, n}` followed by n × `{u8 dx, u8 dy, u16 index << 1 | flag}`;
  a banana sits at (x0 + dx, y0 + dy). 144 layouts in every version (US 5532 bananas).
  * The flag bit marks a **banana bunch** (83 per version, all in main levels, the same rooms in every version; Rocket
    Rush has 10). `Bananas_Draw` (US `0x080AD49C`) draws it as a 32x32 OBJ (y - 13, x - 7) with the tiles of the
    sprite at `0x03000FF4` (`Bananas_UpdateAnimSprite`, anim bank 0x1B = BananaBunch, ping-pong), and collecting it
    calls `BananaBunchCollected_Spawn(x, y, 10)` (`0x080ADA58`, class 30) instead of `FlyingBanana_Add`.
  * In exactly one layout per version the header total is one more than the bananas listed: retail room 80
    (BR2, Rocket Barrel Ride) says 61 but lists 60.
* **World-map nodes**: the switch in `WorldMapNode_Find` selects one of 10 area tables of 0x20-byte records (id -1
  ends): neighbours, room entered with A, auto-walk node and up to 4 unlock ids. Area 9 is the main map, 0-8 the
  map rooms in `+0x0E` order.

#### Object list (type 5), details

* **Data checks, all 4 versions** (`tools/extract_levels.py`): every list parses exactly. Every polygon is
  **closed**. For all 24998 (US), 25406 (EU/JP) and 25620 (prototype) terrain, camera and wall points, the stored
  normal equals the computed one.
* **Point extras `a`/`b`** (terrain, type 2, camera lines and walls) are the edge's **unit normal `(nx, ny)` in 2.14
  fixed point**: `(dy, -dx) / |(dx, dy)| * 0x4000`, and `(0, 0)` for a zero-length step. It points to the open side,
  because the polygons are wound clockwise on screen.
  * The builders copy it to segment `+0x14/+0x18`: `TerrainList_Build` `0x080840B4`, `CameraLines_Build`
    `0x080835B8`, `WallList_Build` `0x08083874`.
  * `Terrain_Sweep` (`0x08003278`) and `Grid_SweepPointPushOut` (`0x08004238`) use it for the side test and to push
    the point out by `depth + 16`.
* **Edge direction classes** (`Segment_FlagsFromAngle` `0x080031E8`): the class comes from the high byte of
  `ArcTan2(dx, dy)`, the direction of travel measured clockwise from +x.

  | bit | direction of travel | face |
  |---|---|---|
  | `0x01` | -44..45 deg | top |
  | `0x80` | 45..56 deg, either way | steep top |
  | `0x20` | 56..91 deg | right side |
  | `0x10` | 91..124 deg | right overhang |
  | `0x40` | 124..135 / 226..238 deg | steep underside |
  | `0x02` | 135..226 deg | underside |
  | `0x04` | 238..270 deg | left overhang |
  | `0x08` | 270..305 deg | left side |

  Floor class `0xA9` = normals pointing up or sideways. Ceiling class `0x56` = normals pointing down.
* **Terrain flags (entry `+8`)**:
  * Low byte = **edge mask**. `TerrainList_Count`/`_Build` keep only the edges whose class is in the mask
    (`Terrain_DirMatchesMask` `0x08083FA4`). The full value is kept in the polygon record `+8`.
  * Masks in the data:
    * `0xFF`: solid block.
    * `0xA9`: tops and sides only, passable from below.
    * `0x56`: undersides only.
  * The bits `0x2C00` are ORed into each segment's `+0x1C` (`TerrainList_Build`). On contact, `Terrain_Sweep` ORs
    them into the mover's contact bits (`+0xC`).
  * **`0x400` = hazard surface.** It is set on the tops of the molten-metal vats in Murky Mill, Fire-Ball Frenzy,
    Blazing Bazukas (and its BR1) and Krack Shot Kroc (checked on the overlays).
    * `PlayerKong_ResolveContacts` (`0x08036E80`; mover contact `+0xD8 & 0x400`): smoke effect `0xAA` and a hit
      star on the Kong.
    * `DixiePartner_StateThrown` / `KiddyPartner_StateThrown`: the thrown partner is lost
      (`DixiePartner_StateHitWhileThrown`).
    * `ReKoil_HandleMessage` also tests it.
  * **`0x2000` = back plane.** `Terrain_Sweep` maps it to plane bit 2 (front edges: bit 1) and skips the edge when
    the mover's `+8` byte has that bit. It is set only on floors (`0x20A9`) of Rocket Barrel Ride, Tracker Barrel
    Trek and Barrel Drop Bounce. Actors pick their plane from it (`Actor_SetPlaneFromTerrain`).
  * `0x800` is never set on terrain. Values seen: `0x56`, `0xA9`, `0xFF`, `0x4FF`, `0x20A9`.
* **`Zones2_FindAt` `0x08004128` is a terrain query.** It walks the 0xC-byte terrain polygons at `0x03000E18`
  (`{segment count, first segment, flags}`) and returns the first one whose edge mask is `0xFF` and that contains
  the point. Proposed name: `Terrain_FindSolidPolygonAt`.
* **Type 2 (`ObjGroup4`)**: it is built exactly like terrain (6-byte points with normals, edge mask, `0x2C00` bits)
  into its own segments and grid `gObjGroup4Grid`, but nothing reads that grid. **No room in any version has a
  type-2 entry**, so the type is unused.
* **Camera polygons (type 15)**:
  * `Camera_ApplyZones` (`0x08000B80`) uses them only when the player is in no camera zone (`gCamera +0x40 == 0`)
    and `0x03000884` (polygon count) != 0.
  * It then moves the four screen corners with `Camera_SweepPoint`, which pushes them out of the polygons
    (`gCameraBoundGrid`).
  * Result: the camera view cannot enter them. The old [tentative] is resolved.
* **Zones**: the record `+0x18` type is the object type. Bounds are `x0, y0, x1, y1`. The record `+0x1A` is the entry
  `+0x10` id.
  * Queries by type: `Zones_FindAt`/`FindNext`/`FindAtOrBelow`/`HasTypeAt`/`GetGridPhase`, scanned in all 4
    versions with the same constants (EU/JP add `Camera_ClampPartnerToScreen`, type 0xA).
  * One more reader: a mover with flag `0x20000` (`+0x10`) gets every zone at its position each move
    (`Mover_Move` -> `Zones_CollectAt`: count `+0x22`, ids `+0x24`, types `+0x30`). `0x0806455C` reads that list.

  | type | US entries | meaning (code) |
  |---|---|---|
  | 3 | 20 | **toboggan slide**: the sled (class 55) rides the zone's top edge (`Toboggan_Init`, `_StateIdleInZone`, `_StateRideZone`, `_StateAirborne`; `UnusedToboggan_*`). Only in rooms with sled placements: Demolition Drain-Pipe and its two bonus rooms, Surf's Up and its BR2 |
  | 4 | 105 | **pit**: `0x0806455C` (now `Mover_TouchesSolidType4`, proposed `Mover_IsInPitZone`) -> `Dixie/Kiddy_StateFallInPit`; also thrown partners and runaway animals (`Ellie_StateRunAway`, `Squitter_StateRunAway`). The data are flat strips under the gaps at the level bottom (Skidda's Row, Lemguin Lunge, Koindozer Klamber, bonus rooms...) |
  | 5 | 38 | **vertical climbing rope** (the data are 14-px-wide tall strips, e.g. Doorstop Dash). Grabbed from a jump (`PlayerKong_UpdateOnLand`) or from a hanging rope (`Dixie_StateHang`), then `Dixie_StateClimb`, which keeps the Kong on it with `Zones_IsHangGripAt`. The rope x is where `(x - id - 11) mod 24 <= 4` (`Zones_GetGridPhase` `0x08084908`); ids 0, 12, -12. The current names (`Zones_GetHangGrip`...) have hang and climb swapped |
  | 6 | 0 | rope drop-off [tentative]: a climbing Kong inside one falls (`Zones_IsClimbGripAt` -> `Dixie_StateClimbFall`) |
  | 7 | 217 | **horizontal hanging rope** (16-px-high strips): `Dixie/Kiddy_StateHang` tests type 7 1 px left and right, and climbing up into one 27 px above the Kong starts the hang. In rooms with flag 0x2000 or 0x4000 the 24-px y grid is shifted by 12 px (`Kiddy_PhysicsLand`, see the level flags). `Zones_GetHangRopeRow`/`Zones_IsHangRopeRowAt` (unreferenced) are the y-grid twins |
  | 8 | 0 | Squitter web platform shrinks on touching it (`SquitterWebPlatform_Update`) |
  | 9 | 0 | unused toboggan: while riding, A launches the rider only when the sled is NOT inside a type-9 zone (`UnusedToboggan_StateRide` -> `UnusedToboggan_CheckRiderJump`); no room has one |
  | 0xA | 1270 | **camera zone**: `Camera_ClampToZone` + `Camera_ClampPlayerToScreen`, controlled by the id bits below |
  | 0xB | 0 | free-camera zone: `Camera_ApplyZones` returns at once (no zone clamp, no camera polygons) |
  | 0xC, 0xD, 0x18 | 0 | unused: no zone query passes them (queries use 3-0xB, 0xE, 0x12, 0x13, 0x17, 0x19), `Zones_SetTypeById` has no caller, and no list in any version (the unreferenced entries 17 and 155 included) holds them |
  | 0xE | 37 | world-map hop (`WorldMap_IsInHopZone`, `WorldMapPartner_IsInHopZone`; roaming and vehicle states). The id 1-16 is mapped to a node by `WorldMap_ZoneIndexToNode` |
  | 0x12 | 3 | Funky's challenges. **id 0** = start/safe zone (`FunkyKong_IsInSafeZone` in Cobra Track 1; `FunkyMine_IsInStartZone`; a mine brought back by the thief returns home). **id 1** = disposal zone (`FunkyMine_StateTowed`: go to `Polygon_GetCentroid`, then disarmed). Cobra Track 1/2 |
  | 0x13 | 10 | water pool in Krack Shot Kroc (and its BR2): the crosshair shot splashes (`CrosshairShot_StateFlyIn`) |
  | 0x17 | 37 | world-map sprite layer = zone id (all 3), used while roaming (`WorldMapKong/Partner_UpdateLayer`, `WorldMap_UpdateActorLayer`) |
  | 0x19 | 6 | **rocks and waterfalls on the world map** (`WorldMap_CheckRocksAndFalls`). Id 1 = the three rows of rocks on the main map: on the frame after leaving one, the hovercraft and turbo ski get vertical speed `0x100` (`+0x10C`), so they hop off the rocks. Id 2 = waterfalls (two on the main map, one in Kaos Kore; each lies on a class-349 `MapWaterfall`): the turbo ski's y speed (`+0x108`) grows by 0x12 per frame, and once it points down the ski is put 12 px past the foot with its height set so that it falls there. A map Kong's y speed (`+0x12A`) grows by 0x10 |

  * Camera-zone id bits:
    * Camera (`Camera_ClampToZone` `0x08000E68`): `1` top, `2` bottom, `4` left, `8` right edge of the zone.
    * Player (`Camera_ClampPlayerToScreen`): `0x10` y >= camera y + 16, `0x20` y <= camera y + 160, `0x40`
      x >= camera x + 8, `0x80` x <= camera x + 232.
    * Ids in the data: 0..15, 19, 29, 31, 43, 66, 68, 70, 131, 136, 138. Bits above `0x80` are never set.
* **Wall / map-surface records (group 5)**, `WallList_Build`, record 0x38 bytes:
  * Record fields: `+8` flags, `+0xC` object type, bounds `+0x10..+0x1C`.
  * Heights in 8.8; z grows upwards (altitude, as used by `MapSurface_Sweep`):
    * `+0x20` z0 = `-entry +0x12` (the top at the first vertex).
    * `+0x24` = z0 + 2 * `entry +0x14` (highest point of a sloped top; equal to z0 = flat).
    * `+0x28` = z0 - 2 * `entry +0x16` (bottom).
    * Sloped tops get a plane normal in `+0x2C..+0x34` (`FixedSqrt`).
  * **Point `dz`** (s8, 2-px steps): the height step along the polygon. Edge `+0x20/+0x24` = vertex z.
    `MapSurface_HeightAt` interpolates it for `MapSurface_FindHeightBelow` (craft shadows).
  * `MapSurface_Sweep` treats a surface as a prism from bottom to top. Rising through the bottom: contact 8. At or
    below the top: put on the top, contact 1.
  * **In every version every height and every dz is 0**, so all surfaces are flat at z 0.
  * Flags:
    * low byte = edge mask (always `0xFF`);
    * `0x1000` = edges block movers in `MapSurface_Sweep`;
    * `0x200` = disabled (`MapSurface_Enable`/`Disable`);
    * `0x100` = surface, set by the builder for every type but 0x10;
    * `0x2C00` copied to edges like terrain.
  * Wall types:
    * **0x10** (`0x10FF`, always on): the world-map shores/river banks and the Cobra Track banks.
    * The others start disabled (`0x12FF`):
      * 0x14: boat (`MapBoat_EnableWalls`);
      * 0x15: hovercraft (`MapHovercraft_EnableWalls`);
      * 0x16: Kong on foot (`WorldMapKong_EnableWalls`; `WorldMapKong_DisableWalls` on boarding);
      * 0x1A: after the volcano rises (`WorldMap_EnableVolcanoWalls`);
      * 0x1B: `WorldMap_EnableCoverWalls` (flag 0x70);
      * 0x11: no data, no code (the wall code compares only 0x10, 0x14-0x16, 0x1A and 0x1B; 0x11 would be built as a
        surface like the others). All lists in all versions hold only types 1, 3-5, 7, 0xA, 0xE-0x10, 0x12-0x17, 0x19-0x1B.
  * **EU/JP only**: `MapSurface_Sweep` skips edges with `0x800` unless the mover's `+0x10` has `0x800`.
    `FunkyHovercraft_Init` sets mover flags `0x2008FF` (US `0x2000FF`), and four islands in Cobra Track 1 carry
    `0x18FF`. So in EU/JP those islands block only Funky's hovercraft. US and the prototype have `0x10FF` there
    and no such test.
* Per-version entry counts (types 1/3/4/5/7/10/14/15/16/18/19/20/21/22/23/25/26/27):
  * US: 3148/20/105/38/217/1270/37/39/121/3/10/2/2/3/37/6/1/1.
  * EU = JP: terrain 3184, camera zones 1272, walls 125. Everything else as US.
  * Prototype: terrain 3309, type 7 220, camera zones 1261, hop zones 36, type 0x17 36, type 0x19 5, walls 125.

#### Map data (type 7), details

* Links are **indices among the entries of the same type** (`MapData_GetLink` `0x08005B58`: the type's first entry +
  link * entry size). -1 = none.
  * The backgrounds overlay in `extract_backgrounds.py` uses the link as an index into the whole list. That is only
  right for the type that comes first in the file.
* Readers were found by scanning the type argument of `MapData_FindById`/`GetFirst`/`GetCount`/`FindNearest`,
  `PathFollower_Init` and `MapNav_Init`.

| type | size | id | links | used by / where |
|---|---|---|---|---|
| 0 | 16 | world-map node id (same ids as the `WorldMapNode_Find` tables); 0 = a bend of a path | 4, undirected path graph (not the d-pad directions) | `MapWalker`/`MapNav`, `MapData_SearchPath`, `WorldMap_OpenPath`/`RevealPath`, `WorldMapKong` cannon/hut states (ids 0x23, 0x24, 0xF), vehicle `Spawn`/`ReturnToDock`, `WorldMapKong_StateRideCableCar` (nearest). All 10 map rooms |
| 1 | 10 | path start (>= 0) or -1 for later points | 1 = next point | `PathFollower` paths: `Kopter_Init`/`StateFollowPath` (placement `+0xA`), `SwoopySpawner_Update`/`Swoopy_SpawnOnPath`, `UnusedPathCritter_Init`. Also `LogoIntro_SetCameraPoint` (camera goals, Diddymask Frontend ids 0-3) and `RoomFxUnused_Frame` (path 0; Surf's Up carries 48 points for this unregistered effect). Buzzer Barrage, Pot Hole Panic, Swoopy Salvo and its BR2; Cliffside Blast has one stray point |
| 2 | 10 | checkpoint number | 1 = other end of the checkpoint line | race checkpoint lines: `MapLine_IsCrossed`, `MapLine_GetDistance`, `Craft_AiFollowCheckpoints`, `FunkyBoat_CrossedFinishLine`, `FunkyTurboSki_UpdateRace`, `FunkyEnemyBoat239_Init`. Cobra Track 0 and 3. The overlays show bank-to-bank lines across the river |
| 3 | 4 | none: `{s16 type, s16 x}` | none | plane-swap markers: `Room_IsPlaneSwappedAtX` (odd count left of x), `Actor_ClampToPlaneMarker`. Rocket Barrel Ride, Tracker Barrel Trek, Barrel Drop Bounce (and their bonus rooms), Squirt's Showdown |
| 4 | 10 | path start / -1 | 1 | `Platform344_Init`/`StartPath` (`MapNav`): the Rocket Rush pad path |
| 5 | 10 | path start / spot id | 1 | world-map actor paths and spots. `MapCableCar_Init` (Razor Ridge, placement `+8`), `MapKRoolHovercraft_Init` and `MapBananaQueen_Init` (path 0), `BoomerFuse_Init` (path 0, main map), `KremwoodMapLog_StateInPlace` (id 1). EU/JP Cobra Track 1: 4 raider-boat escape points (`FunkyRaiderBoat_StateFlee`, EU/JP only) |

* Version differences: only EU/JP Cobra Track 1 has map data (type 5). In the prototype, Kaos Kore has 27 type-0
  points instead of 29 and Cobra Track 3 has 83 checkpoint points instead of 89.

## Backgrounds

`tools/render_bg.py <ver> <record|name|--all>` renders every layer of a level record, plus a composite, to PNG.

* **Palette**: level record `+0x08` is an index into type 0. Type-0 directory values:
  * plain offset: either 32 bytes of raw colours (one 16-colour bank), or a packed **palette set**:
    a normal compression header (LZ77 / static Huffman...) whose size is a multiple of 512, i.e. N x 256-colour palettes;
  * `0x80000000 | entry << 8 | n`: **sub-palette n** (512 bytes = 256 colours) of packed set `entry`.
  * Example: entry `0x16F` = LZ77 set of 16 palettes; records use `0x16F` (SPRITE GRID, sub 0), `0x170`
    (Lakeside Limbo -> `0x80016F01`, sub 1), `0x171` (Doorstop Dash, sub 2)...
* **Fours** (type 2): `u16 header = 0x8000 (wide) | 0x4000 (byte map) | count`; metatiles are **3x3 tiles (24x24 px)**.
  The two flag bits are independent.
  * not wide: `count x 9` GBA tile entries (u16: tile 0-9, hflip 10, vflip 11, palette 12-15).
  * wide (`0x8000`): `u16 tile[count*9]` followed by `u8 attr[count*9]` (attr = high byte of a GBA entry:
    hflip `0x04`, vflip `0x08`, palette `0xF0`). Used when a layer has more than 1024 tiles: the streamed main layers
    (e.g. Main World Map 6233 tiles) and full-screen artwork such as `HEROPAGE 1-3` (1793 tiles).
  * byte map (`0x4000`): the map uses 1-byte metatile indices.
* **Map** (type 3): `u16 width, u16 height` in metatiles, then `width*height` indices (u8 when the fours
  have flag 1, else u16), row-major. Sizes are rounded up to 4 bytes.
* **Chars** (type 4): plain 4bpp tiles, indices relative to the layer's own chars.
* Layer blocks 0/1 of levels usually share fours+chars with two different maps (the main play layer and
  a second layer); blocks 2/3 are parallax/backdrop layers. The renderer draws block 3 at the back.
* Layer block fields after the three resource ids, from `LoadBackground` (US `0x0800FD98`) and `Background_Init`
  (`0x0800F8E0`) [ROM]:
  * `+6` flags, copied to the layer's `+0x2A`: 0x100 text layer, 0x200 off, 0x8 static, 0x40 no scroll-register writes
    (scroll driven by the room effect);
  * `+8` u8 **BG priority** (layer `+0x2D`), so layers are drawn by (priority, BG number). Drawing by number alone hid
    the title screen's islands behind the sea;
  * `+0xA` u16 **scroll ratio** (8.8; 0x100 = moves with the level, 0 = fixed), `+0xC`/`+0x10` s32 **x / y offset**
    in pixels, copied to `+0x30`/`+0x34`/`+0x38`. Only `Camera_Update` (`0x08000510`) reads them:
    scroll = (camera × ratio >> 16) + offset + effect offset (`+0x3C`/`+0x40`, set by room effects). Checked in the
    emulator on Doorstop Dash BG3 and the title screen.
  * More layer flag bits: 0x2 / 0x4 stream columns / rows, 0x10 / 0x80 select a wide / tall BG size.
  * No game BG layer is 8bpp (`BgLayer_WriteBgCnt` never sets BGCNT bit 7); the only 8bpp graphics is the
    Swanky's Dash bitmap floor.
* **The magenta on the world map is not a palette cycle**: the chars hold placeholder tiles where tiles are
  animated, and `BgTileAnim` sets copy the real frames in [ROM]:
  * set `{u32 n, ptr entry[n]}`, entry `{u16 first tile, u8 tiles, u8 frames, ptr frame[frames]}`, 32 bytes per tile
    per frame, tile index relative to the layer's chars (`BgTileAnim_Register` `0x08016008`, `_SetFrame`
    `0x0801609C`, `_Advance` `0x08016128`);
  * no timing in the data: the code calls `BgTileAnim_Advance(entry, speed, layer)` every frame with an 8.8 speed.
    Snow 0x80 (`RoomFxSnow_AnimateBg1Tiles`); world maps and Funky's game 0x20 (each entry starts 16 positions later);
    Ripcurl Reef 0x18-0x3C per entry (`RoomFxRipcurlReef_VBlank`); the Konveyor set's speed comes from the level state
    (`gLevelState +0x50/+0x52`);
  * five sets in retail (snow, world map, Ripcurl Reef, Konveyor, and one with no code reference, `gUnusedTileAnim`,
    4 entries × 9 tiles × 16 frames); the prototype has no Konveyor set.
* Other palette effects are computed in code, not table-driven: brightness flashes (Lightning Lookout, Floodlit Fish,
  Stormy Seas), cross-fades (`RoomFxSnow_GetAltPalette` maps US palettes 0x173/0x18A/0x18E to 0x174/0x18B/0x18F; the
  Knautilus world-map event fades to 0x1B4), and HDMA gradients (`DepthGradient_Init`, `LogoIntro_InitGradient`).
* **Swanky's Dash floor** (`SwankyDashArm_DrawFloor` US `0x080DCFE0`): a 240×160 mode-4 tunnel. A 76800-byte table
  gives `{depth, angle}` per pixel and the texel is `tex[((depth + distance) & 255) * 256 + ((angle + rotation) & 255)]`
  from the world's 256×256 type-9 texture.
* **Fonts** (`GetFont` `0x080DD828`, `gFontTable`): descriptor `{s16 glyph w, line h, cell h, accent rows, ?, ?, ?,
  tiles per glyph; s16 chars id @+0x10; s16 text-sprite palette id @+0x12; ptr char map @+0x14}`; `+6` accent rows
  (an accented base is drawn this much lower), `+8`/`+0xA` accent y over a lower-case / capital base, `+0xC` first row
  of the accent inside its glyph; the char map gives `{u8 glyph, u8 accent, s8 width, 0}`
  per code from 0x20, the accent glyph ORed over the base. 4 fonts in US/EU/prototype, 6 in JP (4/5 are kana).
* Known gaps: blending and HDMA are not modelled (shadow and light-ray layers render opaque), parallax composites are placed from the scroll ratio and
  offsets for one camera position (approximate), and sprites (title logo etc.) are not part of BG data.

Proof for types 2/3/4: the developer log's sizes match exactly. For example, Warning Page layer 0
(`fours layer 0:1172`, `chars, size:368, 0x2e00`, `map layer 0 size :76`) = type 2 #93 (1172 bytes),
type 4 #98 (`0x2E00`), type 3 #370 (76). All eight figures for Barrel Drop Bounce match too.

## Debugger leftovers at the end of the ROM

The cartridge bus mirrors a 16 MiB ROM, so `0x09FDxxxx`/`0x09FExxxx` read file offsets `0xFDxxxx`/`0xFExxxx`.

* **`0x09FD0000`: AGBPrint log buffer with a real developer debug log.** This is Nintendo's AGBPrint
  buffer address (struct at `0x09FE20F8`, protect at `0x09FE2FFE`), and the debug module below references
  exactly those addresses. US (954 bytes) and EU (2214 bytes) still contain the text printed during a
  test session; JP's buffer is blank (`FF`). Excerpt (US):

  ```
  ===========================================
  DK3 START
  ===========================================

  EEPROM SIZE: 512
  EEPROM SAVE SIZE: 120 *3
  EEPROM GLOBAL SIZE: 136
  EEPROM TOTAL USE: 496

  NEW BACKGROUND :206 Warning Page
  fours layer 0:1172
  chars, size:368, 0x2e00
  ...
  Background type: DM_1024
  ...
  NEW BACKGROUND :28 Barrel Drop Bounce
  fours main layer :8240
  char data : 59040
  ...
  Background type: DM_DLOAD_2_LAYERS
  ```

  * Save layout: **4 Kbit (512-byte) EEPROM; 3 save slots x 120 bytes plus 136 bytes of global data = 496 bytes used.**
  * The numbers after `NEW BACKGROUND` are level-table record indices (206 = Warning Page and 28 = Barrel Drop Bounce
    in US; the EU log loads 241 Warning Page, 200 Diddymask Frontend, 167 Title Screen, 189 FRONTEND, 11 Springin' Spiders).
* **`0x09FE0000`-`0x09FE4000`: a debugger monitor module.** ARM/Thumb code linked to run at `0x09FE0000`.
  It starts with an ARM branch vector table (4 x `b 0x09FE0040`), uses `0x09FE2xxx` as work RAM and handshakes
  through `0x09FE20F8`/`0x09FE2FFE`. The game code never calls it with `BL`. It differs byte-for-byte between
  the three versions, because its work area holds runtime state. This looks like the development hardware's monitor
  stub, left in the dumped image. The exact tool (for example IS-AGB) is not confirmed.
* `0x0FFF000`-`0x0FFFEFF` (file offset): about 3.8 KB of mostly-zero data that differs per version. Probably also
  debugger work RAM. Not identified.

## Prototype (A5NE, cartridge dated 2005-05-06)

Possibly the E3 2005 demo (E3 2005 was 18-20 May). Not confirmed. sha1 `6e4855197b7deffd089dfde46875bebdc4739fa2`.

* Game code **`A5NE`** (retail US is `BDQE`). Same crt0; `main` is also at `0x08000260`, but the compiler
  allocated registers differently.
* Only about 46% of functions match retail by exact fingerprint (`tools/funcmatch.py us e3`), against about 80% between the retail versions.
* Has the same `0x09FE0000` debugger module, but **no debug log** in the AGBPrint buffer.
* **Level table: 239 entries.**
  * Record 206 is **`NOT USED`**; retail reuses it as `Warning Page`.
  * **`Cranky's Dojo 9` does not exist yet.**
  * `BR2 Barrel Shield Bust Up` asks for **15** items in the prototype and **10** in retail.
* **Music: 32 songs (retail 31), 250 tracks (retail 238).**
  * Prototype song **13 (12 tracks) was cut**, and no level uses it. Every song from 14 up moves down by one in retail.
  * Songs 6, 12, 21, 22, 27 and 31 have different sequence data from their retail counterparts
    (earlier arrangements, or different tunes).
  * Stampede Sprint uses prototype song 27; retail uses song 10.
  * Cobra Track 0-4 and End Sequence have **no music** (`-1`) in the prototype.
* Resource archive: same format, same compression methods. Every entry decompresses correctly.
* **Poisonous Pipeline crashes this build on load: SOLVED (stack buffer overflow).** See the section below.

## Prototype crash: Poisonous Pipeline (stack buffer overflow)

Reproduced in mGBA with `tools/mgba_harness`. The room load was redirected to record 49, see the harness README.

**Chain** (prototype addresses; retail US in brackets):

* `Room_LoadType6` `0x08006624` [`0x08006654`] loads the room's **type-6 region list** (record `+0x0C`; 121 entries
  for Poisonous Pipeline). It is called on every room entry (6 call sites).
* `Room_BuildCellLists` `0x08006398` [`0x080063C8`] then calls `CellList_Query0` `0x0800631C` [`0x0800634C`] for each entry.
  `CellList_Query1`/`Query2` (`0x08006330`, `0x08006364`) use the same pattern.
* `CellList_Query*` reserves a stack list: `sub sp,#0x104` = u32 count + **64** cell pointers.
* `CollectGridCellsInBox` `0x08006280` [`0x080062B0`] turns the entry's box (shape index = `hw[0] >> 11`, table
  `0x08730568`, converted to grid cells by `0x08017618`/`0x08017638`) into a list of cell pointers
  (`0x08017658`). **It never checks the list size.**

**Fault:** seven entries in Poisonous Pipeline's list each cover **72 cells**:
`0800 00E9 xxxx 00B9` with x = `0x06D 0x1ED 0x426 0x4EC 0x5A8 0x66D 0x72D` (shape 1, 233, y = 185).
The other 114 entries cover 1-4 cells. Entry 64 of the list lands on the saved LR (`0x03007EA4`). It holds an
EWRAM cell pointer (`0x0200D04C`), so `pop {r1}; bx r1` jumps into EWRAM in ARM mode and runs data as code.
mGBA stops at `0x0200D070` (invalid opcode); on hardware the game crashes.

**Retail fix:** Rare fixed it twice:

1. all three `CellList_Query*` buffers became `0x124` bytes = **exactly 72** entries;
2. the seven entries were changed to `1000 00C9 ...` (shape 2, 201).

The rest of the type-6 list was also adjusted (111 bytes differ).

**Patch:** `patches/proto_poisonous_pipeline_fix.ips` (built by `tools/make_patches.py`) applies the retail buffer
size to the prototype (6 halfwords). Verified in the harness: the same redirect no longer overflows or crashes.
A full playthrough of the level with the patch has not been tested.

Side findings from running the prototype:

* `0x08073860` writes through a null pointer every few frames on the world map (`Store32` to `0x28`). It is harmless
  on hardware.
* `EnterWorldMapRoom` `0x0808A118`:
  * stores the room in `0x0300031C` and calls `LoadBackground`;
  * then calls `0x08083154(room)`, which builds the room state at `*0x0300039C` (`+6` = room id);
  * then calls `Room_LoadType6(+0x0C)`, `Room_LoadObjectList`, and `Room_LoadType7(+0x0E)` (world-map data, type 7).

## System architecture (main loop, frame, input, save)

* **Boot:** `crt0` → `main` → `GameMain`. `GameMain` does the following in order:
  * sets WAITCNT = `0x4014`;
  * `InitSystem` (`ClearWorkRam`, ...), `InitHeap`, `SoundInit`, `InitInterrupts`;
  * `SeedRandom(0x3407C7A5)`, `InitKeys`, two more init routines;
  * `GameLoop`.
* **`GameLoop`** (US `0x080A59A0`) runs the per-frame work:
  * `AdvanceFrame` (frame counter + `WaitForVBlank`);
  * the BG/object/sound updates and `ResetBlendRegs`.
  * It then takes `gNextGameMode` (`0x030002EC`, -1 = none). For modes 0-13 it calls an `EnterGameMode<N>`
    handler through a jump table, and stores the mode in `gGameMode`.
  * The handlers set up a kind of screen: `LoadBackground` plus the type-5/6/7 room loaders, and sometimes a song.
  * Game modes, identified in the emulator by forcing each one (see below):

    | mode | handler | what it is |
    |------|---------|------------|
    | 0 | `EnterFrontend` | title, menus, name entry, pause/inventory screen, Brothers Bear huts and shops |
    | 1, 2 | `EnterLevel` | normal rooms/levels (a level room requested with any mode is redirected here) |
    | 3 | `EnterGameMode3` | loads the room in `0x030003BC`; shows SPRITE GRID when that is 0 |
    | 4 | `EnterWorldMap` | world map |
    | 5 | `ReturnToWorldMap` | world map + song request |
    | 6 | `EnterGameMode6` | Cobra Track rooms are redirected here (probably Funky's minigames); crashes when forced without setup |
    | 7 | `EnterSwankysDash` | Swanky's Dash |
    | 8 | `EnterCrankysDojo` | Cranky's Dojo minigame |
    | 9 | `EnterBananaBirdCave` | secret Banana Bird cave (crystal sequence) |
    | 11 | `EnterGameMode11` | redirected by room type (hut -> 0, Cobra Track -> 6) |
    | 12 | `EnterCredits` | credits ("DONKEY KONG 3 TEAM GBA") |
    | 13 | `EnterAllTimeGreats` | "ALL-TIME GREATS" ranking |
* **Forcing a room and mode (US):** from the world map, write the room index to `gCurrentRoom` (`0x0300025C`, u16) and
  the mode to `gNextGameMode` (`0x030002EC`, u32).
  * The mode decides the game logic and overlay; the room decides the background and objects.
  * Mismatched pairs give combinations that cannot happen in normal play, e.g. the credits, the Banana Bird cave intro
    or the ranking screen over Cranky's dojo.
* **VBlank:** `IrqVBlank` does the following:
  * increments `gVBlankCount`;
  * runs `SoundVBlank` (mixer buffer flip + FIFO DMA restart) unless `gSoundVBlankDisabled`;
  * calls `gVBlankCallback`;
  * acknowledges the IRQ and sets `gVBlankFlag` for `WaitForVBlank`.
* **Input:** `UpdateKeys` stores `gKeysHeld`/`gKeysNew`. Holding **A+B+START+SELECT** soft-resets
  (`Bios_SoftResetWithRamReset`) unless `gSoftResetDisabled` is set.
* **Save:** Nintendo's **EEPROM_V124** library (`EEPROMConfigure`, `EEPROMRead`, `EEPROMWrite1_check`, ...,
  US `0x080DD948`-`0x080DDCCB`). It is configured for the 4 Kbit chip (`gEepromType4K`).
  * The game's `SaveWriteBlocks` / `SaveReadBlocks` move data in 8-byte EEPROM blocks.
  * The layout is 3 slots x 120 bytes + 136 bytes of global data (debug log).
* **Save format** (4 Kbit EEPROM = 64 blocks x 8 bytes, 496 bytes used):

  | bytes | EEPROM blocks | content |
  |-------|---------------|---------|
  | 0-119 | 0-14 | slot 1 (0x78 bytes) |
  | 120-239 | 15-29 | slot 2 |
  | 240-359 | 30-44 | slot 3 |
  | 360-495 | 45-61 | global data (0x88 bytes) |

  * Each slot has a **u16 checksum at `+6`**, the sum of the halfwords at `+8..+0x77` (`SaveSlot_Checksum`).
    The global block is checked the same way.
  * Erasing fills a block with `0xEE`.
  * Writes are wrapped in `SaveIo_Begin`/`SaveIo_End`: interrupts off, the sound mixer halted, and a 30-frame wait
    after the write.
  * The slot being played is in `gCurrentSaveSlot` (`0x03000F64`; its slot number at `+0x7C` is not saved). The global
    data is in `gGlobalSave` (`0x03000EDC`).
  * **Slot fields.** `SaveSlot_Unpack` / `SaveSlot_Pack` copy between the slot and `gGameState` (`0x03000440`):

    | slot | size | game state | meaning |
    |------|------|------------|---------|
    | `+0x00` | 4 | n/a | signature `"D315"` (global block: `"G315"`) |
    | `+0x06` | 2 | n/a | checksum |
    | `+0x08` | 1 | `+0x14` | probably the **lead Kong** (1 on a new game; read by `EnterLevel` and the player classes) [tentative] |
    | `+0x09` | 3 | `+0x0C` | **player name** (default `"DKC"` [emulator]) |
    | `+0x0C` | 4 | `+0x08` | ? |
    | `+0x10` | 1 | `+0x00` | ? |
    | `+0x11` | s8 | `+0x18` | **lives** (5 on a new game) [emulator: in-level pause shows the poked value] |
    | `+0x12`, `+0x14` | 2 + 2 | `+0x7A`, `+0x7C` | ? |
    | `+0x16` | s8 | `+0xE4` | **world-map location** (read by `EnterWorldMap`) |
    | `+0x17` | s8 | `+0xE8` | ? |
    | `+0x18`, `+0x1C` | 4 + 4 | `+0xEC`, `+0xF0` | ? |
    | `+0x20`, `+0x22` | s16 + s16 | `+0xFC`, `+0x100` | **Kong position on the map** (pixels, expanded to 24.8) |
    | `+0x24`-`+0x2F` | | `+0xCC`-`+0xDC` | ? (vehicle/map state?) |
    | `+0x30`, `+0x32` | 2 + 2 | `+0x94`, `+0x98` | ? |
    | `+0x34` | 1 | `+0xA4` | **Bear Coins** (count) [emulator] |
    | `+0x35` | 13 | `+0xA5` | **Bonus Coins**, one bit each (98) [emulator] |
    | `+0x42` | 6 | `+0xB2` | **DK Coins**, one bit each (46) [emulator] |
    | `+0x48` | 1 | `+0xB9` | ? |
    | `+0x49` | 1 | `+0xB8` | probably **Krematoa cogs** (bits; shown in the pause-screen cloud) [emulator, tentative] |
    | `+0x4A` | 15 | `+0xBA` | **progress flags** (120 bits, `GetGameFlag`) |
    | `+0x59` | 14 | `+0x80` | **level status**, 2 bits x 55 levels (`55 55 ... 15` on a new game) [emulator] |
    | `+0x67`, `+0x70` | 9 + 8 | `+0x164`, `+0x1A4` | ? |

  * **Global block fields** (`GlobalSave_Pack`, US `0x080A5F74`; `gs` = `gGameState`):

    | global | size | source | meaning |
    |--------|------|--------|---------|
    | `+0x00` | 4 | n/a | signature `"G315"` |
    | `+0x06` | 2 | n/a | checksum |
    | `+0x08` | 1 | `gLanguage` (`0x0300101C`) | **language** (text bank index; EU 0-4) |
    | `+0x09` | 3 | `gs+0x10` | ? |
    | `+0x0C`, `+0x0E` | 2 + 2 | `gs+0x216`, `gs+0x218` | probably **music / SFX volume** (0x100 by default) [tentative] |
    | `+0x10` | 1 | `gs+0xC9` | ? (cleared with the language by the defaults routine) |
    | `+0x11` / `+0x2C` | 9 x 3 / 9 x 1 | `gs+0x140` / `gs+0x15B` | 9 records: 3-letter name + value. 9 matches the nine Cranky's Dojo rooms [tentative] |
    | `+0x35` / `+0x4D` | 8 x 3 / 8 x 1 | `0x030005C4` / `0x030005DC` | 8 records: name + value. 8 matches Swanky's World 1-8 [tentative] |
    | `+0x55` | 4 x 3 | `0x03000600` | 4 names. 4 matches Funky's four challenges [tentative] |
    | `+0x61`-`+0x63` | 3 x 1 | `gs+0x1CC/0x1D0/0x1D4` | ? |
    | `+0x64` | 4 | `gs+0x1D8` | ? (perhaps Brash's Riverside Race record) |
    | `+0x68` / `+0x78` / `+0x82` | 5 x 3 / 5 x u16 / 5 x 1 | `gs+0x1EC` (stride 4) / `gs+0x200` / `gs+0x20A` | 5-entry high-score table (name, score, extra) |

    `GlobalState_SetDefaults` (US `0x080A3B94`) sets the language to 0, both volumes to 0x100 and `gs+0xC9` to 0.

    Method for the counters: write a value into the field from a world-map save state, open the pause screen, and
    diff against an unmodified run. Fields that do not show on the pause screen (lives, the `?` rows) still need
    in-level tests.
* **Data symbols:** symbols whose comment starts with `data` (e.g. `gLevelTable`, `gKeysHeld`) are written to
  `asm/<ver>/data_syms.inc` and used by name in literal pools. RAM symbols differ per version.
  `tools/symbols.py port` carries them over by pairing literal pools of functions matched in both versions.
* **Local symbols:** a comment starting with `local` names an address inside a function (an epilogue or label that
  other code reaches with a long `bl` used as a jump). `tools/gen_asm.py` emits it as a plain label, not a function
  entry, so it does not count as a function in the progress table.

## Actor (object) system

* **`gActorClasses`** (US `0x086F45D4`; EU/JP same layout; prototype has only **365** classes): 373 records of 28 bytes:
  `{u32 class id, s32 ?, u32 ?, init, update, destroy, u16 placement-entry size, u16 allocation size}`.
  The classes use about 900 distinct callback functions, roughly a fifth of all code.
* **Placement lists** = archive **type 6** (level record `+0x0C`), previously called "region lists":
  * `u16 count`, then entries of `{u16 flags, u16 class, s16 x, s16 y, class-specific...}` sized by the class record.
  * `flags >> 11` picks a box shape (`gBoxShapeTable`). `Room_BuildCellLists` registers each box in the grid cells
    it covers (this is where the prototype overflowed in Poisonous Pipeline: seven class-233 entries covering 72 cells).
  * Flag `0x0008` is set by `Actor_MarkPlacementDone` so that an actor doesn't respawn.
  * **Streaming (spawn/despawn).** `Actors_UpdateStreaming` runs every frame:
    * `Placements_SpawnInRange` queries the grid cells around the screen. It spawns each entry whose flags have neither
      0x08 (done) nor 0x10 (already spawned) and whose `BoxShapeN_PlacementInRange` test passes.
    * `Actors_DespawnOutOfRange` destroys actors whose `BoxShapeN_ActorInRange` test fails. The shape is actor
      `+0x1A`, copied from `flags >> 11`. Clearing 0x10 lets the actor respawn later. Entries with flag 0x20 form a
      group (id at `+8`) that leaves together.
    * Each of the 17 shapes has three functions: placement test, actor test, bounds for the grid cells (tables at
      US `0x086F3EB4`, `0x086F3EF8`, `gBoxShapeTable`).
    * Shapes: 0 never active, 1 always active, 2 the screen ±40 px horizontally / ±80 px vertically (4156 of the
      5440 US entries), 6 the screen ±8 px, 16 the screen ±360 / ±240 px...
    * **The prototype has only 16 shapes.** Shape 16 is new in retail and used only by class 43, the "No Animal"
      sign (34 entries), probably so that signs stay loaded further away. Shape 6 also differs slightly. The
      prototype lists use no shape 6 or 16 entries and 60 more shape-1 (always active) entries.
  * `tools/actors.py <ver> [--by-class]` lists the classes per room, or the rooms per class (`docs/actor_classes_us.txt`).
* **Runtime:**
  * Actors are in a doubly linked list `gActorList` (`+0x60` next, `+0x64` prev).
  * `Actor_Spawn(class, x, y)` = `Actor_Alloc` + class init + `Actor_IsValid`. `Actor_SpawnFromPlacement` does the same
    for a placement entry and keeps a pointer to it at actor `+0x14`.
  * `UpdateAllActors` calls `Actor_Update` on each actor (class update, with `0x800` set while it runs). `Actor_Destroy`
    is deferred (`0x1000`) during an update.
  * While `gGamePaused` is set only classes 10-13 update. While `gActorFreeze` is set only classes 1-2, 0x2F, 0x33-0x35
    and 0xAC update (probably the players).
  * Actor fields so far:

    | offset | field |
    |--------|-------|
    | `+0x00` / `+0x04` | x / y in 24.8 fixed point |
    | `+0x10` | flags |
    | `+0x14` | placement entry |
    | `+0x18` | s16 class |
    | `+0x1C` | **animation channel** (0x38 bytes: script, frame, scale, links; owns a hardware sprite at `+0x2C`; `AnimChannel_SetScript(channel, script, speed)`) |
    | `+0x5C` | current **state routine** (function pointer) |
    | `+0x60` / `+0x64` | list links |
    | `+0x68` | **hitbox**, initialised from the class's default box (class record `+0x08` -> `gHitboxDefs`) |
    | `+0x80` | **collision node**: links actor + hitbox; `CollisionNode_Register(node, group)` puts it on `gCollisionList`, e.g. group `0x1B` for KONG letters |

  * Animation banks are archive type 1. `AnimBank_Load` unpacks compressed banks to RAM once
    (`gLoadedAnimBanks`); stored banks (`0x00`/`0x40`) are used directly from ROM.
    Bank format (`tools/anims.py` parses all banks in all four versions and renders assembled frames):
    * bank: `+2` u8 animation count, `+8` u32 offset of each animation;
    * animation: `+0` u8 frame count, `+1` u8 ?, `+2` u16 total tiles; from `+4`, one 8-byte record per frame plus
      one closing record: `{u16 graphics offset, u16 piece list offset, u16 piece count, u16 tile bytes}`
      (offsets from the animation start; the closing record gives the end offsets). A frame's graphics may be an
      archive blob (e.g. `0x30` RLE) when its span is shorter than "tile bytes".
    * piece (= one hardware OBJ): `{s8 dx, s8 dy, u8 tile count, u8 shape << 2 | size}`. **dx/dy accumulate**:
      each piece is placed relative to the previous one, the first relative to the sprite origin. A horizontally
      flipped sprite subtracts dx. Tiles are consecutive in the frame graphics (4bpp, 1D mapping).
    * No frame durations are stored in the bank. The sprite keeps its frame position as 8.8 at `+0x16`.
    * `Sprite_Draw` (US `0x0800B190`) selects the OAM builder from the sprite's 8.8 scale at `+0x18`/`+0x1A`:
      * scale 1.0×1.0 (`0x01000100`) -> `Sprite_BuildOam` (plain OBJs);
      * both scales ≤ 1.0 -> `Sprite_BuildOamAffine`;
      * scaled above 1.0, or `+0x1E` set -> `Sprite_BuildOamAffineBig`.
    * Bank header: `+0` u16 **default palette** (an archive type 0 index), `+4` u16 OBJ VRAM tiles to reserve.
    * Across all 1788 banks of the four versions a piece's tile count is always w×h/64 and its attr byte only uses
      bits 0-3: **pieces carry no flip bits**. `Sprite_BuildOam` (US `0x0800A188`) flips the whole sprite from sprite
      flags bits 0/1, mirroring each piece; `AnimChannel_Draw` (`0x0800CB04`) mirrors the channel offset.
  * **Animation scripts** (frame timing lives in code-referenced scripts, not in the banks) [ROM]:
    * 8-byte script `{u16 anim, s16 length, u8 *frames}`, one frame index per step. `AnimChannel_SetScript`
      (US `0x0800D05C`, stops at the end and returns 1) and `AnimChannel_SetScriptKeepTime` (`0x0800CFD0`, loops)
      advance the 24.8 script time (channel `+0x20`) by `speed * channel[+0x10] >> 8` once per game frame.
      `AnimChannel_Init` sets `+0x10` to 0x100, so a step lasts **256/speed frames**; the speed is the call's third
      argument (commonly 0x20-0x100). Durations are run lengths in `frames`, e.g. `{1, 12, [0,0,0,1,1,1,2,2,2,3,3,3]}`.
    * 12-byte multi-animation script `{s16 length, s16 length, u8 *frames, u8 *anims}`, played by
      `AnimChannel_PlayScript` (`0x0800D150`, one-shot) / `AnimChannel_PlayScriptLooped` (`0x0800D0E0`): each step sets
      both animation and frame (e.g. Dixie's idle with blinks at `0x086EDAB0`, 80 steps).
    * Without a script, `AnimChannel_Advance*` / `Sprite_AdvanceFrame*` add a speed to the 8.8 frame position (once,
      looped, ping-pong or over a range).
    * The scripts sit together at US `0x086EC3F8`-about `0x086F3500`, each frames array just before its struct:
      521 scripts in US/EU/JP, 519 in the prototype.
    * The 28 banks without graphics (US 76-103) are the text-sprite canvases listed in `TextSprite_PickSize`'s size
      table (16-byte entries, bank at `+6`); the glyphs are drawn at run time.
    * Alternate palettes the code applies with constant ids (examples): red Buzz 167, yellow Knik-Knak 180, Koco
      182/194, Nibbla 203/204, Lurchin 172/173, extra-life balloons 31/32 on bank 22, green banana 47. Banks 0/1 use
      palettes 14/15 (`PlayerKong_ApplyKongSprite`); these are the Kongs' own colours, and no Kong colour variants
      were found.
  * **OBJ palettes.** There are 16 hardware slots, each refcounted by palette id:
    * tables: `gObjPalIds` (u16 id per slot, 0xFFFF = free), `gObjPalRefs`, `gObjPalFlags`;
    * flag bits: 0 = follows fades/tints, 1 = fade-exempt, 2 = dirty;
    * RAM addresses: US/EU/JP `0x03000300`, `0x030002C0`, `0x03000330`; prototype `0x030003C0`, `0x03000380`,
      `0x03000440`.
    * `Sprite_Create(bank, palette)` with palette -1 uses the bank's default palette.
    * `ObjPalette_Acquire(id)` shares a slot already holding the id, or loads `GetResource(0, id)` into a free one.
      `ObjPalette_LoadSlot` keeps an expanded copy (`0x00BBGGRR` per colour) for fades.
    * `ObjPalettes_SetTint(r, g, b)` / `SetBrightness` rescale every slot that follows fades.
    * `ObjPalette_Flush` (VBlank) copies dirty slots to `0x05000200`.
    * `Sprite_SetPalette` changes a sprite's palette (`+0x12`; the slot is `+0x1C`).
    * Palette ids in `gPalFadeExempt` (`Palette_SetFadeExempt`) are kept at full brightness during fades.
  * **OBJ tile VRAM.**
    * Each sprite gets its own run of tiles: `ObjVram_Alloc(bank +4)`. Requests over 0x60 tiles and smaller ones
      are taken from opposite ends. On failure `ObjVram_Compact` runs and the allocation is retried.
    * Banks flagged in the per-bank byte table at `0x03000038` share one refcounted copy instead
      (`SharedTiles_Acquire/Release`, `gSharedTiles`: 10 entries).
    * `Sprite_Destroy` undoes all of this and returns the sprite to `gFreeSprites`.
  * **Motion helper** (`Motion_*`, a struct embedded in many actors):
    * `+0x28/+0x2A` target velocity, `+0x2C/+0x2E` current velocity;
    * `+0x24` gravity, `+0x26` max fall speed (default 0x600);
    * `+0x30/+0x32` deceleration (-1 = none);
    * `+0x34` speed scale (8.8; `+0x36` = its square);
    * `Motion_CanStopWithinX/Y` test whether v²/2a covers the remaining distance;
    * `Motion_InitFromPlacement` starts one of 6 movement types from a placement entry (`flags & 7`).
    * `SineOffset_Init/Apply` adds a sine bob to a coordinate.
  * The camera (`gCamera`, `0x030006A0`) is the screen's top-left in 24.8.
    `GetPositionalVolume` scales sound volume by `ApproxDistance` from the screen centre.
* **Partner Kong.** The lead Kong records a 0x3C-byte snapshot every frame (`Player_RecordActionAt`: position,
  action, animation, state routine, flags). They go into a ring of 50 (`gPlayerHistory`, 0xBB8 bytes).
  The partner replays them from `gPlayerHistoryRead`. When the writer catches up with the reader
  (`PlayerHistory_Advance`), or after a warp, `PlayerHistory_Resync` sets read = write.
  Prototype RAM: `0x03000900` / `0x030008CC` / `0x03000904`.
* **Terrain movement.** Actors move through a "mover" (`Mover_Init` / `Mover_Move`): the new position is swept
  against the terrain segments in `gTerrain`'s grid cells (`Terrain_Sweep`). Contact bits end up in mover `+0xC`.
  An optional flag clamps x to 10 px inside the level edges.
* **Identified classes.** The single source of truth is **`tools/actor_names.py`** (class -> name, and whether it was
  seen on screen or inferred). `python3 tools/actor_names.py` generates the callback symbols.
  * A callback is only named when every class sharing it has the same identity.
  * Variants with their own code get the class number, e.g. `Buzz77_Init`.
  * Method:
    * Candidates come from the room distribution (`tools/actors.py --by-class`).
    * `tools/mgba_harness/spawn_actor.py` spawns a real placement entry of the class next to the player and diffs the
      frame against a deterministic control run.
    * A batch run covered 229 classes: 175 spawned, 146 showed something visible.
  * Summary of identified classes (US numbering; EU/JP share it):
    * players 1/2;
    * items: balloons 4/9, KONG letters 10-13, Bear Coin 69;
    * barrels: Star 14, TNT 15, Bonus 16, Steel 17, plain 20/32, Switch 103, Ghost 180, Rocket 185, Enguarde 45,
      Fuel 343;
    * other objects: crates (Ellie 37, Parry 38), No Animal / No Nibbla / No Kroc / "!" signs (43, 184, 176, 174),
      level flagpole 50, platforms 127-131, Kong-Fused Cliffs fuse flame 179;
    * enemies: Bristles 74-76, Buzz 77-79/81, Skidda 86, Sneek 87-89 (+ Sneek wheel 117), Krumple 95, Klasp 96/97,
      Bazuka 98, Bazza 105, Re-Koil 111-114, Koin 115, Nid 123/124, Booty Bird 125/126, Koco 132 (red) / 133-134, Bounty Bass 142/143,
      Knik-Knak 137-139 (red) / 140 (yellow), Gleamin' Bream 144/145, Kuff 'n' Klout 154/156, Knocka 161,
      Kracka 162, Karbine 163/164, killer bees 169, Kroc's crosshair 175;
    * bosses: Belcha 244, Arich 202*, KAOS 249*, Kroctopus 294*, Barbos 267, Baron K. Roolenstein 258;
    * Rocket Rush rocket 342;
    * the hut/NPC actors 195-228, 283, 290/293 (spawning one opens its hut scene).

    (* = room distribution only.)
  * **Corrections from emulator checks:** class 184 is the "No Nibbla" sign, not the friendly Nibbla. The Nid is
    123/124, not 52 (52 is still unidentified).

## Camera

`gCamera` (US/EU/JP `0x030006A0`, prototype `0x030003E0`), positions in 24.8:

| offset | field |
|--------|-------|
| `+0x00`/`+0x04` | current top-left (what the BG scroll uses) |
| `+0x08`/`+0x0C` | previous frame's position |
| `+0x18`/`+0x1C` | framing target (from the target object at `+0x38`, or `gPlayerData` in style 8) |
| `+0x20`/`+0x24` | target top-left after centring and clamping to the `gBackground` size (`+0xC`/`+0x10`) |
| `+0x28`/`+0x2C` | extra offset in pixels (`Camera_SetOffset`) |
| `+0x30` | mode (`Camera_SetMode`): 0 off, 1-3 follow, 4 scripted |
| `+0x34` | style (`Camera_SetStyle`): changes the margins and look-ahead. For example, 9/10 widen the dead zone, 0xB shifts by ±0x28 with the facing direction (actor `+0x10` bit 0) |
| `+0x44` | tracking (`Camera_SetTracking`): 1 = jump to the target, otherwise ease towards it (`sub_08000B80`) |

* The target is placed 120 px from the left and 0x50 px from the top (0x62 in mode 3).
* `Camera_Init(mode)` snaps once and then switches to easing.
* Lead Kong pointers: `gPlayerActor` / `gPlayerData` (US `0x03000834` / `0x0300085C`; prototype `0x030008C4` /
  `0x030008EC`). The player block is 0x428 bytes, allocated by `PlayerKong1_Init`.
* The prototype's player block layout differs: the camera reads `+0xA4` where retail reads `+0xB0`.

## Hut dialogue

* `Hut_SayText(id)` = `Text_GetWithKongName(id)`, then `Hut_Say`.
  * `Text_GetWithKongName` replaces the `XXXXX` token (text 423) with "Dixie", "Kiddy" or "Kongs" (424-426).
  * It uses gGameState `+0x1B` (both Kongs) and `+0x14` (lead Kong; 1 = Dixie).
  * The prototype has these strings at 419-422.
* `Hut_Say` finds the hut's NPC actor (`Hut_GetNpcActor`: class from the table at `0x086F3D04`, indexed by the
  screen data `+0xC`) and its per-class speech anchor (`Hut_GetNpcSpeechPos`). It then opens a `DialogBox_Create`
  box, which fades in with BLDALPHA. `DialogBox_Update` runs its open / wait-for-keys / close states.

## Frontend screens (game mode 0)

`EnterFrontend` runs every menu-like screen from one table, `gFrontendScreens` (US `0x080E213C`, EU `0x080E3304`,
JP `0x080E3780`, prototype `0x080E0324`). Records are 28 bytes:

| offset | meaning |
|--------|---------|
| `+0x00` | u16 level-table room drawn as the background (`FrontendScreen_GetRoom`) |
| `+0x02` | u16 ? (0xFF, 0xBE or 0x96; the low byte is copied to `gFrontend+4`) |
| `+0x04` | u32 flags (0, 1 or 0x101) |
| `+0x08` | Init: called once by `Frontend_EnterScreen` |
| `+0x0C` | Draw: called every frame in all phases |
| `+0x10` | Update: called only while the screen is active (input handling) |
| `+0x14` | VBlank: installed as IRQ slot 0 with `SetIrqHandler` |
| `+0x18` | Exit: called by `Frontend_ExitScreen` |

The requested screen index is `gGameState+0x10E`. `gFrontend` (`0x03001234`, pointer) holds the active record at
`+0x18`, the phase at `+0x1C` (1 fade in, 2 active, 3 fade out), the next game mode at `+0x20` and its room at `+0x2C`.
Screens were identified by forcing each index in the emulator: break on `FrontendScreen_GetRoom` (US `0x080A2C58`)
during boot and replace r0 and `gGameState+0x10E`.

| # (US) | room | screen |
|--------|------|--------|
| 0 | Warning Page | Health and Safety warning (not in the prototype) |
| 1 | Diddymask Frontend | Nintendo/Rare logos through the diving mask |
| 2 | Title Screen | title ("PRESS START") |
| 3 | FRONTEND | main menu: Main Game / Extras |
| 4 | FRONTEND | Extras: Funky's Rentals / Swanky's Dash / Cranky's Dojo (prototype: "Funky's Challenge") |
| 5, 6 | FRONTEND | Select Save Slot (with Erase / Copy / Options) |
| 7 | FRONTEND | slot to erase [tentative; black when forced] |
| 8 | FRONTEND | "Are you sure you want to erase this saved game?" |
| 9 | FRONTEND | slot to copy [tentative; black when forced] |
| 10 | FRONTEND | copy result ("Copy failed!" / "Game copied!") |
| 11 | FRONTEND | erase all save data confirmation |
| 12 | FRONTEND | Single Player / Two-Player Team |
| 13, 15 | FRONTEND | text entry: ENTER NAME (13) and ENTER CHEAT (15) share one set of callbacks |
| 14 | FRONTEND | Options: Music Volume / SFX Volume / Cheats (EU: also cycles the language with Left/Right) |
| 16 | FRONTEND | save result ("Save successful.") |
| 17 | none (`0xFFFF`) | empty stub callbacks; crashes when forced |
| 18 | FRONTEND | Music Player (track names from text string 19) |
| 19 | Game Over Page | "Do you want to save?" after a game over |
| 20-38 | each hut room | Brothers Bear huts, Funky, Cranky, Wrinkly, Swanky, Banana Queen (one shared set of callbacks) |
| 39 | SAVE PAGE | pause screen: Save Game / Return to Game / Quit Game, with the collectibles grid |
| 40 | Game Over Page | GAME OVER |
| 41, 42, 43 | Cranky menu background | Cranky's Dojo: course select (9 worlds), record name entry, save result |
| 44, 45, 46 | funky backdrop | Funky's Rentals: Challenge 1-4 select, record name entry, save result |
| 47, 48, 49 | Swanky Backdrop | Swanky's Dash: world select (8 worlds), record name entry, save result |
| 50 | SPRITE GRID | **debug animation tester** (see below) |

* The minigame record tables in the global save (9 / 8 / 4 entries) match the Dojo's 9 courses, Swanky's 8 worlds and
  Funky's 4 challenges.
* **Regional difference:** US screen 49 (Swanky's save message) uses room 201 "Swanky Kong" as its background; EU and JP
  use room 231 "Swanky Backdrop" like screens 47-48.
* **Prototype:** 49 screens. It has no warning screen and no separate save-result screen (US 16). Its Dojo/Funky/Swanky
  save messages reuse the game-over save prompt's callbacks, and its Swanky save message uses room 199 "Cranky Interior".
  The Extras menu says "Funky's Challenge" instead of "Funky's Rentals".

### SPRITE GRID: leftover animation tester

Screen 50 uses room 0 ("SPRITE GRID", music 0). It is not reached by any menu. It draws a cyan grid with two copies of a
sprite from animation bank 0x139. `SpriteGrid_Update` reads the keys:

| keys | action |
|------|--------|
| A / B | next / previous step (0-256) |
| Up / Down | change the animation for that step (wraps at the bank's animation count) |
| Left / Right | change the frame for that step (wraps at that animation's frame count) |
| Start | toggle playback of the built sequence (`+0x274`) |

`GetAnimBank` (US `0x08009A48`) returns animation bank N (archive type 1), unpacked through the cache if compressed;
byte +2 is the number of animations and the first byte of each animation is its frame count. The tester is still in all
four versions (prototype screen 48).

## Text

* All game text lives in archive **type 8**. `GetText(id)` (US `0x08002E60`) serves ids < 10000 from the language
  bank and ids >= 10000 from the last entry (index id - 10000). Entry counts: US 2, EU 6 (English, French,
  Spanish, Italian, German + secondary), JP 2, prototype 2. The language bank is chosen by the byte
  `gLanguage` (`0x0300101C`).
* Bank format (decoded by `tools/text.py`; US entry 0 at `0x08692170`):
  * `u32 group_count`;
  * `group_count x {u16 first_id, u16 last_id, u32 offset}`; offsets are relative to the index table that follows;
  * `u16 index[]`: one entry per string id (counted from the bank's first id), giving offset/4 of the string record
    inside its *unpacked* group;
  * the groups, each a normal archive blob (compression header + data, any method from `decompress.py`).
* String record: `u32` flags, then the NUL-terminated text. Flag 0x100 is set on message and dialogue text
  (US 392 strings) and clear on labels, menu items and lists (62). JP sets 0x2000 on every string (16-bit text).
  `\n` breaks lines; `\x0C` starts a new dialogue page; `XXXXX` is replaced by the player's name and `XX`/`YY`
  by numbers.
* `TextCache_LoadGroup` (`0x08002C94`) unpacks a group into `gTextCache` (`0x03000DC0`, up to 4 groups).
  `TextCache_Reset` runs every frame in `GameLoop`.
* US bank 0: 454 strings in groups 0-4, 5-23, 24-30, 31-37, 38, 39-453. EU banks have 456 each.
  The prototype's bank 0 has 446; its secondary bank splits the credits into two strings (10000, 10001).
* String 19 is the Music Player track list; it gives the official song names (see below).
* **Fonts.** `GetFont(flags)` returns a descriptor from `gFontTable` (US `0x08F2DF34`, 4 fonts; JP `0x08F34318`,
  6 fonts). The table holds pointers to 0x18-byte descriptors (US `0x08F2DED4`); before them are the char maps, 0x380
  bytes each (US `0x08F2D0D4`, EU `0x08F4AF84`, JP `0x08F33488`, e3 `0x08F52708`; JP fonts 4 and 5 reuse the maps of
  fonts 0 and 1). The font table is the last game data. After it: JP is FF from `0x08F34330`; US (`0x08F2DF44`-
  `0x08FBC660`), EU (`0x08F4BDF4`-`0x08FDAD1C`) and e3 (after its live newlib data, to `0x08FD9554`) hold an
  unreferenced stale copy of an older build's tail (streams, counts, char maps, descriptors, font table, newlib data),
  shifted by +0x8DFA8 / +0x8E7E0 / +0x85894. In US `0x08F2DF44`-`0x08FBBE90` equals `0x08E9FF9C`-`0x08F2DEE8` byte for
  byte. EU's copy is overwritten at `0x08FD0000`-`0x08FD0631` by the AGBPrint log. e3's has a 162-byte block at
  `0x08FA0000` that matches nothing, and its copy of Boss Boogie track 3 has the retail velocity 0x30 (live e3: 0x70). Each descriptor holds the glyph cell size, tiles per glyph (`+0x0E`), the chars resource (type 4) with the
  glyph graphics (`+0x10`) and a char map pointer (`+0x14`). The char map has one 4-byte entry per code from 0x20:
  `{u8 glyph, u8 accent glyph, u8 width, 0}`. Accented Latin letters are drawn as a base glyph plus an accent glyph
  (0x70-0x75), which is how EU fits French/German/Spanish/Italian into one font.
  Text is rendered into a sprite: `TextSprite_Create` measures the string (`MeasureText`), allocates an OBJ and draws
  each glyph into OBJ VRAM.
* **Japanese text (JP only, record flag 0x2000)** is 16-bit, decoded by `tools/text.py`:
  * JP `GetFont` switches to font 4 (8x8, chars entry 5) or font 5 (8x16, chars entry 6) when flag 0x2000 is set.
  * Low byte = glyph. 0x80-0xF6 are kana and punctuation in the order あいうえお...わをん, アイウエオ...ワンヲ, small
    kana, then ・…～？！。、「」゛゜. The large font stores them at glyph code - 0x80.
  * High byte 0x0E / 0x0F draws a dakuten / handakuten over the glyph (`DrawGlyph`).
  * Codes below 0x80 are the small font's Latin glyphs: ASCII 0x20 onward, 13 per 16-glyph row (`0x13` = "0",
    `0x34` = "K"). The dash `0x10` is used as the long-vowel mark. `0x0000` is a space.
  * `0xFFFF` = new line, `0xFFFE` = new dialogue page (like `0x0C` in the Latin banks), `0xFFFD` ends the string.
    (Earlier notes and `tools/text.py` treated `0xFFFE` as an end too, so only the first page of 131 strings was shown.) `0xFE10`, `0xFE11`, `0xFE12` insert a number, the
    player's name and a second number (`XX`, `XXXXX`, `YY` in the English text).
  * There is no kanji. The font also lacks katakana ヘ and リ, so the hiragana へ/り are used in katakana words
    (e.g. "カミソりけいこく", Razor Ridge; "べルチャ", Belcha). `text.fix_katakana` restores リ/ヘ/ベ/ペ in katakana
    words from the neighbouring characters (not after a hiragana word ending in り, and not the particle へ), so the
    extracted text reads カミソリけいこく, ベルチャ.
  * Japanese world names (string 0): クレミスとう (Northern Kremisphere), オランガタンガこ, クレムウッドのもり,
    コットントップのいりえ, メカノスこうじょうのしま, ゆきやまK3, パシフィカのたきつぼ, カミソリけいこく,
    カオスのかくれが, クレマトアとう.
  * The Music Player track names stay in English in JP.

### Text differences between versions

Compared with `tools/text.py` (bank 0, English).

* **US vs EU English**: only four differences.
  * EU adds "Language" and "English / Français / Deutsche / Español / Italiano" (Options), so EU ids from 53 up are
    shifted by 1, and by 2 from 56 up.
  * Music Player: song 10 "Banana Queen" (US) vs "Jungle Ambience" (EU).
  * Cranky on finding Krematoa: "I bet you cheeky monkeys used the Nintendo Power guide!" (US) vs "...used the Nintendo
    Official Magazine UK!" (EU).
  * "RATING: " vs "RATING : " on the All-Time Greats screen.
* **Prototype vs US** (beyond the many punctuation and grammar fixes):
  * no Music Player strings; "SELECT to quit" (retail "Press SELECT to quit."); "Saving game, do not turn off.";
    "Lap: " (retail "L ", plus a new "MISSION END").
  * Funky's challenge list has a **fifth entry, "Challenge 5 - Slalom"**, with its briefing: "Okay then, this is my
    final challenge! Fly through all the targets in the quickest possible time. Hit the red ones going forward, blue
    ones in reverse. The better the time, the greater the prize. Beat XXXX to complete the challenge!" Retail keeps
    the slot but the text is "NOT USED" (JP "・・・"). This fits the unused Cobra Track 4 room (see Unused).
  * The Race briefing asks you to "beat my time of XX.XX"; retail just says to complete three laps.
  * Funky's results are generic ("Challenge complete." / "Challenge failed." / "All challenges complete."); retail
    has a line per challenge, and the last one gives the Banana Bird.
  * Cranky's Dojo and Swanky's Dash world list: 8 worlds, Razor Ridge before Pacifica, no Krematoa (retail: 9 worlds,
    Pacifica before Razor Ridge, Krematoa last).
  * The All-Time Greats ranks are listed best first (retail: worst first).
  * Lines that later use the player's name (`XXXXX`) say "my friends" or "hombres" in the prototype.
  * Banana Queen's ending speech is one string (retail splits it in two); "00 of my children" (retail "XX").
  * Bachelor: "I would have pulled for sure." (retail "I would have found a girl for sure.").
  * Blue: "I get lots of post" (retail and EU: "mail").
  * "Brash's Cabin" (retail "Brash's Stadium"); "Funky's Challenge" (retail "Funky's Rentals").

### Credits differences (secondary bank, string 10000)

| | prototype | US/JP | EU |
|-|-----------|-------|----|
| sprites | Keri Wood | Keri Gunn | Keri Gunn |
| design heading | DESIGN | GAME DESIGN | GAME DESIGN |
| manual credit | Leigh Loveday | (none) | (none) |
| original DKC3 team | initials only | initials only | full names, adds Mark Wilson |
| NCL / NOA names | initials, different people (e.g. K. Nakamichi translation) | full names (Norihide Sasaki translation) | as US |
| localization | (none) | (none) | "EUROPEAN LOCALIZATION" block (German, French, Spanish, Italian translators) |
| producer | S. Miyamoto | Kensuke Tanabe | Kensuke Tanabe |
| copyright line | "(c) 1996, 2005" | "(c) 1996-2005" | "(c) 1996-2005" |

The EU music credit reads "MUSIC SCORE & SE" where US has "& SOUND".

## Music track names

Official names come from the Music Player list (text string 19, retail only). The index is the song number used by
the level record `+0x38`. EU English and JP name song 10 "Jungle Ambience"; only US says "Banana Queen".

| # | name | used by (record names) |
|---|------|------------------------|
| 0 | Stilt Village | Lakeside Limbo, Tidal Trouble, Kreeping Klasps, Stormy Seas, SPRITE GRID, Trev's Test Level, WORLDMAP PAUSE, FRONTEND, End Sequence |
| 1 | Mill Fever | Doorstop Dash, Murky Mill, Squeals on Wheels |
| 2 | Northern Kremisphere | all 10 map screens |
| 3 | Intro Tune 1 | Diddymask Frontend (diving-mask intro) |
| 4 | Intro Tune 2 | Title Screen (arranges DKC's "Aquatic Ambience", per reports) |
| 5 | Frosty Frolics | Skidda's Row, Lemguin Lunge |
| 6 | Bonus Time | every BR (bonus room) |
| 7 | Bonus Lose | (code: failed bonus) |
| 8 | Boss Boogie | Belcha, Squirt, KAOS, Bleak, Barbos, Kastle Kaos, Knautilus |
| 9 | Brothers Bear | all bear huts, Funky hut, Wrinkly, Swanky |
| 10 | Banana Queen (EU, JP: Jungle Ambience) | Stampede Sprint (start) |
| 11 | Treetop Tumble | Barrel Shield Bust-Up, Springin' Spiders, Ripsaw Rage, Sunken Spruce, Swoopy Salvo |
| 12 | Enchanted River | Riverside Race, Bobbing Barrel Brawl, Lightning Lookout |
| 13 | Water World | Bazza's Blockade, Fish Food Frenzy, Ripcurl Reef, Floodlit Fish |
| 14 | Arich Boss | Arich's Ambush, Kroctopus Krush |
| 15 | Win Level | (code: level clear) |
| 16 | Win Bonus | (code: bonus won) |
| 17 | Waterfall | Rocket Barrel Ride, Tracker Barrel Trek, Barrel Drop Bounce |
| 18 | Nuts and Bolts | Fire-Ball Frenzy, Blazing Bazukas, Krack Shot Kroc |
| 19 | Pokey Pipes | Low-G Labyrinth, Dingy Drainpipe, Poisonous Pipeline |
| 20 | Cavern Caprice | Buzzer Barrage, Pot Hole Panic, Creepy Caverns, Tyrant Twin Tussle, the four "Exit ..." rooms |
| 21 | Jangle Bells | Demolition Drainpipe, Tearaway Toboggan, Surf's Up, Rocket Rush, Swankys World 1-8 |
| 22 | Rockface Rumble | Krevice Kreepers, Cliffside Blast, Kong-Fused Cliffs, Ropey Rumpus, Criss Kross Cliffs |
| 23 | Jungle Jitter | Konveyor Rope Klash, Koindozer Klamber |
| 24 | Crystal Chasm | all "Cave ..." rooms, WHIRLPOOL WRECK |
| 25 | Cranky's Dojo | Cranky Interior |
| 26 | Chase | (code: chase sequences) |
| 27 | Cranky's Dojo 2 | Cranky's Dojo 1-9 |
| 28 | Funky's Game | Cobra Track 0-4, DK Hut for intro |
| 29 | Game Over | Game Over Page (arranges the arcade Donkey Kong "Opening", per reports) |
| 30 | Credits | CREDITS, HEROPAGE 1-3 |

Songs 7, 15, 16 and 26 are not referenced by any level record; their names show they are started by code.
The prototype has no Music Player list. It has one more song (its #13 was cut), so its indices from 14 upward are
one higher.

## Regional differences

Status: **[ROM]** = verified in our dumps, **[reported]** = not yet checked.

* **US was built from an earlier build than EU/JP** [ROM]: the object/region lists (types 5/6) of **44 rooms differ
  between US and EU, while EU and JP are identical in every room**. Affected rooms include Lakeside Limbo, Doorstop Dash,
  Tidal Trouble, Skidda's Row, Surf's Up, Stormy Seas, Swoopy Salvo, the main world map and many bonus rooms. The US-only
  level bugs below are consistent with this.
* US-only level bugs [reported; the affected rooms' data does differ in US, ROM]:
  * Surf's Up: only the "N" KONG letter is present in US. US also lacks the second blast barrel that stops you skipping
    the first toboggan by throwing Dixie over it.
  * Tidal Trouble: a Knocka can be led to the breakable floor near the end and then floats in mid-air (US only).
  * The first time you touch a level's end flag, you can pause and exit as if the level were already cleared (US only).
* Sound test [ROM]: the Stampede Sprint opening song is named "Banana Queen" in US and "Jungle Ambience" in EU English
  and in JP (whose Music Player list is in English).
  The EU French/German/Spanish/Italian names still mean "Banana Queen" (e.g. "Reine des bananes" is in the EU ROM).
* Sound test, Enchanted Riverbank [reported]: US plays the land and underwater versions at the same time; EU/JP play
  only the underwater one.
* Pause screen from the world map: US has a red/yellow star background, like the prototype [US confirmed in the
  emulator]; EU/JP have a blue star [ROM: room 141]. See "Art comparison" for every picture that differs.
* Japan [reported]: redesigned title logo; the title text is shifted left/off-centre.
* Languages [ROM: the EU-only Warning Page records and the localised layer graphics]: EU has English, French, German,
  Spanish and Italian; US English only; JP mostly Japanese.
* Data [ROM]: JP inserts two extra BG tile sets (type 4, +2 shift); EU has 4 extra Warning Page records and localised BG
  graphics for the world maps, Cobra Track 0 and Blunder Bear.
* Swanky's Dash save message [ROM]: US frontend screen 49 uses the "Swanky Kong" hut room as its background; EU/JP
  use "Swanky Backdrop" (see "Frontend screens").
* Credits [ROM, text bank]: EU names the original DKC3 team in full and adds Mark Wilson and a European localization
  block. Its music credit reads "MUSIC SCORE & SE" (US: "& SOUND"). See "Credits differences" under Text.
* Serials: AGB-BDQE-USA, AGB-BDQP-EUR, AGB-BDQJ-JPN; an Australian AGB-BDQU also exists [reported, no dump].
* Release dates [reported]: 3 Nov 2005 (NA), 4 Nov 2005 (EU), 7 Nov 2005 (AU), 1 Dec 2005 (JP).

### Regional code differences (EU and JP vs US) [ROM]

EU and JP share the same code apart from text handling, which fits JP being built from the EU code.

* **Camera**: when the player stands on an object at a screen edge, the object is flagged instead of the player being
  snapped; a new function keeps the partner Kong inside its own camera zone.
* **Team-up and Kong switch**: "on the ground" is measured as the distance to terrain or a solid platform instead of a
  flag bit. The partner swap has a new land-swap state.
* **Enemies and objects**: Bristles only make their walk sound on screen; the patrolling Gleamin' Bream (class 145)
  goes back to patrolling after a hit (US: comes back as the stationary kind); Kroctopus checks whether the player is
  between its tentacles; the Kuchuka bomb's volume depends on distance, with a random pitch; the Bazuka TNT barrel
  uses different collision values; the world-map circle secret does not trigger on the hovercraft; the Funky raider
  boat gets an escape point and a "return to start" state.
* **Funky's gyrocopter**: handed over as soon as all DK coins are found; US also requires game flag 7 (set by his
  earlier "find all the DK coins" speech).
* **Music Player**: forces the underwater mix for Enchanted Riverbank (song 12), confirming the reported fix.
* **World map**: a cleared level's flag, and a world's marker on the main map, use a different palette when Kiddy
  cleared it (more of its levels).
* **Menus**: focus skips greyed-out entries; the pause menu also releases looping sounds when it closes. Leaving
  Options goes through the save screen when a changed flag is set (EU: language change, which also reloads the text
  cache; JP: music volume). Only EU has the Language entry.
* **JP only**: 16-bit text helpers (ASCII to JP text, glyph mapping, in-place string replace, numbers inserted with
  token 0xFE10).
* **Dead code**: EU has an unused palette cross-fade variant; EU and JP have an unused, weaker copy of
  `Craft_BumpApart`.

* **Art comparison** (every archive entry, frame, palette and sample of US/EU/JP) [ROM]. Only these differ:
  * Sprite banks 13 (Rocket Rush gauge: F/E in US and JP, 100/0 in EU), 30 (PAUSED sign: 1 picture in US, 4 in EU picked
    by `gLanguage` in `Pause_CreatePausedSprite`, 2 in JP of which only the first is shown) and 364 (JP title logo).
  * Bank 369 (a wide plank) is in all versions, but only EU's `SaveSlotSelect2_Create*Button` use it.
  * Rooms 28 (cliff gaps filled in EU/JP), 141 (pause star), 184/185 (buoy flag poles missing in US), 206 (warning page).
  * Fonts 1 (glyphs 34, 68, 70, 129, 130) and 3 (glyph 50, the star): US differs, EU = JP.
  * All 1388 samples are identical.

## Unused and leftover content

* **Background data no level record names** [ROM]. Types 2-4 are loaded only by `Background_*` with ids from the record,
  so these can never appear. `tools/extract_backgrounds.py` draws them into `backgrounds/unused/`. US numbers:
  * Cut bonus room: map 29 + object list 17 + actor list 18 (just the class-3 entry point), between BR1 Buzzer Barrage and
    BR1 Pot Hole Panic (e3: 31/18/19). Drawn with metatiles 1, chars 6.
  * Metatiles/chars/map 51/55/311 (snowy treeline), 64/69/326 (light on water, stored sideways; not in e3), 73/78/335
    (slanted snow), 101/104/392 (water patch). Each metatile set needs exactly the tiles its chars entry has.
  * Map 245 (ledges, tiles of Squirt's Showdown), maps 84 and 86 (blank), actor list 0 (empty), object list 155 (older draft
    of 154, Cotton-Top Cove, without hop zone 5). The prototype also has map 1 (older Lakeside piles).
  * Dating the Cotton-Top draft: it is byte-identical in all four versions (e3 list 156), and the prototype already has the
    newer list next to it (e3 155), so the draft is older than 6 May 2005. 14 of its 27 entries equal the final's, the rest
    differ by a few pixels. No DKC1/DKC2 list matches it. Every other map has one copy, so it looks like a saved older
    version that was packed by accident [inference].
* **Sprite banks with no reference found** [tentative]: 111-113, 186, 192, 197, 241, 301, 307-309, 327, 369 (US/JP), 408, 423.
  Checked: class table, constant ids including shifts and branches, writes to the channel's bank field, data tables.
  Prototype-only art: e3 banks 106-113 (animals for the critter classes), 224, 287, 304, 365-369, 411-420.
  * From the older GBA games, pixel for pixel [ROM]: e3 106-113 (DKC1 and DKC2), US 111 and 112 (DKC1 and DKC2 Japan), 113
    (DKC2 Japan), 408 (DKC1), 186 and 301 (DKC2). Full comparison: [`dkc1_dkc2_leftovers.md`](dkc1_dkc2_leftovers.md).
  * e3 365-369 are five still pictures of fish, each with its own palette (e3 320-324). They sit between the title logo (364)
    and the animated red `FrontendFish` (370) and `IntroSeaweed` (371), and are not in DKC1/DKC2: most likely early stills for
    the underwater menu background, replaced by the red fish [inference]. Retail dropped the art but kept the five palettes
    (332-336 in US, EU and JP) [ROM].
  * e3 224 (21 frames) is Cranky in a white outfit, punching and kicking. It sits between his other banks (223, 225), so
    perhaps an early idea for Cranky's Dojo [tentative].
* **Unused animations inside used banks** [ROM scan; tentative]. US numbers, bank:animation. No animation script or direct
  write of the number was found for the actors that use the bank, and the actors' scripts and writes give the same result in
  EU, JP and the prototype:
  * Kopter 126:0 (6 frames), 126:2 (3), 126:3 (5): Kopter with the blades folded up, and falling. Only the spin (1) plays.
    The falling frames suggest that Kopter could once be beaten [inference].
  * Knik-Knak 137:3 (3), Squawks 16:3 (2, facing the screen), Dixie 0:34 (4), Funky 351:1 (4, holding out a tool),
    Banana Bird 394:3 (3), Dojo Kong 378:7-10 (4 each, small spinning "NG" discs), Swanky 219:3 (3, sparkle).
  * Cranky 214:1 (6), 214:3 (1) and 215:3 (14, raising his cane; from DKC2 bank 226). 215:0 is played only by
    `NpcCranky_StatePlayAnim`, whose starter `NpcCranky_StartAnim` nothing calls.
  * 34 animation scripts have no pointer to them. About 30 are "hold frame 3" stubs for carrying barrels
    (US `0x086EC73C`-`0x086ECA8C`); others are `0x086EC5BC`, `0x086ECAB4`, `0x086EDADC` and `0x086F2DDC`.
* **Unused sound effects** [ROM scan]. Every call of the sfx functions was followed to its id; ids kept in tables (cave crystals
  0xB7-0xBA) and engine sounds were read by hand. No player was found for:
  * US, EU and JP: 0x06, 0x07, 0x4F, 0x84, 0x98 (all from DKC2; 0x06 also in DKC1), 0xBB (0.5 s, right after the four crystal
    notes) and 0xC2 (1.2 s).
  * Prototype: 0x06, 0x84, 0xB2, 0xB3, 0xBB, 0xBC, 0xBF, 0xC0, 0xC1. There 0x07 plays in `MapVolcano_StateRise` and 0x4F in
    `Dixie_StateTeamUp`/`Kiddy_StateTeamUp`; 0x98 is called only by the unused link menu.
  * 0x3D is called only by the unused toboggan.
  * Limit: 18 ARM and library functions could not be followed.

* **Unused actor classes** [ROM]: class 35 **RotatableBarrel** (turn with Left/Right in 1/8 steps, fire with A, with
  an optional 5-to-1 countdown that fires it automatically), class 312 **KastleKaosSwirl** (a green swirl) and class
  368 **MapGlow** (a yellow glow) are never placed or spawned in any version. Class 240 is a placeholder with no art:
  the prototype puts it where retail puts the Poisonous Pipeline water surface. Class 365 (a cloud on the main world
  map's cliff) is placed only in the prototype. Details in docs/subsystems.md, "Last actor classes".
* **Unreferenced code** [ROM]: empty or return-0 stubs in many subsystems (all versions); EU/JP add `LineIntersect`
  and `BoxShape7_PointInRange`, which nothing calls. The prototype has an unreferenced **link-cable library** (about
  5.5 KB, with a link lobby screen that exchanges player IDs) and an unreferenced **team-select screen** where each
  player picks one of two sides (one of its two modes requires equal sides), which suggests planned multiplayer.
* **SPRITE GRID** (record 0) and **Trev's Test Level** (record 1) [ROM]. Reported behaviour:
  * Both can be reached by forcing a level number into `0x03000050` (32-bit, US) and then picking any stage.
    Use value 0 for SPRITE GRID and 1 for Trev's Test Level.
  * SPRITE GRID: no pause menu; you can only move two ski-lift sprites around, with Stilt Village playing (song 0 [ROM]).
    [ROM, emulator] It is frontend screen 50, an **animation tester**: A/B pick a step, Up/Down the animation,
    Left/Right the frame, Start plays the sequence (see "Frontend screens").
  * Trev's Test Level: enter a bonus game first; when it ends, you land in a test map that shows only a broken background.
  * [ROM, emulator] Nothing in any version leads to either room, cheats included. Entering Trev's Test Level as a
    level hangs on a black screen: its placement list is `0xFFFF`, which `PlacementList_Load` does not check (see
    *Level record: evidence*).
  * "Trev" is presumably programmer Trevor Attwood.
* **Cut Funky challenge 5, "Slalom"** [ROM, prototype text]: the prototype lists five Funky challenges, the fifth a
  timed target course ("hit the red ones going forward, blue ones in reverse"). Retail removed it from the menu and
  replaced its briefing with "NOT USED".
  * Proof that it is Cobra Track 4: the prototype's `FunkyChallenge_GetRoom` (`0x0808DF10`) has five cases, the fifth
    returning room 0xEB (Cobra Track 4), and `FunkyRoom_GetChallenge` maps 0xEB back to 4. Retail
    (`FunkyChallenge_GetRoom`, US `0x08091DAC`) has only four cases.
  * The prototype menu still draws only four lines. Forcing challenge 4 in the emulator (break on `0x0808DF10`, set
    r0 = 4) loads an empty grass field with a 4:00:00 timer and the health bar. It shows "MISSION COMPLETE!" almost at
    once and goes to the record name entry. The course had no content yet in May 2005.
* **Unused Funky minigame = Cobra Track 4 (record 235)** [ROM]:
  * Funky's minigame selection uses four level-record bytes: US `0x91DCA/0x91DCE/0x91DD2/0x91DD6` (`movs r1, #imm`);
    EU `0x92B9E/0x92BA2/0x92BA6/0x92BAA`; JP `0x93042/0x93046/0x9304A/0x9304E`.
  * Values used are `0xB7` (Cobra Track 0), `0xB9` (2), `0xB8` (1) and `0xEA` (Cobra Track 3).
  * `0xEB` (Cobra Track 4) is never selected. Reportedly it's an unfinished minigame: grass with nowhere to use the
    boat, and "MISSION END" right after it starts.
* **Audio driver error strings** [ROM, all four builds including the prototype]: "AUDIO ERROR, ..." messages, e.g.
  pitch too high/low, MIDI delta time too big, too many notes on channel N (polyphony), more than 16 tracks in song,
  tune number out of range. They match the sound driver's MIDI-based design and its 16-track limit (see Sound).
* **Developer name table / debug text** [ROM]: the internal room names (see Level table) start at US `0x0E2734`,
  EU `0x0E38FC`, JP `0x0E3D78`.
* **AGBPrint debug log** in the US/EU images [ROM], see "Debugger leftovers".
* **Hidden background art**: background images larger than what is shown.
  * Brigadier Bazooka Bear's bunker holds a full image of Mekanos (earlier map version, simpler Cranky's Dojo entrance)
    [ROM: record 175, layer 2 is a 192x168 Mekanos map scene].
  * Benny's Chairlift holds the left half of Razor Ridge (earlier version, grey paths) [record 173, layer 3 is 288 px wide].
  * Boomer's Bomb Shelter has trees that are almost completely covered [record 172, layer 2].

  The Brothers Bear huts are records 169-182; render them with `tools/render_bg.py us "Bazooka Bear"` etc.
* **Cheat codes** [strings in ROM, retail only, none in the prototype]: entered via Options > Enter Cheat.
  * EXTRAS: minigames on the main menu.
  * AQUA: all 98 Bonus Coins on new files.
  * MUSIC: music test.
  * MONKEY: +50 lives.
  * HARDER: no Star Barrels.
  * TUFFER: no DK or Star Barrels on new games.
  * KREDITS: plays the credits.
  * Table `gCheatCodes` (US 0x086EF33C, EU 0x0870CF7C, JP 0x086F56F0): 7 entries of 12 bytes, {char name[8], u32 bit},
    each bit ORed into gGameState+4: KREDITS 0x1, MONKEY 0x4, MUSIC 0x100, AQUA 0x200, HARDER 0x80,
    TUFFER 0xC0 (HARDER's bit plus 0x40), EXTRAS 0x400. Three act at once: KREDITS starts the credits (room 0xE8,
    mode 12), MUSIC opens the music player (frontend screen 18), EXTRAS sets gGameState+0xC9 bit 0 (Extras unlocked)
    and goes to screen 16. The entry screen uses the shared name-entry keyboard (`Keyboard_*`, key layout
    `gKeyboardKeys`).

## Prototype (v0.6) differences, reported

Reported for the 2005-05-06 build (cartridge labelled v0.6). Items marked [ROM] are confirmed here.

* Actor streaming: 16 box shapes instead of 17. Retail added shape 16 (a wide range) for the "No Animal" signs [ROM].
* Actor classes: 365 instead of 373. US classes 328-372 are prototype classes 320-364 (same callbacks, placement and
  allocation sizes), so the 8 retail-only classes all sit below US 320 [ROM].
* Animation bank ids are shifted in places: prototype = US + 4 for banks 0x13D-0x155, US + 0xE for 0x1A6-0x1B7,
  and US + 5 for the intro banks 0x176-0x179 [ROM].
* Boot and title:
  * No health/safety screen [ROM: record 206 is "NOT USED" and the frontend screen table has no warning screen].
  * Title opens with an iris instead of a fade.
  * The copyright years are separated by a comma, not a dash [ROM: credits text "(c) 1996, 2005"].
  * Main Game / Extras are unlocked from the start.
  * No cheats [ROM: no cheat strings; the cheat check always fails].
* Text and UI:
  * Thinner pause-menu font, also used for "BEST SCORE".
  * Shorter save message ("SAVING GAME, DO NOT TURN OFF.").
  * Many small grammar fixes in dialogue later on.
  * The Bonus Coin total (98) is shown on pickup.
  * Wrong count of Brothers Bear icon squares.
* Map:
  * Belcha's Barn has no flag.
  * The Kremwood Forest level order matches the SNES (Barrel Shield Bust-Up first).
  * "Brash's Cabin" instead of "Brash's Stadium".
  * Level flags are always pink (Dixie's colour).
  * Arich's flag never changes.
  * Krematoa's flag is hidden by the volcano.
  * Smaller Bounty Bay opening.
  * Benny's chairlift quirks.
  * You can't swim down Kaos Kore's waterfall.
  * Barbos' Barrier and Kroctopus Krush are marked with banana peels.
* Funky:
  * The Extras menu lists "Funky's Challenge" [ROM, emulator: forced frontend screen 3].
  * Challenges 2 and 3 are swapped.
  * Challenge 4 (Race) crashes, so Funky's Banana Bird can't be obtained.
  * No minigame music or sound effects: the Brothers Bear theme continues instead.
  * Bullets are white.
* Credits [ROM, text bank]: "Keri Wood" for sprites (retail: Keri Gunn), a "MANUAL Leigh Loveday" credit, short initials
  for the NCL/NOA staff, a different NCL translator (K. Nakamichi) and "PRODUCER S. Miyamoto" (retail: Kensuke Tanabe).
* Cranky's Dojo gives bigger rewards. Swanky's Dash: Dixie is faster.
* Levels:
  * Fire-Ball Frenzy: the Karbines lag behind their platform.
  * Waterfall misalignment in Rocket Barrel Ride and Tracker Barrel Trek.
  * Squirt's Showdown has memory problems.
  * Konveyor Rope Klash: crash if a defeated Koin touches the Kongs [likely cause in the code: see below].
  * Lightning Lookout BR2: a static lightning sprite on a red background, and the stage is glitched afterwards.
  * Stampede Sprint:
    * the Chase theme starts immediately and doesn't loop [ROM: the prototype uses song 27 here];
    * the Ellie barrel can be bypassed;
    * the three Sneeks are missing.
  * Kroctopus drops TNT barrels.
  * Floodlit Fish: the Gleamin' Breams are always lit [ROM: see below].
  * Poisonous Pipeline crashes: **cause found [ROM]**, see "Prototype crash".
* Audio:
  * The boss theme has a stuck instrument.
  * Enchanted Riverbank is one long track that plays the land and water halves in sequence
    [ROM: the prototype's songs differ, see Prototype].

### Prototype differences found in the code [ROM]

Found while naming the prototype's functions against retail. Numbering shifts (palette, animation bank, collision
group, class and player-data field numbers) are not listed.

* **Debug and library code that retail dropped** (about 17 KB at 0x080D74DC-0x080DD7B7):
  * Nintendo's AGBPrint debug-print library (AGBPrintInit ... AGBAssert), writing to the IS-AGB debugger log.
  * newlib with floating-point printf (vsprintf, vfprintf, _dtoa_r, the mprec routines, FILE code, malloc, string
    functions), ARM semihosting syscalls (`swi 0xAB`) and libgcc integer division.
  * The only way in is the prototype-only sound error reporter `Snd_Error`: it prints "AUDIO ERROR ..." and stops
    with `swi 0xFF` on six checks (bad tune number, more than 16 tracks, frequency too high, RAM code size, bad sfx
    number, start point not found). Retail keeps one `swi 0xFF` in `Snd_Init`.
* **Link-cable multiplayer library**: retail has no serial code. The prototype has a 4-player library driven from the
  VBlank interrupt (on the parent console timer 3 starts transfers; state marked 0xC0DEF00D). Only two entry points are
  called and the enable flag gLinkEnabled is only ever cleared, so the library is unreachable.
* **Hidden build-date screen**: holding A+SELECT+L at power-on shows the title and "May 6 2005 15:23".
* **Eight extra actor classes (prototype 237-244)**: the unused critter / patroller / path-critter code that retail
  keeps without class entries. No room places them.
* **Cheats**: `Cheat_IsValid` always returns 0 and `Cheat_Enter` is empty (confirms "no cheats").
* **Floodlit Fish**: the room is never darkened (fixed blend, full-brightness palettes) and hitting a Gleamin' Bream
  does not trigger the light (confirms "always lit").
* **Konveyor Rope Klash**: `Koin_StateDefeated` never unregisters the Koin's solid platform box, which retail does.
  This is a likely cause of the reported crash when a defeated Koin touches the Kongs [tentative link].
* **Stampede Sprint**: retail starts the chase theme (song 0x1A) and Ellie's trumpet from Ellie's start state; the
  prototype does neither.
* **Kroctopus**: its bombs appear in place, blink for the last 60 frames of the fuse and explode (retail: they fall and
  bounce, with a fuse sound). Its tentacles are not destroyed on defeat.
* **Endgame**:
  * After K. Rool's defeat on the Knautilus the prototype always goes to the Banana Queen room; retail sets flag 0x69
    and picks the Banana Queen, Wrinkly or HEROPAGE 2/3 room by progress. Retail also sets flag 0x68 when Kaos's
    head is defeated.
  * The K. Rool escape event goes straight to the End Sequence with no iris wipe; the End Sequence only opens the
    iris and has no A/START exit; All-Time Greats has no ranking code.
  * The ski-boat, "The End" sign and world-map Banana Bird classes do not exist yet. The Banana Queen's dialogue has
    no Banana Bird count.
* **Funky's challenges**: 5 records instead of 4; the name-entry screen only appears the first time a challenge is
  completed; the hovercraft, gyrocopter and turbo ski have no state machines; the race has no placing; disarmed mines
  play no sound and are not counted.
* **Cranky's Dojo**: 7 map locations and 8 records (retail 8 and 9). **HUD item bar**: 4 slots (retail 6).
* **Sound**: no per-track pan in the mixer. A Bear Coin delivered by a flying icon is silent.
* **Enemies**: knocked-away enemies fall at most 0x400 (retail 0x600); Arich's shots also bounce off ceilings and
  start 8 px higher; Krimp has no plane switching; Knocka has no fall-away state; a multi-barrel spawner stops when
  full (retail removes the oldest barrel); one green-banana class and one Karbine fireball class.
* **Green-banana bonus rooms** spawn only at visible class-0x75 placements (retail: class 0x79 placements plus a
  second marker class, 0x7A).
* Retail's unreferenced room effect at 0x08086C70-0x080870F8 is not in the prototype, so it was added later.
* Smaller: several sounds, collision nodes and checks are missing in the toboggan, steel barrel, No Animal sign,
  Ellie crate, breakable wall, flagpole and player/partner states.

## Misc

* The JP ROM contains a partly LZ-compressed `©1996-2005 Nintendo / Game By Rare` string
  near `0x0869DC50`. The `2005` copyright date matches the GBA release.

### Text icons, text-sprite sizes, fonts, animation header, palette 9 [ROM]

### Inline text icons

- `gTextIconTable` at US `0x086EBF8C`, EU `0x08709BC8`, JP `0x086F221C`, e3 `0x087288A4`. The count is checked by `cmp` in `TextIcon_GetWidth` `0x0800D3A8`: 13 entries in US/EU, 17 in JP, 10 in e3.
- Entry (0x10 bytes): `{s16 anim bank (-1 = none), s16 animation, s16 control code, s16 width px, u32 animate mode, s16 speed (48), s16 0}`. The mode is used by `TextIcons_Update`: 0 none, 1 once, 2 loop, 3 ping-pong.
- Entries (bank 116, e3 126):

  | code | icon | width |
  |---|---|---|
  | 0x01 | A | 12 |
  | 0x02 | B | 12 |
  | 0x0B | D-pad | 12 |
  | 0x07 | Down | 10 |
  | 0x06 | Up | 10 |
  | 0x08 | Left | 12 |
  | 0x09 | Right | 12 |
  | 0x04 | L | 23 |
  | 0x05 | R | 23 |
  | 0x0F-0x12 | no sprite (`TextIcon_Place` returns 0 without a sprite) | 0 |

  - JP adds 0xFE0F-0xFE12. They can never match, because the lookup compares one byte.
  - e3 stops at 0x0F.
- Users:
  - `TextBox_RenderPage` `0x0800E2A8` and `TextSprite_Create` send every byte below 0x20 except 0x0A to `TextIcon_Place`.
  - `Text_MeasureLine` and the text measure helper add the width through `TextIcon_GetWidth`.
- Text usage:
  - 0x0F follows "Kiddy Kong" in the US/EU/e3 banks; it draws nothing. It is a **cue**: `HutFunky_Update` (US
    `0x0809FBCE`) checks whether the next character of the typing text box (dialog +0x38 -> box +0x20 -> +0x28) is
    0x0F and then calls `Player_RestorePartner` at class-3 marker 10, so Kiddy appears as Funky names him. The call
    runs again when the speech ends (fallback). Only Funky's intro has it (US/JP id 134, EU 136, e3 131); the French
    bank lacks it, so there Kiddy appears at the end. JP writes 0xFE0F; the `ldrb` reads the low byte, so it works too.
  - 0x10-0x12 occur in no Latin bank. JP's 0xFE10 / 0xFE11 / 0xFE12 (number, player name, second number) are replaced
    by StrReplace before drawing [tentative: the 0x10-0x12 entries are placeholders for them].
  - The French bank has 0x09 twice, which would draw a Right-arrow icon (a likely text bug): after the question in
    string 218 and after a rank name in string 424.
  - No text bank uses the button icons otherwise.
  - Icon graphics are identical in all versions.

### Text-sprite sizes

- `gTextSpriteSizes` at US `0x086EC05C`, EU `0x08709C98`, JP `0x086F232C`, e3 `0x08728944`. 28 entries x 0x10 bytes: `{s16 OBJ w, s16 OBJ h, s16 pieces, s16 anim bank (76-103, e3 75-102), s16 tile bytes (cleared with MemFill32), s16 max text width, s16 max text height, s16 columns}`. The usable width is columns * (piece w - 8).
- `TextSprite_PickSize` `0x0800F1A8` picks the entry with the fewest tile bytes whose width and height both fit the text. `TextSprite_Create` then creates the sprite from `+6` with the font's `+0x12` palette.
- Identical in all versions except the e3 bank ids.

### Font descriptor fields (gFontTable)

- Fields read by `Text_DrawGlyph` and `TextSprite_DrawChar`:

  | offset | meaning |
  |---|---|
  | `+0x06` | accent rows: an accented glyph's base is drawn this many px lower |
  | `+0x08` | accent y over a lower-case base (`CharIsLower`: a-z or code > 0xDC) |
  | `+0x0A` | accent y over a capital (`CharIsUpper`: A-Z or 0xC0-0xDC) |
  | `+0x0C` | first row of the accent inside the accent glyph |
  | `+0x12` | archive type-0 palette id of the text sprite |

- `+0x12` is used by `TextSprite_Render` and `TextSprite_CreateChar`, which store it into the anim-bank header `+0` (the default palette). Values are 8, 9, 11 and 12; palette 8 is transparent/white/gray/black.
- Examples (`+6,+8,+0xA,+0xC`; `+0x12`):

  | font | +6, +8, +0xA, +0xC | +0x12 |
  |---|---|---|
  | font 0 | 4, 2, 1, 0 | 8 |
  | font 3 | 6, 0, 0, 5 | 12 |
  | JP font 4 | 4, 0, 0, 4 | 8 |
  | JP font 5 | 8, 0, 0, 0 | 9 |

### Animation header byte +1 (type-1 banks)

- Always 1 in all 3429 animations of the 4 versions (US 855, EU 858, JP 856, e3 860). Nothing reads it: the callers of `AnimBank_GetAnim`/`AnimBank_GetFrameCount` and the sprite core never load byte +1.
- In all 1788 banks, bank header byte +3 is always 0xCD and +6/+7 are always 0xCDCD. This looks like uninitialised-memory fill written by the asset tool [tentative].

### Palette archive entry 9

- Entry 9 (offset 0x120; the next entry is at 0x320, so the slot is 512 bytes) is identical in all versions.
- Row 0 is the OBJ palette for anim bank 117 and for text sprites with font `+0x12` = 9. Menus also call `Palette_SetFadeExempt(9)`.
- Only 32 bytes are ever loaded (`ObjPalette_LoadSlot` `0x08008764`). `BgPalette_Load` and the cross-fade code are never called with 9.
- Rows 1-15 are leftover data (mostly 0x7C00 fill plus part of row 1).

## Boss hits (from the code; emulator where noted)

| boss | hits | how |
|------|------|-----|
| Belcha | no fixed count (2-4 in practice) | each thrown Knik-Knak pushes him ~83 px right; beaten once a push carries him past x 528 (starts at 401, hops back ~17 px). A Knik comes out only when a Kong jumps on the barrel |
| Arich | 4 | thrown barrel (0xD) to the face |
| Squirt | 2 per eye per round, 5 rounds | record +4 non-zero = the attack continues with the next record; rounds = records with +4 = 0 (prototype: 4 rounds) |
| KAOS (Kaos Karnage) | 7 | stomps (code 7, from above): 3 before the head comes off, 4 after [emulator] |
| Bleak | 6 | one snowball on the amulet per round; gives Bonus Coin 0x33 directly when he melts |
| Kroctopus | 9 | 3 per phase: a biting tentacle touching a bomb (fuses 500/300/130 frames) |
| Barbos | 4 | Enguarde attack or super dash. Phases 1-2 have two guard Lurchins, cleared by a speared stray Lurchin (phase 1) or the missile shell (phase 2) |
| KAOS (Kastle Kaos) | 2 | thrown barrel (0xD) or stomp; a hidden Baron actor drops a barrel at x 20 or 355 when none is left [emulator] |
| K. Roolenstein (Kastle Kaos) | 8 | barrel (0xD) in any state [emulator] |
| K. Roolenstein (Knautilus) | 10 | thrown steel barrel (0xE) while he moves back and forth, or the keg the ceiling vent (class 264) drops when hit by a steel barrel (hits 1 and 4-6) [emulator]. The prototype accepts either barrel in any state |

Kaos_CheckHits takes 7 (stomp, sfx 0x3E) and 0xD (barrel). Kaos_IsVulnerable is 0 during HitBounce, LaunchFace and
ShutDown. Kastle Kaos ending: the Baron falls out after hit 8 and leaves his coin; once it is collected the capsule
lands and DK and Diddy jump out (texts 406 DK, 407 Diddy, 408 DK); Cranky (class 286, bank 0xD6, unnamed in the
text) walks in (409); Dixie sends Kiddy the other way (410, drawn over the lead Kong); Cranky has the last word
(411); 120 frames later an iris wipe goes to the credits (room 232). EU text ids are 2 higher.

## Actor hit codes (+0x94)

Actors receive a message code at +0x94 and handle it in their *_HandleMessage / *_CheckHit jump tables.
Senders, from the code (US; EU/JP add a few senders: Squitter landing on a Knocka sends 7 instead of 3).
Codes 9, 0xC, 0x18 and 0x1D are accepted by some tables but never sent in any version. Buzz, Koco, Bounty Bass,
Lurchin and Kuff 'n' Klout cannot be stomped or rolled: the player's contact check hurts the Kong instead. A red Buzz
ignores every defeating code except 0xF, 0x16, 0x21 and 0x22. Bazuka is beaten only by TNT (0xF), Bazza only by
0xB, 0x12 and 0x16.

| Code | Sender(s) | Meaning in play |
|---|---|---|
| 0x01 | Player_CollectItem, Collision_SendCollectWithEffect (0x08061B34), Parry, Player_GrantInvincibility (to its barrel), the Rocket Rush rocket (to fuel and boost barrels), Bleak and his snowballs, Swanky's Dixie | touched / collected |
| 0x02 | PlayerKong_ScanSensorHits, Partner_HandleContacts | the enemy touched and hurt the Kong. Nibbla's bite runs on it; a Bleak snowball is knocked away on it |
| 0x03 | PlayerKong_ScanSensorHits, DojoKong_HandleHits | the Kong bounced off without defeating it: Krumple's stun, the Koin shield, a Dojo deflect |
| 0x04 | Player_HandleBarrelContact, PlayerKong_ScanSensorHits | the Kong entered a barrel or grabbed a handle |
| 0x05 | PlayerKong_ResolveContacts (0x08037658) | a bonus barrel was entered |
| 0x06 | PlayerKong_ResolveContacts (0x0803768C) | a warp barrel was entered |
| 0x07 | PlayerKong_CanStomp path in ScanSensorHits | stomp (jumped on) |
| 0x08 | ScanSensorHits after Actor_IsPointInFront | roll / cartwheel attack. A Krimp is only rolled from behind (facing check at 0x08039A4A) |
| 0x09 | none in any version | accepted by many tables (a defeat in most), never sent |
| 0x0A | ScanSensorHits | the Kong rolled into the enemy's front and was hurt |
| 0x0B | Enguarde_HandleAttackHits (0x080193F4) | Enguarde's bill attack |
| 0x0C | none in any version | accepted, never sent |
| 0x0D | Barrel20_HandleHits (thrown wooden barrel), a thrown Knik-Knak, Belcha's Knik-Knak, a thrown Knocka | hit by a thrown barrel or a thrown enemy |
| 0x0E | steel barrel, Bazuka's keg, K. Rool's keg, Parry hitting a Booty Bird | hit by a steel keg |
| 0x0F | TntBarrel_HandleHits, BazukaTnt_CheckHits | TNT blast |
| 0x10 | DkBarrel_CheckHits | hit by a thrown DK barrel |
| 0x11 | ScanSensorHits (Kong group 0x24) | stomp while riding Ellie |
| 0x12 | Enguarde_HandleAttackHits; ScanSensorHits for Kong group 0x26 | Enguarde's super dash |
| 0x13 | Squitter's web shot | web shot |
| 0x14 | Ellie's water squirt | water squirt |
| 0x15 | Squawks' egg | egg |
| 0x16 | ScanSensorHits while gPlayerData +0x1B8 (invincibility timer) is not 0 | invincible Kong (barrel invincibility) |
| 0x17 | Partner_HandleContacts | hit by the thrown partner Kong |
| 0x18 | none in any version | accepted, never sent |
| 0x19 | barrel shield | barrel shield |
| 0x1A | PlayerKong_ScanTobogganBoxHits, UnusedToboggan | toboggan |
| 0x1B | LightningStrike_Update | lightning bolt |
| 0x1C | ScanSensorHits when gPlayerData +0x74 is the partner | the carried partner during a team-up |
| 0x1D | none in any version | never sent |
| 0x1E | Funky's challenge craft | hit by a Funky craft |
| 0x1F | Nibbla | eaten by Nibbla |
| 0x20 | MissileShell; BarbosLurchin (Lurchin to shell) | shell hit (Barbos fight) |
| 0x21 | the Ripsaw blade | sawn by the Ripsaw blade |
| 0x22 | Kroc's crosshair (class 175) and the player crosshair (class 200) in Barrel Shield Bust-Up 2 / the Kroc fight; also used to collect the Bonus Coin there | crosshair shot |
| 0x23 | Kroctopus tentacle | tentacle hitting a bomb |
| 0x24 / 0x25 | Funky's mine towing / shot removal | Funky challenge internals |
| 0x26 | RocketRushRocket_HandleContacts and the jet hazard check (JetHitHazards); the fuse spark hitting boulders | rocket flames / fuse spark |

## Player controls and speeds (from the code)

* Swap the lead Kong: SELECT or L (PlayerKong_CheckSwitchKongs). Refused with no partner or while the partner leaps
  back; on land unless both Kongs stand, walk or run on the ground and the lead carries nothing and rides nothing; in
  water unless both swim.
* Squawks: B spits an egg (at most every 20 frames); Quawks has none. Squitter: B web shot (20 frames); R sends a
  platform web, R again stops it (30 frames); with three platforms the oldest-timed one vanishes.
* Walk top speed: Dixie 1.69 px/frame, Kiddy 1.5; run 2.25 for both. Jump (emulator): about 67 px with A held
  (49 frames), about 50 px tapped (38 frames); releasing A only switches to stronger gravity.
* Cranky's Dojo waves (US 0x086F2E70, 3 waves x 9 s32 per course): count, speed min/max, delay min/max (frames), and
  chances of a new speed, a lane change, a side switch and a special critter. US/EU/JP: 10 critters per wave at
  1-1.3 px/frame every 60-90 frames; the chances rise from 50% to up to 90%. Three lanes are used. The prototype
  speeds critters up per wave and course, to about 3.5 px/frame.
* Class 345 is the boost barrel at the bottom of the Rocket Rush shaft. Touching it starts the rocket's boost: the
  main jet stays on, Left/Right steer, and the rocket lands itself on the pad at the top. Ignition Barrel [tentative].
* Funky's "Protect" swimmers (banks 0xAB-0xB3, by appearance): Funky, Lanky, Tiny, Dixie, Donkey Kong, Chunky,
  Diddy, Candy, Cranky.

## Quest facts confirmed from the code

* **Secret caves reached from bear huts.**
  * Brash's tantrum (map event 1) sets flag 0x64. The Kremwood Forest log (class 66) then bridges node 0x1C to node
    0x23, which enters Arich's Hoard (room 207).
  * Björn's repaired chairlift (map event 2) unlocks nodes 32 and 35. Node 35 enters Clifftop Cache (room 214).
  * Baffle's code leads to Sewer Stockpile (room 211); Bazooka's cannon to Sky-High Secret (room 0xD5).
* **Banana Birds (20).** Flag n is bit n&7 of slot byte 0x4A + (n>>3).
  * 14 caves: flags 0x3A, 0x3B, 0x3D-0x40, 0x42-0x48, 0x4B, listed in the table at US 0x080E2040
    (BirdCave_GetIndex).
  * 6 characters: Barnacle 0x3C, Bramble 0x41, Funky 0x49, Bachelor 0x4A, Cranky 0x4C, Swanky 0x4D.
  * The ten class-282 birds in the Banana Queen's room are decoration, spawned once all 20 are found.
* **Cranky's Dojo.**
  * The fee is 1 Bear Coin for course 0 (Lake Orangatanga) and 2 for the others, paid once per course. Flag
    0x5C + course records the payment.
  * Prizes: 5, 10 and 15 critters give a banana; 20 a Banana Bunch; 25 a Bear Coin; 30 a red balloon.
  * The first perfect run gives the Banana Bird (flag 0x4C).
* **Flag clash (retail US/EU/JP, checked in the emulator).** The fee flag of course 8 (Krematoa) is 0x5C + 8 =
  0x64, which is also Brash's log flag. Paying that fee opens the log path to Arich's Hoard without beating Brash, and
  his scene is skipped. Beating Brash first makes the course free. The prototype uses 0x5B-0x62 for the fees and 0x63
  for the log, so it has no clash.
* **Cogs.** Collected cogs are gCogBits (gGameState+0xB8; bits 0-4 = rooms 51-55), saved at slot +0x49. Cogs fitted
  at Boomer's machine are flags 0x57-0x5B, set in order.
* **NPC classes.**
  * 195: Boomer's machine cogs.
  * 223-226: Funky's parked vehicles (Motor Boat, Hover Craft, Turbo Ski, Gyrocopter).
  * 227: pennants in Brash's stadium.
  * 228: a fire in an iron grate (Blue's and Blizzard's huts).
  * 283: 14 invisible Banana Bird perch spots at Wrinkly's.
  * 293: a cloud in the Banana Queen's room.
* **Default player name.** "DKC", used when all three letters are left blank (TextEntry_Submit).

## TODO / open questions

Done: resource types 0-9, the level record fields, bonus types, music and instrument formats, the prototype songs,
asset extraction (`tools/extract.py`), Swanky's Dash courses, BG layer scroll fields, room object lists and map data,
the banana bunch flag, text code 0x0F (Funky's Kiddy cue), the ROM tail after the font table and the sample ranges,
the MediaWiki articles (`wiki/`), boss hit counts, the hit-code map, Banana Birds, Dojo, trade items and the cave links.

* Level record `+0x18` / `+0x24` and class 3 placement `+0x14`: confirmed unread in every version; their meaning
  cannot be found from the code. Flags 0x2000 / 0x4000: identical rope-phase effect; why two exist is unknown.
* Zone types 0xC / 0xD / 0x18 and wall type 0x11: confirmed unused.
* Sound controllers 0x18 / 0x64: confirmed no effect / write-only; intended purpose unknown.
* The origin of the 162-byte block at e3 `0x08FA0000` inside the stale tail. It is 81 halfwords, five rows of 16 and a
  0: row 1 is 1, 1, eight zeros, 1, 2, 5, 0xA, 0x14, 0x28; rows 2-5 are 0xEEEE >> 15 ... 0xEEEE >> 0 (1, 3, 7, 0xE, ...),
  but row 2 starts with 0x7777. No pointer and no other copy in any version, so it was probably written over the ROM
  image from outside, like EU's AGBPrint log [tentative].
* Tentative names: all US/EU/JP names are verified. Three prototype libgloss stubs stay [tentative] because the
  code can't decide them: `_kill`/`_exit` are byte-identical, and `_unlink` could equally be `_link`.
