# Subsystem notes

Notes per address range (US addresses), written while naming the functions in `symbols/us.sym`.
Names in backticks are symbols. EU/JP/prototype addresses come from `tools/symbols.py port`.
General formats and version differences are in [`notes.md`](notes.md).

## Engine core (0x08000000-0x0801FFFF)

### Generator-missed function starts (named in symbols/us.sym)
- 08003D28, 08004174, 08004EFC, 080050F0, 08005284, 08005784, 080058D0, 080075EC, 08007644, 08014FC4 sit after a previous function's literal pool / return with no `thumb_func_start`.
- 08005030 is an empty `bx lr` debug hook inside the heap code (not named).
- 08015B20 is a Thumb `bx pc` entry veneer that falls into ARM FixedMul16 (08015B24); 08015C00 is the same pattern for ARM code at 08015C04.

### Effects pool
- 100 slots of 0x40 bytes; pointer at 0x03000858, active list head/tail 0x0300088C/0x03000828, count 0x03000854.
- Slot: +2 anim, +8 BG layer used for scroll compensation, +9..+0xC visibility margins, +0x14 flags, +0x1A palette, +0x1C sprite, +0x20 bank (-1 = free slot), +0x22 frame 8.8, +0x26 frame speed, +0x28/+0x2A velocity, +0x2C/+0x30 position 24.8, +0x34 gravity, +0x38/+0x3C list links.
- Flags: 0x40000 static (separate update path), 0x20000 keeps running while the game is frozen, 0x400 position is in screen space, 0x10000 position relative to a reference object (0x03000848 / 0x03000864).
- An effect frees itself when its animation reaches the end.

### Terrain grid and segments
- Grid: +0/+4 min x/y, +8/+0xC max x/y, +0x10/+0x12 cell shifts, +0x14 cols, +0x16 rows, +0x18 array of u32 cell heads; each cell is a linked list {+0 segment, +4 next}.
- Segment: +0 x0, +4 y0, +8 x1, +0xC y1, +0x10 slope (16.16), +0x1C u16 flags, +0x1E u16 attribute.
- Flag mask 0xA9 selects floor-type segments, 0x56 ceiling-type; bit 0x2000 is a layer selector compared with bits 1/2 of the caller's flags argument.
- Ground search starts 8 px above the query point and returns the segment; wrappers convert to a y, a distance, or -1. Ceiling search mirrors it upward.

### Zones (polygon regions)
- 0x1C-byte records sorted by x: +0 edge count, +4 edge array (0x14 per edge: x0,y0,x1,y1,slope), +8..+0x14 bounding box, +0x18 s16 type, +0x1A id.
- Point-in-polygon is an odd-crossing count. World zone list 0x03000880, count 0x03000878. Camera code uses types 0xA/0xB.
- A second region list (0xC-byte entries) lives at 0x03000E18 / count 0x03000E04.

### Heap
- Block header 8 bytes: +0 previous size, +2 size in words incl. header, +4 flags (bit0 used, bit1 keep), +6 check word = sum of other fields + 0xABAB.
- EWRAM heap at 0x02000000 (256 KiB) and IWRAM heap 0x03003D3C-0x030075F8; allocation flag 4 selects IWRAM.
- "Keep" blocks survive Heap_ReleaseAllUnkept (used e.g. to preserve saved placement lists across room loads).

### Map data (type 7 resource)
- State 0x03000E28 (0x64 bytes): resource, per-type first/end pointers and counts (6 types), and visited bitsets.
- Entry: +0 type, +2 x, +4 y, +6 id, +8 s16 links (-1 = none). Type 0 entries are 16 bytes with 4 links, types 1-5 are 10 bytes with 1 link (size table at 0x086EF61C).
- Path search is a recursive depth search over links returning distance or -1; PathFollower/MapNav step between nodes using an integer line stepper (LineStep_*).

### Placements
- gPlacementList: +0 room (-1 none), +4 first, +8 end, +0xC cell grid. A saved copy pointer at 0x03000E30 is kept via the heap keep bit.
- Placement records index a 0x1C-stride type table at 0x086F45D4 through their +2 field.

### Collision
- Sensor group membership is a byte array at +0x11..+0x21 (one byte per group).
- Mover: +0 hitbox, +4 owner, +0xA solid-type bitmask, +0xC contact bits, +0x10 flags.
- Solid (moving platform), list head 0x03000E50: +4 next, +8 rider count, +0xC up to 4 riders, +0x1C owner actor, +0x20 hitbox, +0x24 type indexing a handler table at 0x086EF3B8.
- Hit record: +0 side bits, +2..+8 penetration depths, +0xC actor, +0x10 node, +0x14 node group, +0x18 next; chain hangs off sensor +0x24.

### Palettes
- Work colours are 0x00BBGGRR words; Color_Pack converts to RGB555. BG work 0x0300067C (0x400), BG output 0x03000694 (0x200), dirty flag 0x03000680.
- BG cross-fade state 0x03000678 (0x818 bytes). OBJ palette fade state is 0x90 bytes.
- Current global tint r/g/b at 0x03000EB0/B4/B8. Fader struct: +0 flags, +4 level, +0xC/+0xE/+0x10 rgb, +0x12 BG bank mask.

### Save manager
- +0..+8 per-slot status, +0xC global status, +0x10 slot buffer pointers, +0xA4 is gCurrentSaveSlot, +0x120 current slot index.
- Validation codes: 0 ok, 3 bad signature, 4 bad checksum, 6 erased.

### Looping sounds
- 5 slots of 0x20 at 0x03000FE8: +0 refcount, +1 paused, +2 sfx id, +4 handle, +8 volume request (max wins), +0xC pitch request (averaged), +0x18/+0x1C applied values.
- Delayed one-shot queue: 5 entries of 12 bytes at 0x03000FE4.

### Sprites and animation
- Sprite (0x34): +0 anim bank ptr, +4/+8 x/y, +0xC flags, +0x10 bank id, +0x12 palette, +0x14 first tile, +0x16 frame 8.8, +0x18/+0x1A scale, +0x1C palette slot, +0x1D anim, +0x1F frame count, +0x20/+0x21 draw order, +0x2C/+0x30 list links.
- OBJ VRAM is tracked by a bitmap at 0x03000270; tile uploads are queued (64 x 12 bytes at 0x03000670, count 0x0300039C) and flushed by DMA or CPU. Shared banks are bit0 of the per-bank byte array at 0x03000038.
- OAM buffer pointer 0x030002FC (base 0x030002F8); affine matrix count 0x03000668, max 32.
- Actor +0x1C is a pointer to a 0x38-byte AnimChannel, not an inline struct.
- AnimChannel: +0/+1 order, +2 changed-frame (0xFF none), +3 draw flags, +4 anim, +6 frame 8.8, +8/+0xA scale, +0xC/+0xE offset, +0x10 speed, +0x12..+0x18 visibility margins (default -40/+40), +0x1A bank, +0x1C palette, +0x20/+0x24 script time now/previous, +0x28 flags (0x40 always draw, 0x100 ping-pong direction), +0x2C sprite, +0x30/+0x34 links.
- Surprise: existing names Sprite_SetAnim / Sprite_SetAnimKeepTime actually take an AnimChannel and a script {u16 anim, s16 length, u8 *frames}; consider renaming to AnimChannel_* in a later pass.

### Text
- Inline icons: control characters below 0x20 render as small animated sprites; 4 slots at 0x0300100C, 13-entry descriptor table at 0x086EBF8C (char, width, anim mode 0-3, speed), bank 0x74.
- Text layer state 0x03001010 uses the BG layer whose flags include 0x100.
- Page rendering stops at 0x0C (page break); 0x0A is newline; a tick sfx 0x87 plays while typing.
- Line alignment flags: 0x100 centre, 0x200 right. Text sprites pick the smallest of 28 sizes from table 0x086EC05C.
- SPrintf bounds output by the heap-block size of the destination.

### Background
- gBackground: +0 shared chars, +4 mode (0/1/2), +6 record, +8 palette id, +0xC/+0x10 size; per-layer blocks start at +0x14 with 0x54 stride.
- Layer block: +0 first tile, +4 map data, +0x28 char base, +0x2A flags (0x300 off, 0x20 full redraw, 0x8 static, 0x40 no scroll register writes, 0x100 text layer), +0x2C size, +0x2D priority, +0x2E screen base, +0x44/+0x48 scroll.
- Separate row/column streamers exist for map-only layers and for layers that also stream character tiles (layers below index 1 in mode 1, below 2 in mode 2).

### HDMA and blending
- HDMA state 0x03001110: 2 channels x 0x20 (+0/+4 buffers, +8/+0xC front/back, +0x10 destination register, +0x14 count, +0x18 DMA register base, +0x1C disabled, +0x1D stopped). HDma_GetLineTarget returns the back-buffer slot for a register and scanline.
- Blend helpers take a target mask: 1 OBJ, 2/4/8/0x10 BG0-3, 0x20 backdrop.

### Not covered
- Particle pool at 0x0300115C (0x58-byte entries) around 0x080148C4-0x08014DC4, VBlank/HBlank callback helpers 0x08015F0C-0x08016128 (incl. BgTileAnim_Advance), and actor class code from 0x0801649C were not analysed enough to name.

## Player Kong and early actor classes (0x08020000-0x0803FFFF)

### Player Kong: overall structure
- `gGameState+0x14` selects the lead Kong: 1 = Dixie, 2 = Kiddy (checked by rendering anim bank 0 = Dixie, bank 1 = Kiddy; Dixie's bank has the helicopter-spin anim).
  Dixie's state routines live at 0x0803A864..~0x08047F27, Kiddy's at 0x08047F28..~0x08055xxx. Each Dixie state has a Kiddy counterpart;
  the code_06 predicates (0x08062E18-0x08064500) compare `gPlayerActor+0x5C` against one Dixie and one Kiddy address.
- State transition idiom: `actor+0x5C = state; actor+0x68 = 0; CallViaR2(actor, data)` (the new state runs immediately).
  For the player actor, **+0x68 is the frames-in-state timer** (incremented by PlayerKong1_Update unless data+0x3AE is set), not a hitbox.
  Ordinary actors (e.g. DkBarrel) keep a data block pointer at +0x68 and their state timer at +0x6C.
- State routines are called as (actor, playerData). Many states start with `if (actor+0x68 == 0)` entry code (anim, sfx, impulse).
- PlayerKong1_Init -> PlayerKong_InitLeadState -> Dixie initial (PlayerKong_InitDixieState) or Kiddy 0x08047F28.
- PlayerKong_UpdateMain (0x08035B14) is the per-frame core: refresh keys, PlayerKong_ScanSensorHits + PlayerKong_ResolveContacts, switch/team-up checks, then the state routine.
- PlayerKong_ApplyKongSprite (0x0803B888) re-skins a class 1/2 actor for the current lead: anim channel +0x1A = 0/1 (Dixie/Kiddy anim bank), +0x1C = 14/15 (palette). Called on every Kong change, hence heavily called.

### Input mapping (gPlayerData+0x50 held, +0x52 new; frozen while +0x408 set)
- A (1): jump / swim stroke / leave barrel-hang. B (2): roll on ground, run when held with a direction, helicopter spin in the air (Dixie), faster swim/climb.
- Select or L (0x204) new: switch Kongs (PlayerKong_CheckSwitchKongs). R (0x100) new: team-up (PlayerKong_CheckTeamUp; blocked by gGameState+0x1E).
- Switching requires both Kongs (gGameState+0x1B), not blocked (+0x1C), on ground, in stand/walk/run, not carrying and not riding; plays sfx 0xE.
  Lead goes to Dixie_StateSwitch, partner gets 0x0805D778; in water the swim variant is used.

### Dixie state graph (prefix Dixie_State)
- Stand -> Jump (A or buffered jump +0xB4), Roll (B new or roll buffer +0xA2), Run (B + dir), Walk (dir), Crouch (Down), Fall (airborne with y vel > 0x278). Idle anims and a ledge teeter (ground probe ahead returns none).
- Walk max x speed 0x1B0; Run max 0x240; DecelX 0x32 per frame. Turning plays anim 6 and sets data+0x54 bit0; facing flips at anim end.
- Jump: y vel -0x550 (-0x570 when +0x1C4 set); releasing A early cuts height (+0xAC); gravity 0x34 rising / 0x14 alt; B while falling starts the helicopter spin once per jump (+0x1C1), max fall speed then 0x99, air control max 0x230, sfx 0xB. Landing -> Stand. Jump registers a hitbox (group 3) for the Kong and the class-47 helper.
  Several entry wrappers enter the same airborne routine with different anims/impulses (Fall, FallAlt, JumpLow -0x380, Hop -0x100, ClimbJump, ClimbFall, HangDrop, SwimExit). Each one records a different Player_RecordAction id.
- JumpToPos: ballistic jump to gPlayerData+0x40C/+0x410 (y vel -0x400, gravity 0x40, x vel = dx / duration).
- Roll: anim 4, sfx 0x43, speed from a table at +0x9C (0x80..0x1E0); A during roll -> jump; rolling off a ledge -> jump. RollChain re-enters with a faster table when B stays held [tentative].
- Crouch: anim 8; A -> crouch jump. BallJump [tentative]: rolling-ball anim, y vel -0x560, attack hitbox group 4.
- Swim: A stroke (y vel -0x170; -0xC0 with Down; -0x200 with Up), B raises speed 0x130 -> 0x160, sfx 0x1A, camera style 0xB; A near the surface after 10 frames -> SwimExit.
- Climb (vertical rope): up -0x1A0 (B: -0x250), down 0x210/0x240; A + direction -> ClimbJump; off the rope -> ClimbFall. Rope test via Zones_HasTypeAt(x, y, 7).
- Hang (hand-over-hand): anims 19/20, max 0x150 (B 0x2A0); A drops; a vertical rope found -> Climb.
- LoseKong: hit while both Kongs present: KO anim 9, sfx 0x53; after 30 frames gGameState+0x14 becomes 2, both actors re-skinned, partner state 0x080592E4, lead continues as Kiddy (0x08048828). Variants for water, riding an animal, and other contexts.
- TagIn: the surviving partner moves from the stored dead-Kong position (+0x324/+0x328, step +0x32C/+0x330) to the lead over 24 frames, then gets +0x1B4 = 0x82 invulnerability and jumps. Swim variant ends in Swim.
- Die / DieAlt: hit with no partner (gGameState+0x1B == 0).
- Barrel states (barrel actor at gPlayerData+0x33C): Kong snaps to the barrel, fires on A in one of 8 directions at 0x700 (0x300 in water) and then Blasted (flying). Separate routines per barrel collision group: Barrel32 blast barrel (group 30), class 33 (31), class 35 (32), class 21 (44, aims with sine table), group 93, warp barrel (placement +0x16 destination room -> data+0x34A, +0x18 -> +0x34E), EnguardeBarrel group 53 (ToAnimal: spawns the animal buddy, destroys the barrel). BonusBarrel (group 28) and class 28 (group 41) hide the Kong and after 120 frames request a room exit.
- LevelEnd [tentative]: walks right at 0x100 with camera style 3; animal-specific anims when riding.

### gPlayerData (0x428 bytes; pointer at 0x0300085C) fields seen
- +0x00 init phase counter; +0x04 contact bits; +0x08/+0x0C previous x/y; +0x10 previous y vel; +0x18/+0x1C position; +0x20/+0x22 delta; +0x24 frame.
- +0x2C x vel; +0x30 y vel; +0x34 gravity; +0x38 max x speed; +0x3C max fall speed.
- +0x50 keys held; +0x52 keys new; +0x54 flags (bit0 turning); +0x58 u8 in water; +0x5C current anim script.
- +0x70 held object actor; +0x94..+0xA4 roll state (+0x9C speed table, +0xA2 roll buffer, +0xA4 timer); +0xAC jump released; +0xB0 jump start y; +0xB4 jump buffer; +0xB8 camera style.
- +0x1B4 s16 invulnerability frames (0x82 after tag-in, 0x64 elsewhere); +0x1B6 landing type; +0x1C1 spin used; +0x1C2 spin request; +0x1C4 s16 alternate (lower-gravity) physics [tentative]; +0x1C8 actor ref.
- +0x2FC rope x offset; +0x324..+0x330 tag-in position/step; +0x33C barrel actor; +0x34A s16 warp room (-1 none); +0x34E warp entry; +0x350 ridden animal buddy (classes 22-26); +0x358; +0x368 s16 copied from gGameState+0x22.
- +0x3AE stops the state timer; +0x404 rewritten to 0x000200FF every frame; +0x408 input lock; +0x40C/+0x410/+0x414 jump target; +0x41C sfx handle.

### Player actor fields
- +0x68 state timer; +0x74 hitbox; +0x8C collision node; +0xA4 sensor with hit list at +0xC8; +0xCC mover (+0xD8 contact bits, bit0 = on ground; +0xE0/+0xE4 position); +0xEC s16 height above ground; +0x114 gPlayerData pointer.
- Globals: gPartnerActor/gPartnerData; 0x03000890 class-47 helper actor; 0x0300089C u8 set on lead change; gLevelState (0x03000434) +0x14 next game mode, +0x1C = 1 to start leaving.

### The 0x0803A7A4 / 0x0803A748 / 0x0803B888 / 0x0803D608 cluster
- 0x0803A748 and 0x0803A7A4 are **not functions**: they are labels inside PlayerKong_ScanSensorHits (0x080382BC, ~9 KB). That function walks the sensor hit list (records: +0x10 other node, +0x14 collision group, +0x18 next) and switches on the group through a 125-entry jump table; the case bodies are so far apart that the compiler used Thumb `bl` as long branches back to the loop-continue label 0x0803A7A4 (and to 0x0803A744/0x0803A748, a shared tail calling Collision_SpawnHitEffect on the hitbox). That is why they look heavily "called". Other internal labels: 0x080382D4 loop head, 0x0803A592/0x0803A5A0 set flag 1/2, 0x0803A7AE epilogue.
- The results go into a stack flag struct consumed by PlayerKong_ResolveContacts (0x08036E80), which also contains long-branch labels 0x08037CD2 (store new state, clear timer) and 0x08037D9C (common tail).
- 0x0803B888 = PlayerKong_ApplyKongSprite; 0x0803D608 = PlayerKong_DropHeldObject (per-class drop state: class 20 -> 0x0801C454, 17 -> 0x0801F2A0, 15 -> 0x0801FF3C, 18 -> DkBarrel_StateDropped, several enemies -> HeldEnemy_SetDropState; copies x vel when swimming; then HeldObject_ResetMover).

### Collision groups seen from the player side (CollisionNode_Register immediates)
- 3 Kong body (jump), 4 Kong attack (ball jump), 26 carryable barrels (classes 15/17/18/20), 27 collectibles (letters, coins, balloons, bear coin, switch barrel), 28 BonusBarrel, 29 StarBarrel, 30 Barrel32 (blast barrel), 31 class 33, 32 class 35, 33 class 34, 34 EllieCrate, 35 animal buddies 22-26, 41 class 28, 42 banana bunch 29, 43 banana 31, 44 class 21, 49 held barrel, 50 DkBarrel19, 53 EnguardeBarrel, 56 level flagpole, 62 class 54.

### code_02 / code_03 actor classes
- Callbacks in range (gActorClasses): 18, 19, 29-31, 49/347, 54, 68-71, 98-102, 105-106, 120, 125/126, 142/143, 179, 202-203, 214, 241-274, 294-296, 303-326, 346/348, plus PlayerKong class 1.
- Class 18 and 19 both call Player_RestorePartner when broken -> DK-barrel type objects. 18 is carryable (group 26/49; thrown/dropped states); 19 uses group 50 and removes itself when both Kongs are already present in some rooms.
- DropItem_Spawn (0x080231C4) maps drop type 1-15 to classes; used by BootyBird and KocoRed (type from placement +0xA or +0x10).
- Bazuka (98) fires classes 100 (barrel), 101 (TNT), 102 (keg) via three spawners taking (x, y, dir, speed); class 99 shares Bazuka graphics.
- BazzaSpawner_Init spawns class 106 (Bazza's fish, tentative). Arich spawns class 203; Belcha spawns 245 (barrel art), which spawns 246 (Knik-Knak art).
- Kaos_Init spawns 250 (flame art) and 251; Kaos states spawn 252 (flame art) and 257 (chain art). Class 317 is the only non-system actor in Bleak's House; 318/319 are snowballs.
- Classes 29/30 share banana-bunch art; 31/346/348 single banana.
- Not identified: 49/347, 54 (only acts while Dixie hangs; writes placement +0x12 into data+0x84; Konveyor Rope Klash rooms), 68 (coin art, mostly bonus rooms), 70/71, 120, 241-243, 247/248, 253-256, 259-274, 295/296, 303-326 (boss parts whose states are only referenced from ROM tables).
- Several Destroy callbacks are 4-byte `bx lr` stubs that the generator left as .incbin; listed in symbols/us.sym as missed functions.

## Lead/partner Kong states and the history replay (0x08040000-0x0805FFFF)

Nearly all of this range is Kong code: lead-Kong state routines, partner-Kong replay and the history ring.
States were matched to inputs with the mGBA harness: `watch` on `gPlayerActor+0x5C` (0x03004E7C) and
`gPartnerActor+0x5C` (0x030050BC) in Lakeside Limbo (room 2) and Bazza's Blockade (room 14), with
`gGameState+0x1B` poked to 1 so the partner is present. Animal buddies were spawned with `Actor_Spawn(class, x, y)`.
`[emu]` in symbols/us.sym means the state was seen in the emulator. "twin" means the byte-for-byte parallel copy of a
seen state for the other Kong (same size, same named callees, same referrers).

### Kong identity and the code copies
* `gLeadKong` (gGameState +0x14): 1 = Dixie, 2 = Kiddy. Class 1 (`gPlayerActor`) is always the Kong you control and
  class 2 (`gPartnerActor` 0x0300087C, block `gPartnerData` 0x03000894) is always the follower. Swapping the lead or
  losing a Kong moves the identities between the two actors. It does not swap the actors.
* Every state routine exists twice, once with Dixie's animations and once with Kiddy's:
  * lead Dixie: about 0x08035000-0x08047F00 (code_03 base moves; code_04 animals, barrel, team-up);
  * lead Kiddy: 0x08047F28-0x08054B00;
  * partner Dixie: 0x08059250-0x0805C1xx;
  * partner Kiddy: 0x0805D26C-0x080600xx (continues into code_06).
* Player block +0x3F7 = 1 when the block belongs to Dixie. PlayerKong2_Update sets it from gLeadKong. It chooses
  the copy (`Dixie_UpdateRiderOffset` Dixie / `Kiddy_UpdateRiderOffset` Kiddy, physics, replay targets).
* Partner predicates 0x0805C778-0x0805CE10 each compare `gPartnerActor+0x5C` with the Dixie and the Kiddy copy of a
  state. They are a convenient pairing table. 0x0805CBA8 and 0x0805C860 are byte-identical copies of 0x0805C778 and
  0x0805C7A4.

### Player block (0x428 bytes, actor +0x114), fields seen here
| off | meaning |
|-----|---------|
| +0x2C/+0x30 | x / y velocity (y > 0 = falling) |
| +0x34 | gravity (8 underwater, 0 while riding; 0x46 or 0x28 on land) |
| +0x38/+0x3C | max x speed / max fall speed |
| +0x50/+0x52 | keys held / new (copied from gKeysHeld/gKeysNew, or from the snapshot for the partner) |
| +0x58 | u8 underwater flag (halves animation speed; selects swim physics) |
| +0x5C | current animation script (ROM 0x086ED9xx-0x086EE4xx) |
| +0x6C | object in reach (Ellie grabs a barrel when it is set and B is held) |
| +0xB4 | jump buffer (Player_UpdateJumpBuffer) |
| +0x14D | s8 Ellie water count (R squirts only when non-zero) |
| +0x350 / +0x358 | ridden animal actor / animal type = its class (0x16 Ellie, 0x17 Enguarde, 0x18/0x19 Squawks, 0x1A Squitter) |
| +0x370 / +0x374 | Squitter web cooldown / web-platform actor |
| +0x3F5 / +0x3F6 | partner resync / rejoin request flags (Partner_Follow, PlayerHistory_Advance sets +0x3F6) |
| +0x3F7 | 1 = Dixie's block |

* Actor flag 0x40 = not drawn. PlayerKong1_Update clears it every frame, and partner "hidden" states set it.
* Actor +0xD8 = mover contact bits: bit0 floor, bit3 ceiling. +0xEC is mover +0x20 (s16, set to -1 before the sweep).

### History snapshot (0x3C bytes, written by Player_RecordActionAt)
+0 status (0 new, 2 consumed, 3 re-queued), +4 action, +8/+0xC x/y, +0x10 `gPlayerHistorySeq`, +0x12 frame consumed,
+0x14 frame recorded, +0x16/+0x18 keys held/new AND mask, +0x1A/+0x1C/+0x1E vx/vy/gravity, +0x20 contact bits,
+0x22 underwater flag, +0x24/+0x26 pending position offset (block +0x20/+0x22; applied by PlayerHistory_ApplyDelta),
+0x28 sprite time, +0x2C animation script, +0x30 actor flags (bit0 facing), +0x34 actor +0x68, +0x38 actor +0x74.
* Recording is skipped while gGameState +0x1A is set.
* In the emulator the partner replays about 25 frames behind the lead.

### Action ids (Player_RecordAction) -> partner replay (Partner_ReplaySnapshot)
* 1 idle/walk.
* 2-0x0C: jumps (several entry stubs at 0x08059BDC-0x08059C38 / 0x0805DB7C-0x0805DBD8 all end in StateJump).
* 0x0D/0x0E roll, 0x10/0x11 crouch, 0x12-0x15 other lead moves (not identified).
* 0x16-0x19 Ellie, 0x1A-0x1E Enguarde, 0x1F-0x22 Squitter, 0x23 Squawks.
* 0x26-0x2D: lead inside something; the partner hides (tiny states, see below).
* 0x30-0x37: barrel carrying (0x33 maps to the partner jump).
* 0x39/0x3A swim, 0x3B animal dismount, 0x3C rejoin (written by Partner_Follow at the lead's position, 20 px
  higher, or 32 px lower in water), 0x3D/0x3E death variants, 0x4B lead swap.
* 0x4C-0x4F are recorded by PlayerKong2_Update:
  * 0x4C: no partner (gGameState +0x1B clear; the partner goes to StateAbsent);
  * 0x4D/0x4E/0x4F: gGameState +0x1C/+0x1D/+0x1E events.
* 0x50-0x5A: other lead moves.
* The partner's jump table covers 2-0x5A. Below 2 it does `bl 0x08058698`, which is only the epilogue of
  Partner_ReplaySnapshot (a "bl" used as a long branch; not a real function).

### Partner logic
* PlayerKong2_Update:
  * forces CatchUp when the lead is in a swim state;
  * handles the gGameState flags;
  * calls Partner_UpdateMotion.
* Partner_UpdateMotion: if the lead is in its swim-switch state, the partner moves on its own physics
  (`*_MoveSwimming`). Otherwise it calls Partner_Follow.
* Partner_Follow (0x08056664-0x08057EAA, one function; 0x08056BC6/0x08057884/0x08057CE6 are internal labels
  reached with b/bl):
  * scans the lead's contact list (+0xC8) for certain classes to request a resync;
  * on resync, re-records action 0x3C at the lead so the partner reappears;
  * otherwise consumes snapshots with PlayerHistory_ReadNext and Partner_ReplaySnapshot;
  * copies the lead's animal pointer and type while riding along;
  * runs MoveSwimming or MoveOnLand by the underwater flag.
* Team-up seen in the emulator:
  * R lifts the partner (lead TeamUp, then TeamIdle/TeamWalk/TeamJump; partner Carried);
  * B throws (partner Thrown, then ReturnToLead; on arrival it is picked up again automatically);
  * R again puts the partner down (TeamSplit).
* L or SELECT swaps the lead: Dixie goes to 0x0803B558 and Kiddy to Kiddy_StateSwapOut. The partner goes to StateSwap,
  then the identities swap.
* Hit with a partner (land): lead 0x0803A870, then the other Kong takes over (Kiddy_StateTakeOver). The partner side
  goes through StateFrozen, then StateLost (the knocked-off Kong), then StateAbsent.
* Hit alone: 0x0803DE60 (death). In water: 0x0803AF0C, then Kiddy_StateSwim.

### Animal buddies (classes outside this range, identified here)
* Class 37 ("EllieCrate") is a generic animal crate. Placement +8 = 0..4 maps to class 22/23/24/25/26
  (`EllieCrate_GetAnimalClass`). Lakeside Limbo uses param 0.
* Spawned in the emulator: 22 = Ellie, 23 = Enguarde, 24 = Squawks (green parrot), 26 = Squitter, 27 = Parry (small
  bird, not ridden). 25 shares 24's code; it is probably the purple parrot (not checked).
* Jumping onto 22/23/24/26 enters the matching Dixie_State* group. L/SELECT dismounts (Player_DismountAnimal).
* Riding controls seen:
  * Ellie: B+direction runs; A jumps.
  * Squitter: B+direction runs; A jumps.
  * Enguarde: A/B attack (~16 frames); R held is a separate state.
  * Squawks: one state only.

### Other notes
* Generator misses (state routines only referenced as data; not proposed, 4-12 byte functions):
  * 0x0805A7B8/C4/D0/DC/E8/F4, 0x0805A800/0C/18 and the Kiddy copies 0x0805E80C-0x0805E86C: "hide" states (set
    flag 0x40);
  * 0x0805ADF0/0x0805EE18, 0x0805B2D8/0x0805F340, 0x0805BD1C/0x080600AC, and 0x0805DB88.
* Unnamed but structured:
  * 0x08040318/0x08040400 (Kiddy 0x0804DD18/0x0804DE00) are death states listed by `Player_IsDying` with
    0x0803DE60/0x0803DD10; 0x08040318 requests song 7 and the animal cry.
  * 0x080468E8 (action 0x38) sends the partner to 0x0805EE1C/0x0805ADF4.
  * 0x08058BB4: big shared partner contact handler.
* Outside the range: `PlaySfxDelayed(delay, sfx, volume, pitch)` queues a delayed SFX (5 slots x 12 bytes at
  *0x03000FE4, played by `LoopSfx_UpdateAll`).
* Actor classes with callbacks in this range:
  * 2 (partner Kong), 50 (flagpole), already named.
  * 48: invisible trigger, collision group 0x37; on contact it writes placement +8 into lead block +0x34A; water
    rooms.
  * 51: Lakeside/Tidal/Kreeping/Stormy.
  * 52/53: breakable object; when hit: sfx 0x14, debris via `BreakableWall_SpawnDebris`, then destroyed.
  * 197/198: hidden for a random 60-239 frames, then plays its animation once; factory levels.
  * 284-289: no placements.
  None of these could be identified on screen, so no class names are proposed.

## Player helper library and actor classes (0x08060000-0x0807FFFF)

### What the shared library at 0x080624DC-0x08065042 is
Most of it is a **player helper library**. It is called mainly from the Kong code in code_03-05, and from enemies and barrels for a few helpers.
* **~45 `Player_IsXxx` predicates.** Each compares `gPlayerActor->+0x5C` (the state routine) with a fixed set of state functions.
  * There are two parallel state machines, one per Kong. Dixie's states are in 0x0803A8xx-0x08047xxx and Kiddy's in 0x08048xxx-0x08054xxx.
  * Predicates that test only one Kong's set pick it from gGameState +0x14 (`gLeadKong`). Some use `== 1` (Dixie) and some use `== 2` (Kiddy).
  * Examples of Dixie/Kiddy pairs: idle 0x0803BC64/0x08049A24, walk 0x0803C1D8/0x08049D8C, jump 0x0803C7CC/0x0804A3A0.
* **How the state names were checked (emulator).** I used the mGBA harness. I entered Lakeside Limbo (room 2) from `us_map.state`, pressed keys, and logged the u32 at actor+0x5C (`watch`).
  * Observed: idle 0x0803BC64; RIGHT -> walk 0x0803C1D8; A -> jump 0x0803C7CC; B -> roll 0x0803D834, then run 0x0803C3C8 while B+RIGHT is held; DOWN -> crouch 0x0803DBBC; SELECT -> swap 0x0803B558.
  * Fish Food Frenzy (room 18) start: swim 0x0803B90C.
  * Falling in the water, or enemy contact with only one Kong: 0x0803DE60 (death). Enemy contact with the partner present: 0x0803A870, then Kiddy takes over (0x08048828).
  * The partner was restored with `call 0x08064E78` (Player_RestorePartner) and a Sneek was spawned via Actor_SpawnFromPlacement.
  * R starts team-up: Kiddy states 0x08053BBC (pick-up), then 0x08053E80 (team idle). A -> team jump 0x0805438C. B in the air -> 0x08054558 (throw).
  * Dixie's helicopter (A again in the air) did not change the state routine.
* **Predicates left unnamed** (states not identified). Format: function: Dixie state / Kiddy state.
  * 08062E18: 0803AB44/08049050
  * 08062E44: 0803E92C/0804C240 (one of the barrel states)
  * 08062E70: 08047ABC/08054690
  * 08062E9C: 08044058/080510B0
  * 08062EC8: 0803E304/0804BC18
  * 08062EF4: 080468E8/080534BC
  * 08062F20: 0803FC38/0804D538
  * 08062F4C: 0803F7B0/0804D09C
  * 08062FA4: 0803E284/0804BB98
  * 08062FD0: 0803AF0C/08049418
  * 0806302C: 0803B1C8/08048718
  * 08063098: 0804577C/080523E0
  * 080630C4: 0803AC94/080491A0
  * 0806311C: 080467F4/08053414
  * 080631F4: 0803F748/0804D034
  * 08063278: 08045868/080524E4
  * 080632D0: 08045E3C/08052A9C
  * 08063434: 08043CC0/08050D18
  * 0806355C: 08046C68/0805383C
  * 08063640: jump variant 0803CCD8/0804A788
  * 080636D8, 0806371C, 080637DC, 0806388C, 080638B8, 08063910-08063A9C (single-state checks)
  * 08063B98: 08047E44/08054A34
  * 08063BC4: 080400CC/0804DACC
  * 08063C1C: throws, a superset of Player_IsTeamThrowing
  * 08063DA8: 0803A864/08048D64
  * 08064FBC: lead-specific Player_IsExitingRoom
  * Once the code_03-05 states have names, these can follow.
* Unreferenced code at 0x08063DD2-0x08064057 (about 0x286 bytes, not disassembled as functions) looks like an unused remount routine.
* A missed function at 0x08064080 writes a u16 to player data +0x404, and also to the partner's when both Kongs are present. Its meaning is unknown.

### Player block fields (gPlayerData, 0x428 bytes) seen here
* +0x2C / +0x30: x / y velocity (s32). This is not the Motion struct.
* +0x50 / +0x52: held / new keys, copied from gKeysHeld/gKeysNew each frame unless +0x408 is set (scripted input, Player_SetScriptedInput).
* +0x58: in-water flag (Player_UpdateInWater).
* +0x340 / +0x344: cleared / set by Player_BlastFromBarrel.
* +0x350: ridden animal actor. +0x354: its id (+0x0C). +0x358: its class (0x16-0x1A).
  * Class 0x16 is the only animal that gets a separate swimming ride state, and it uses a deeper water threshold (44 px instead of 28 px).
  * Classes 0x18 and 0x19 share code.
  * Which animal is which is not verified.
* +0x3C4..+0x3D0: "Press START to continue" blink timer, toggle and text sprite.
* +0x408: scripted-input flag. +0x40C / +0x410: arguments of Player_StartLaunchJump.

### Collision messages (actor +0x94)
* Hit record (0x1C bytes, filled by Collision_TestPair):
  * +0: side bits (1/2 x sides, 4/8 y sides); +2..+8: overlaps in px;
  * +0xC: the node's actor; +0x10: the node; +0x14: the node group; +0x18: next record in the sensor's list (sensor +0x24).
* **Collision node +0x14 is a message slot.** With the node at actor +0x80, that is **actor +0x94**.
  * A sensor owner that touches a node writes a code there, e.g. `hit->node->+0x14 = 0x13` before Collision_SpawnHitEffect.
  * The touched actor's update reads it first and clears it. Naming pattern here: `Xxx_HandleMessage`.
  * Codes seen: 1 = KONG letter collected; 3 = Koin shield hit; 0x0C-0x10 = Koin defeated; 4 = player entered the ghost barrel.
* **Platforms** (Platform family, Nid, Koin) keep a rider list instead of a plain node at +0x80 (and others at +0x88/+0x98/+0xB0/+0xC8):
  * +8 count, +0xC up to 4 mover pointers. Each mover's +4 is the rider actor.
  * Solid_AddRider(mover, list) appends (out of range). Solid_HasRider(list, mover) tests membership (out of range).
  * Platform_CarryRiders moves the riders by the platform's displacement and resets the count each frame.

### Effects
* Effect_Spawn(type) allocates one of 100 0x40-byte effect objects (count 0x03000854, pool 0x03000858, active list 0x0300088C/0x03000828):
  * +0x20 type; +1 layer from 0x03000320; +0x2C/+0x30 position.
* HitEffect_Create uses type 0x31. The value at 0x03000320 is also passed to Sprite_SetOrder as a default layer. Its exact meaning is uncertain, so it is not named.

### Level state (gLevelState, 0x03000434) and level flags
* gLevelState +0x14: next game mode, copied to gNextGameMode by Level_CommitNextMode. +0x1C: exit phase (1-3 = leaving, Level_IsLeaving). +0x3C: water surface y.
* Level_ExitToMap sets exit mode 4 (world map). Level_ExitToGameMode3 sets exit mode 3.
* Level record +0x14 flag bits, confirmed against record names:
  * bit 0 = bonus room (exactly the 93 "BR" rooms; Room_IsBonusRoom);
  * bit 3 = level has water (Room_HasWater).
* A hit in a bonus room plays song 7 (Bonus Lose) instead of losing a Kong.

### gTerrain users in this range
* Every gTerrain reference in code_06/07 is an actor init or state that calls two code_00 helpers:
  * Terrain_GetGroundY(terrain, x, y): ground y below the point, or y unchanged if there is none. Used to snap spawns to the floor.
  * Terrain_GetGroundDistance(terrain, x, y): ground y - y, or -1 if there is no ground. Used to measure distance to the floor.
* Both wrap Terrain_FindGroundBelow(terrain, x, y, flags). It starts 8 px above y, scans the grid rows downward, and takes segments that span x (flags 0xA9, with a side mask). It returns the interpolated segment y, or -1.
* Krimp_InitCommon, Krumple_InitCommon and KuffNKlout155_Init are therefore not terrain code. 0806BAA8 is the shared init of classes 72/73 (hitbox, node group 0x47, mover, snap to ground). 0806C550 is class 155's init.

### Classes / other
* KONG letters: the collected flags are 4 u32s at 0x030003C4 (base 0x030003C0 + 4). The update/destroy callbacks shared by classes 10-13 were unnamed only because actor_names gives each letter its own base name.
* GhostBarrel placement fields:
  * +0x0A: shown time; +0x0C: hidden time (value * 60 / 256 = frames);
  * +0x0E: used for the initial timer (exact meaning unchecked); +0x10/+0x12: a point handed to the camera (Camera_SetTarget) while loaded, or -1;
  * +0x14: allowed-direction mask (high byte 0xFF = random from the mask).
  * Directions for Player_BlastFromBarrel: 0 = up, 4 = right, 8 = down, 12 = left. The speed table is cos/sin of 22.5 and 45 degrees (0xEB, 0xB5, 0x64).
* TradeItem_IsCollected / TradeItem_GetAnimBank / TradeItem_IsHeld (23/13/24 calls) take a 12-entry index.
  * TradeItem_IsCollected tests a game flag per index (0x30-0x37, 0x13, 0x20, 0x2F, ...).
  * TradeItem_GetAnimBank (0x08073E64) maps the index to the item's HUD sprite animation (0x17B-0x188).
  * TradeItem_IsHeld combines them. Callers are hut/NPC code in code_09/0A. These are probably per-Brothers-Bear progress checks, not named.
* SaveSlotSummary_Create / SaveSlotSummary_Destroy build and free the 6 sprites of a save-slot summary (SaveSlotSelect, GameOverSave). They are not named because the sprite contents were not checked.
* Bubbles_Init / Bubbles_Update / Bubbles_Draw are init / update / draw of a 3-layer object (+8, +0x60, +0xB8) used by code_08/0A scenes. Not named.
* Unidentified classes with code here: 0, 36, 39-42, 47, 56, 72/73, 80, 82-85, 90-94, 107-110, 116, 118, 119, 121/122, 132/133, 135/136, 141, 146-153, 155, 157-160, 165-168, 170-173, 177, 181-183, 186-190, 193, 194, 200, 201, 215, 316, 320-322, 333-341, 344, 345, 350, 351.
  * Their state routines were not named.
  * Note: 0x0806ABB8 is already named Kopter_Init (class 91), but class 91 is not in actor_names.CLASSES.

## Game modes, room effects, world map and minigames (0x08080000-0x0809FFFF)

### Game modes / screens
- Several modes follow one pattern: Init / Update / FlushVideo (flushes the palette, then OAM), plus a state struct reached through an IWRAM pointer. State struct: +0 state, +4 previous state, +8 "state changed" flag.
  - world map 0x03001214, world-map event 0x03001210, Funky 0x03001218, Swanky 0x0300121C, Cranky's Dojo 0x03001220, Banana Bird cave 0x03001224, credits 0x03001228, All-Time Greats 0x0300122C, end sequence 0x03001230.
- Mode 4 enters the world map. Mode 5 returns to it and runs a pending world-map event (gs+0x108, values 1-8). Mode 6 = Funky challenges, 7 = Swanky's Dash, 8 = Cranky's Dojo, 9 = Banana Bird cave, 11 = End Sequence (room 227), 12 = credits, 13 = All-Time Greats.
- gs+0x08 = play time in frames. All-Time Greats shows it divided by 3600 (whole minutes).

### Level record flags (+0x14), as used by the Room_Is* helpers
- 0x2 boss, 0x4 normal level, 0x10 world-map rooms 153-162, 0x40 and 0x20000 snow levels (plus their bonus rooms), 0x200 hut rooms, 0x400 a group of barrel/vehicle-style levels, 0x1000 Banana Bird caves (rooms 204-218), 0x8000 End Sequence, 0x80000 credits (room 232), 0x100000 hero pages (rooms 236-238). Record +0x38 = song id (used by Room_PlayMusic).

### Room effects (RoomFx)
- RoomFx_Init (0x08085070) switches on gBackground+6 (room id - 2) and sets up the effect for that room: a scanline/HDMA table (HDma_Setup), frame callbacks at 0x030011B4/0x030011B8 (FrameHooks_Set), and a VBlank hook at 0x03001180 + gVBlankCallback (FlushHook_Set). Each effect usually has an Init, a per-frame routine and a VBlank routine. RoomFx_Update (0x08085884) runs every frame.
- The snow and underwater effect names are tentative.

### Riverside Race timer
- gs+0x9C = current time in frames (capped at 35940), gs+0x98 = best time, gs+0xA0 = split time. Brash's time is 4500 frames (1:15.00). "Beaten" means the time is 4499 or lower.

### World map
- gs+0xE4 = area: 0-8 = the eight lettered worlds in room order 154-162, 9 = main map (room 153). gs+0xE8 = current node, gs+0xCC = vehicle (1-4, actor classes 59-62).
- Node table, one per area, 0x20-byte records (first one at 0x086EF65C): +0 id, +4 up / +8 right / +0xC down / +0x10 left neighbour, +0x14 room entered with A (-1 = none), +0x18, +0x1C unknown.
- Node states: 0x1C bytes each. The array is at map state +0xA8 and its count at +0xAC. They are built from type-7 object list 0. Bytes +8..+0xB = flags saying whether the path in each direction is open.
- Class 57 = lead map Kong (+0xA0 current node, +0xA4 target node). Class 58 = partner Kong, spawned only when gs+0x1B is set.
- 0x08089208 (not named) sends the partner to a vehicle-specific routine depending on gs+0xCC.

### Shared craft control block
- Found at actor+0xE8 for map vehicles 59-62, and at actor+0x110 for Funky classes 229-232, 234, 235, 238, 239.
- +0 keys pressed this frame, +2 keys held (GBA key bits), +0x10/+0x14 heading (direction << 11), +0x4C steering threshold, +0x58 input lock, +0x64 thrust.
- Engine sound: +0x74 playing flag, +0x78 idle pitch, +0x7C thrust pitch, +0x80 ramp, +0x84 current pitch, +0x88 range.

### Funky's challenges
| # | challenge | room | class | text id |
|---|-----------|------|-------|---------|
| 0 | Destroy | 0xB7 | 229 | |
| 1 | Disarm | 0xB9 | 229 | |
| 2 | Protect | 0xB8 | 230 (hovercraft) | 169 |
| 3 | Race | 0xEA | 231 (turbo ski) | 170 |
| unused | slalom | 0xEB | 232 | |

- Records are s32 values at gs+0x1CC + 4*i. For challenges 0-2 a higher value is better; for the race a lower value is better. Initials are at gs+0x1C0 (0x03000600), 3 bytes per challenge.
- Timer state is at Funky state +0x38. The result is at gs+0x1AC and the result flag at gs+0x1B0.
- The records seem to be saved at global save +0x61..+0x64 (inferred from the copy code).

### Huts (Brothers Bear, Funky, Cranky, Wrinkly, Swanky)
- There are three tables indexed by hut index (hut screen data +0xC, set in HutScreen_Init from the room): Init 0x086F3C20, Update 0x086F3C6C, Draw 0x086F3CB8.
  - 0 Bazaar, 1 Blue, 2 Blunder, 3 Boomer, 4 Benny, 5 Bjorn, 6 Bazooka, 7 Brash, 8 Blizzard, 9 Baffle, 10 Funky, 11 Cranky, 12 Wrinkly, 13 Swanky, 14 Bachelor, 15 Barnacle, 16 Barter, 17 Bramble, 18 Banana Queen.
  - The Wrinkly and Swanky handlers are in 0x080A.... (outside this range).
- Most Draw entries are 4-byte `bx lr` stubs that the generator missed. Only the ones with real code got names.
- The hut NPC class table is at 0x086F3D04 (class 208 = Benny; classes 204/210 share one Init/Update).
- Menu helpers live in 0x080A1xxx: init ChoiceMenu_Init, add item ChoiceMenu_AddItem, ChoiceMenu_SetCursor, input ChoiceMenu_Update, draw ChoiceMenu_Layout, destroy ChoiceMenu_CloseWindow. Menu item record: +4 u16 text id, +6 u16 line (0xFFFF = none).

### Swanky's Dash
- State: +0x18 rotation, which wraps inside (-1.0, 1.0); +0x1C distance travelled; +0x28 time; +0x2C pickup counter.
- The track object list is made of 8-byte records {class, a, b, distance}, reached through the table at 0x086F10C0. It spawns classes 327, 329 and 330.

### Cranky's Dojo
- Class 331 = player Kong, class 332 = critter. Critters are spawned from the left or right at per-lane heights.

### Banana Bird cave
- Crystal classes 276-279, class 275 = bird (tentative). The game is a d-pad sequence-repeat game.
- The cave-cleared flags are reached through the table at 0x080E2040, and the sfx per crystal through the table at 0x080E2078.

### All-Time Greats
- gs+0x1EC = names (stride 4), gs+0x200 = u16 minutes, gs+0x20A = rating (completion / 4).

### Generator-missed stubs
- These class-table callbacks are 4-byte `bx lr` stubs with no thumb_func_start. They are listed in symbols/us.sym with a comment saying so: 0808BEDC, 08088EC8, 08098004, 08097ABC, 08099328, 0809932C, 08099378, 0809937C, 0809B938, 0809B9A8.

## Game flow, save, HUD, level state and sound (0x080A0000-0x080DFFFF)

### Level table (+0x14 flags and other fields), proven from accessors + table dump
- `+0x14` bit 0 bonus room (every BR record), bit 1 boss (the 9 boss rooms), bit 2 "level" (levels, bosses,
  Exit rooms; GameMode_GoToRoom sends them to mode 1), bit 3 water (gates WaterLevel_Update and the water-surface
  checks in actor code), bit 4 world maps (no accessor in this range), bit 9 huts/backdrops, bit 11 Bleak's House
  only, bit 15 End Sequence, bit 19 CREDITS, bit 20 HEROPAGE 1-3, bit 12 the Brothers Bear caves.
- Unexplained bits (accessors given structural names): 0x20, 0x40 + 0x20000 (both exactly on Skidda's Row,
  Tearaway Toboggan, Lemguin Lunge + their BRs), 0x80, 0x100, 0x400 (Rocket Barrel Ride, Tracker Barrel Trek,
  Barrel Drop Bounce, Squirt's Showdown; used by the actor "plane" code, which also counts type-3 room markers left
  of an actor's x and reads terrain bit 0x2000), 0x2000, 0x4000, 0x10000 (the pipe levels), 0x40000.
- `+0x20` of a BR record = its parent level's room index (levels have 0x99+world there).
- `+0x28` = DK Coin bit index (0..45). `+0x2C` = Bonus Coin bit index (BR rooms 0..97; Belcha/Barbos/Kroctopus/
  Kastle Kaos records also carry one).
- `+0x40/+0x44/+0x48` = bonus type / time / target. Bonus types confirmed in code: type 1 bananas
  (Banana_Collect counts gGameState+0x70 down and the banana sprite changes to anim 0x6E), type 2 uses an extra
  counter (0x03001264) seeded with the target, type 3 timer only (find the coin), type 4 uses the class-121/122
  pickups and its own HUD block (stars, per the bonus prompt list) [tentative].
- Table at 0x087000EC: 47 room indices (non-boss levels + Trev's), -1 first, 999 terminator; Room_GetLevelSlot
  maps Exit rooms 150/151/152/228 to their parent first.

### gGameState fields learned
- `+0x04` cheats entered (Options), `+0x06` cheats active on this file (copied from +4 on load/new game; bits 0x40/
  0x80 cleared on load). Cheats_Apply decodes +6.
- `+0x08` play time in frames (PlayTime_Tick, cap 59:59:00). `+0x0C` 3-letter name: GameState_InitNewFile writes
  bytes 'F','K','D' there (SaveSlot_Unpack later overwrites).
- `+0x6E` banana count (100 -> one extra life via ExtraLife_Queue(60,1)); `+0x70` remaining target in bonus rooms
  of type 1/4.
- `+0x80` level status, 2 bits per level number (record +0x1C): new file = 1 everywhere, 2/3 = cleared (both count
  4 quarter-percent in GetCompletionQuarters; cheat bit 8 sets every level to 3).
- `+0x90` level exit type: 1 normal finish (Level_FinishToMap), 2/3 boss defeated (3 when lead Kong +0x14 == 2),
  4 quit from the pause menu / bonus room quit.
- `+0xC9` bit 0: title/music player/save select go straight to screen 3 (main menu) instead of the given screen
  (probably "Extras unlocked") [tentative].
- `+0xE4` world-map location: Dojo/Swanky rooms are chosen from it (1-8 -> Dojo 2-9, else Dojo 1; 1-7 -> Swanky
  2-8). InitNewFile sets 9 (and +0xE8 = 10).
- `+0x10E` requested frontend screen; `+0x110` fallback screen (set to -1 on entry, copied to `+0x10C` on exit);
  `+0x112` room of the requested screen; `+0x114` room currently loaded. `+0x118` count / `+0x11C` u32 stack for Frontend_PushScreen/PopScreen (huts push the
  room to return to, followed by -1).
- `+0x140` (9 x 3 names) / `+0x15B` (9 bytes) Dojo global records; `+0x164` (9) per-file Dojo bests (slot +0x67).
  `+0x184` (8 x 3 names) / `+0x19C` (8) Swanky global records; `+0x1A4` (8) per-file Swanky bests (slot +0x70).
  "Best" = higher score wins (strict >).
- `+0x216` SFX volume, `+0x218` music volume (0x100 = full). Music volume per song = base (0x5A/0x50/0x46/0x28
  by song) * +0x218 >> 8, set with Snd_SetMusicVolume after each song request.

### gLevelState (0x03000434, 0x98 bytes, allocated per room by Level_AllocState)
- `+0x04` s16 iris radius seed (0x100, or 0x60 in room 0x29), `+0x14` next game mode, `+0x18` paused (Start),
  `+0x19` phase-changed flag, `+0x1C` phase (0 iris opening, 1-3 leaving with iris close, 4 active), `+0x20`
  previous phase, `+0x28` room, `+0x3C` water surface y 24.8 (0x3FFFFFFF none), `+0x40` target, `+0x44` speed,
  `+0x4C` looping water sfx handle, `+0x58` shake timer, `+0x5C/+0x60` shake offsets, `+0x64/+0x65` layer masks
  (bits 0-3), `+0x68/+0x6C/+0x70/+0x74/+0x7C` boss-victory state.
- GameMode_IsLeaving dispatches on gGameMode: 0 frontend phase 3, 1/2 Level_IsLeaving, 3 BonusRoom_IsLeaving.

### Game mode 3 is the bonus room mode
- EnterGameMode3 runs BonusIntro (challenge text with the target count, format at 0x080E38A4), then BonusRoom
  states 0 iris open, 1 play (timer from record +0x44), 2 won (BonusRoom_Win, Bonus Coin collected),
  3 back to the level (mode 1), 4 failed (timer ran out -> song 7, or BonusRoom_Fail from player code),
  5 quit to map (exit type 4, mode 4). Each start sets gSongSection to a counter cycling 0-2, so the bonus song
  starts at a different section each time.

### Frontend menus
- MenuList: header {head, tail, focus, count}, 0x30-byte widgets {+0 id, +0x24 handler(list, widget, event),
  +0x28 prev, +0x2C next}. Events 1 create, 2 destroy, 3 draw, 4 focus, 5 unfocus, 6-9 L/R/U/D, 10 A, 11 B.
- ChoiceMenu (hut options): params {s16 count, s16 colour, s16 window x,y,w,h (-1 = none), s16 centre x,y};
  0x18-byte items {+0 used, +4 sprite, +8 w, +0xA h, +0xC def}; def {u32 type (0 text, 1 sprite), s16 id, s16 id2,
  u32 layout, ..., +0x10 value}. Update returns the def value on A, -1 on B, 0 otherwise; items whose value is 0
  are skipped by the cursor. Highlight = colour | 0x1000.

### HUD (Hud_Init / Hud_Update)
- One block per counter: 0x0300127C Bonus Coin, 0x03001260 DK Coin, 0x0300126C Bear Coin, 0x0300125C cogs
  (sets gGameState+0xB8 bits, counts flags 0x57-0x5A), 0x03001278 a flag-based item (sets one of flags
  0x3A-0x4D, count shown = number set), 0x03001268 another item used by hut scripts, 0x03001270 bonus type-4
  stars, 0x03001264 bonus type-2 counter, 0x03001274 flying icons, 0x03000FEC flying bananas,
  0x03000258 extra-life queue.
- Collect calls convert world -> screen and start a linear flight (HudFly_Start/Step, 0..256 progress) to the
  counter; the bit/count is committed when it arrives (HudXxx_Update).
- Collectors found by call graph: Bonus Coin class 68, Koin 115 (DK Coin), BearCoin 69, cog class 71, stars 121/122,
  class 189 for the 0x03001268 block (identity unknown).

### Sound
- SoundVCount (IrqVCount) runs the sequencer: Snd_ProcessSongRequest, which skips the sequencer step while
  0x030013E8 == 1 (two tiny setters at 0x080AF2AE/0x080AF2B6, and a getter of 0x03003D2C at 0x080AF27C, are
  not referenced anywhere; they sit in an .incbin, not generator function starts).
- gSongSection: on a song start, each track skips forward to the first marker event (0x68, value == section);
  songs 10 and 12 always start from the beginning (PlaySong).
- Channel volume = gMusicVolume (track >= 0) or gSfxVolume (track < 0) x track volume x track pan factor.
- Sfx_Release: state 0x11 -> 0x12 (used to stop the looping water sound and the pause-time loops).

### Other
- IrisWipe: four scaled quarter sprites (anim 0x4B from the one-entry table at 0x087000E8) + WIN0 box at the
  screen centre; radius +0x14 grows/shrinks by 0x20 + r/16 per frame; Update returns 1 and frees when done.
- Bananas: Bananas_InitForRoom is a 233-case jump table of per-room layouts (0x080D27xx..); bananas are drawn by a
  callback sprite and collected by distance to the player; flying bananas go to (20,20) in 30 frames.
- Lives: ExtraLife_Queue(delay, n) slots; Lives_Add1 caps at 99. Bear Coins cap at 99.
- 0x080DD900+ library: memcpy (0x080DF4AC), fp-bit soft double (__adddf3 = unpack x2 + _fpadd_parts + pack;
  __floatsidf; __fixdfsi), used only by RocketRushRocket_ApplyThrust/RocketRushRocket_ApplyBoostThrust (int + 2.5 as a double, then back to int; an earlier note read this as a multiply). The retail ROM also holds an unreferenced __muldf3/_fpmul_parts.
- Lfsr33Step_FromThumb is a Thumb `bx pc` veneer whose ARM half branches to Lfsr33Step (0x08015AF4).
- Not named (unclear): the frontend raster effect at 0x03001238 (SpriteWave_Init..IrqSafeList_Remove, HBlank-style list),
  per-hut scripts at 0x080A03F8-0x080A1144 (Swanky's hut uses Swanky_GetRoomForMapLocation), HUD panel helpers
  HudPanel_Update/9B40/9B7C/9C90, Boss_IsRewardCollected (boss coin check), Checkpoint_ClearForLevel/75A8/7654 (gGameState +0x7A/+0x7C
  room bookkeeping via Room_GetLevelSlot).

## Actor classes 0-56: animals, barrels, balloons, level helpers

### Animal buddies (classes 22-27)
- Data block at actor +0x68 (alloc 0x68): +0 anim script ptr, +4/+8 vx/vy, +0x10 max fall speed, +0x14 gravity,
  +0x1C flee direction, +0x2C current anim frame, +0x50 No-Animal-Sign placement seen, +0x5C flap pitch (Squawks),
  +0x60 looping sfx handle.
- All ridable animals share one pattern: `_StateIdle` (riderless; set at Init and by Player_LeaveAnimal),
  `_StateRidden` (set by Player_MountAnimal; actor follows the Kong, the Kong code does the attacks),
  `_StateRunAway`/`_StateSwimAway`/`_StateFlyAway` (entered from PlayerKong_ResolveContacts when the Kong is hit
  off the animal; plays the cry sfx, accelerates away and is destroyed once off-screen via Actor_IsNearView).
- Player data: +0x350 ridden animal actor, +0x358 its class. The attacks live in the player code and spawn helper
  classes: Squitter web 39 / web platform 40, Ellie water squirt 41, Squawks egg 42. Hits are delivered as messages
  0x13 (web), 0x15 (egg), 0xB/0x12 (Enguarde) to the enemy's message slot.
- Squitter web platform (40): shrink/fly/platform states; becomes a Solid platform for 300 frames. Player data
  +0x374 current platform, +0x378[6] web slots.
- Class 25 = Squawks with another palette (0x5A); it shares every callback with class 24.
- Parry (27) is not ridden: follows 80 px above the Kong (`_FollowX/_FollowY`), collects items it touches
  (Player_CollectItem), falls off-screen in `_StateHit`. Player data +0x3A8/+0x3AC hold Parry state.
- No Animal Sign: AnimalBuddy_CheckNoAnimalSign records the passed sign in data +0x50 / player data +0x394;
  NoAnimalSign_SpawnPrize creates class 44, which shows the prize for the animal class (NoAnimalSign_GetAnimalClass)
  and then spawns the real item (NoAnimalSignPrize_SpawnItem).

### Barrels
- Class 21 ReturnBarrel sits on class-3 entry markers 1/2/99. It is hidden until the Kong is inside, then
  auto-fires. Its overlay letter is "B" normally and "W" after a warp (gLevelState +0x2A).
- Class 28 WarpBarrel stores placement +8 in gReturnMarkerId (0x030003B8). The Kong then leaves via game mode 2,
  and the level later restarts at the class-3 marker with that id.
- Class 3 markers: id 0 = level start, 1/2 = bonus returns, 9/99 = warp returns. Placement_FindClass3ById looks
  them up.
- Class 33 AutoFireBarrel: placement +0x1A = fire delay. It swings its aim between two angles
  (Barrel_GetAimDir8, 8 directions) and can follow an optional path (`_UpdatePath`).
- Class 34 ArrowBarrel: fixed direction from placement; fires after placement +8 frames.
- Class 46 InvincibilityBarrel: Player_GrantInvincibility sets player data +0x1B8. While it is nonzero, contacts
  do not hurt the Kong and enemies get message 0x16 (defeated).
- Shared helpers: Barrel_SpawnBlastSmoke, Barrel_SpawnBreakEffects. Player data +0x33C/+0x340 = barrel the Kong
  is in.
- Naming conflict: the round-1 name/comment calls Barrel32 a "blast barrel", but it uses the plain barrel bank 51
  and fires on A, so it is a manual barrel cannon. The real auto-firing ones are classes 33/34/21.
- Existing Dixie_StateWarpBarrel (collision group 93) belongs to a different object, not class 28.

### Balloons (4-9)
- Three Init routines by colour/palette: red 0x1E = 1 life, green 0x20 = 2 lives, blue 0x1F = 3 lives (number of
  ExtraLife_Queue calls). Classes 4-6 rise, 7-9 float in place. DropItem_Spawn types 5/6/7 create 7/8/9.

### Level helpers
- 36 WaterLevelTrigger: no sprite. When the Kong passes it, it calls WaterLevel_SetTarget/SetSpeed from the
  placement.
- 48 ExitRoomWarp: sets player data +0x34A (warp room) to one of rooms 150/151/152/228.
- 51 BreakablePlank: Solid platform that breaks when actor +0x68 is set, but no writer of +0x68 was found.
- 52/53 BreakableWall: broken by messages 0xD-0x10 (wall-break attacks). 53 uses a different bank (0x24) and its
  own debris.
- 54 ConveyorRope: writes its speed into gLevelState +0x50[placement id]; it has no sprite.
- 55 Toboggan:
  - Rider: player data +0x1C8 is the ridden toboggan, and +0x36C is the crash flag.
  - Sled struct: +0x15C gravity, +0x160/+0x164 vx/vy, +0x16C move angle, +0x174/+0x178 rider anchor,
    +0x17E/+0x180 vx limits, +0x194 sfx, +0x198 state timer; message slot +0x104.
  - Room_TestFlag80 is true exactly in the class-55 rooms (Demolition Drainpipe, Tearaway Toboggan, Surf's Up).
- 56 WaterCurrent [tentative]: only in Ripcurl Reef. While the Kong is inside its box, it sets gLevelState +0x8C
  (active) and +0x94 (push), alternating between a wait phase and an active phase.
- 47 PlayerExtraHitbox: created by PlayerKong1_Init (gPlayerClass47Actor 0x03000890). It is an extra collision
  body that the jump states position.

### Unidentified / leftovers
- Class 35: has no placements in the parsed rooms, so it cannot be spawned by the harness. What is known:
  - It is an occupiable barrel with letter and digit overlays (`Barrel35_DrawLetterOverlay`/`_DrawDigitOverlay`).
  - Its collision group is 32, and its placement fields are read in `_ReadPlacement`.
  - It may be placed only in unparsed rooms (e.g. the test level). Its identity is still unknown, so it is
    named generically.
- Possible dead code:
  - 0x08018E0C/0x08018E90/0x08018EC0 look like an unreferenced Init/Update pair. They use anims 0x086EC410 and
    0x086EC418 and a player data +0x39C singleton. Left unnamed.
  - 0x080350B4 is also unreferenced and left unnamed.
- Entries marked "missed by generator" are tiny Destroy/Update stubs with no thumb_func_start of their own.

## Actor classes 63-122

### Evidence summary
- Emulator spawns (tools/mgba_harness/spawn_actor.py): 68, 72, 73, 80, 82, 83, 84, 90, 93, 107, 109, 110, 116, 118, 119, 121.
  94 and the first try of 80 (Dingy Drainpipe) showed nothing on screen; 80 was seen in Stormy Seas.
- Class table +4 is the animation bank: rendering it identified most of the rest (cog 20, banana 26, explosion 47,
  DK coin 107, Bonus Coin 108, Krimp 123, Buzz 124, Kobble/Skidda 125, Kopter 126, Minkey 130, acorn 131, Koin 133,
  Krumple 135, barrel shield 280, Squeals-on-Wheels meter 284 and gate 285, toboggan-like sled 342, map art 313-315,
  367, 424).
- A red Buzz (class 77) sits at the start of Tearaway Toboggan: palette 0xA7 (set from a placement field) = red Buzz,
  and Buzz_HandleMessage never defeats it.

### Shared enemy pattern (Kobble, Krimp, Krumple, Skidda; Buzz and Kopter are flying variants)
- Odd/even class pairs differ only in the Motion_InitFromPlacement format argument (2 vs 1), which matches their
  placement sizes (12 vs 16 bytes). Everything else goes through `<Name>_InitCommon`.
- InitCommon: Actor_InitHitbox (+0x68), collision node (+0x80), mover (+0x98), Terrain_GetGroundY snap, state = Walk.
- Update: HandleMessage (reads and clears actor +0x94), [Actor_UpdatePlane], Actor_CommitState, Mover_Move.
- Walk: Motion_UpdatePatrol (motion at +0xE0), gravity, Motion_Apply; mover contact bits +0xA4 (0x20/0x40 = wall on
  the facing side) -> Motion_Reverse; motion +0xE6 bit 0 (patrol end) -> Turn.
- Turn: sub-state byte +0x118: turn animation forward, flip facing (flag bit 0), then the same animation backwards.
- Defeated: CollisionNode_Unregister, vx 0, vy -0x300, gravity 0x28/max 0x600, Actor_MarkPlacementDone, sfx (often a
  random one plus a delayed one), destroyed when the animation channel's sprite is gone (+0x10E > 0 and no sprite).
- Defeat message sets (+0x94): Kobble/Krimp 7-9, 0xB-0x17, 0x1C; Skidda adds 0x1A; Krumple ignores 9, 0xB, 0xC and
  0x12 (but adds 0x18), and code 3 only stuns it (flinch, keeps walking); Koin/Koindozer: 3 = shield hit, 0x0C-0x10 = defeat.
  I did not map codes to Kong attacks.
- Destroy callbacks of these classes are 4-byte `bx lr` stubs the generator left in .incbin (all listed as missed).

### Per class notes
- Buzz (77-82): +0x118/+0x120 SineOffset bobs, +0x128 turn phase, +0x12C turning flag, +0x129 wing-sfx flag
  (looping sfx 0x39). Turn rule by class in Buzz_StateFly: 77/79/80 turn to face the player, 78 at the patrol
  reversal, 81 by the angle of its circular motion (+0xE8/+0xEC), 82 never turns.
- Kopter (90-93): two collision nodes: body group 0x41 at +0x80, second node group 0x42 with box 0x65 at +0xB0
  (message slot +0xC4; message 7 there only plays sfx 0x26). Kopter has no defeat path. Rotor anim speed +0x120
  (0x30-0x80). 90/92 patrol, 91 follows a map path (placement +0xA path id, +0xC speed), 93 flies straight.
- Koindozer (116): Koin-like shield logic, plus a territory [x - p+0xC, x - p+0xC + p+0xA] (+0xF4/+0xF8). Inside it,
  if the player is more than 24 px away it winds up and charges at 0x180; the shield is a solid (Solid_Register type 3)
  whose box (0x70-0x72) follows the shield frame, and riders are carried.
- Minkey (107) has no hitbox at all; throw timing from placement +0xA (first) and +0xC (repeat), x 60/256 frames.
  The acorn (108) uses group 0x41; BarrelShield (109/110) has a sensor on group 0x41 and posts message 0x19, which
  breaks acorns. So group 0x41 = enemy projectiles/hazards (Kopter uses it too).
- Squeals on Wheels: class-117 placement +0xA = wheel group; SneekWheel sets placement flag 0x40 when its Sneek is
  knocked out. Gate 118 opens (rises 48 px, solid off) when all wheels of its group are stopped; meter 119 shows
  10 - running wheels and blinks on a change. When all group-3 wheels are stopped the gate also calls SneekWheelGate_UnlockTrapdoors.
- Bonus Coin (68): placed coins start hidden until Bonus_IsChallengeComplete (bonus goal reached) is true, then sparkle effect
  0x1F; a coin whose bit is already set in gBonusCoinBits uses anim 2 (tick-mark coin). Touch = message 1 or 0x22.
  Collecting stops the bonus timer and requests song 0x10; BonusRoom_Win runs once the song has ended.
- Green banana (121/122): node group 0x2B (= the single-banana group); life 180 frames, blinks in the last 60.
  It is a green banana, so `HudBonusStar_*` (tentative names from round 1) probably count green bananas in bonus
  type 4 rooms rather than stars; worth re-checking.
- Cog (71): never placed, spawned by Kong code (code_04/05) through Cog_Spawn; the cog index is by room (0x33-0x37).
- Explosion (104): hitbox id follows the animation frame (0x44 .. 0x49), node group 0x30.
- Map objects 63-67 run in the world map (layer byte from 0x03000320, order 0x1F/8/0xFC). MapCableCar uses
  PathFollower on map objects of type 5 and toggles the pylons' draw order (8 / 0xFC) when it passes them; flags 0x28/
  0x29 unlock it, node group 0x61 is registered for 5 frames at stops.

### Not named
- Class 70: all three callbacks are empty `bx lr` stubs (0x08034598/9C/A0, missed by generator); class table gives
  the DK Coin art bank (107). A dummy class; left unnamed.
- Class 120 (0x0803379C-0x08034598, about 20 functions): unplaced, at most one instance, three animation channels
  from bank 342 (looks like a sled), a sensor plus Terrain_Sweep, zones, and many checks of the Kong's state
  (PlayerKong_IsAboveTarget, Player_StartJump). Probably the ridden toboggan, but Actor_Spawn(120) in Tearaway
  Toboggan showed nothing, so not named.
- Actor_ClampToPlaneMarker (plane-room check called by Krimp/Krumple updates), Bonus_IsChallengeComplete (bonus goal reached) and
  SneekWheelGate_UnlockTrapdoors are outside my classes.

## Actor classes 132-201

262 names: Init/Update/Destroy for every class in the range (except 175-style already-named ones), plus state routines,
message handlers and spawners. 44 classes identified (r2_c132.classes). Many class callbacks are generator-missed
`bx lr` stubs or tiny inits inside `.incbin`; these are marked "missed by generator" in the comments.

### General facts
- gActorClasses record field +4 (the s32) is the class's animation bank (Koco 140, Knik-Knak 137, Knocka 146,
  Kracka 147...); 0xFFFF / -1 = no sprite. Sprite +0x1A also holds an anim bank (Knocka_Reveal writes 0x92/0x93).
- Correction for docs/subsystems.md: TradeItem_GetAnimBank (now TradeItem_GetAnimBank) returns an anim bank id
  (0xC0, 0x17B-0x188) that is written to sprite +0x1A, not a text id.
- Actor message pattern: collision code writes a hit code to actor +0x94; `<Class>_HandleMessage` switches on it and
  clears it. Code 0x1F = "eaten" (sent by Nibbla to Kocos and Lurchins). Trapdoor uses +0xC4 (code 7) instead.
- Actor flag 0x40 (+0x10) is set by invisible controllers/triggers (spawners, safe zones, scroll stop...).
- Partner link pattern: `+0x118` other actor, `+0x11C` its id (actor +0xC); checked before use (Kuff 'n' Klout,
  DropBarrel uses +0x148/+0x14C).
- Collision node types seen: 0x4A Koco, 0x41 generic harmful (closed Lurchin, Karbine fireball, Kuchuka bomb),
  0x56 Lurchin with spines out, 0x5D Tracker barrel, 0x62 trapdoor, 0x6B crosshair shot burst, 0x1B item pickups.

### Per class
- 132-134 KocoGreen: 132 stationary (turns to face player), 133 patrols, 134 swims straight. Update removes the Koco if
  it is above the water surface and clamps y to surface + 8.
- 135/136 Doorstop Dash: handle (grabbed by the player; gPlayerData+0x1A0 = grabbed object) and gate. Handles with
  placement +0xA = -2 are free and just sink while held; linked handles move with the gate (1/3 of its rise). Holding a
  handle pans the camera to placement +0xC/+0xE. Gate rises 0x30 px (loop SFX 0x7A), closes at placement +0xC speed.
- 137-141 Knik-Knak: 137 hover, 138 fly patrol, 139 walks then takes off, 140/141 yellow ground walkers (141 with
  patrol). Yellow ones flip over when bounced on, stay stunned 0x78 frames and recover.
- 146/147 Lurchin: hitbox changes with the anim frame (node 0x41 closed, 0x56 open). In room bg 0x26 class 146 drifts
  randomly.
- 148/149 Lemguin: 148 is an invisible spawner (interval placement +0xE * 15/64 frames), 149 the sliding penguin; sprite
  rotation follows slope or velocity (Bios_ArcTan2).
- 150-157 Kuff 'n' Klout: even classes are placed and spawn the odd partner (150->151, 152->153, 154->155, 156->157).
  They despawn together and wait for each other (StateWaitPartner).
- 158-160 Swoopy: 158 waits until the player is within placement +0xA px, dives into the wall and becomes a solid
  platform. 159 is an invisible spawner sending class 160 along map path placement +0xA.
- 161/162 Knocka/Kracka: hidden as a barrel until the player is near; when broken Knocka leaves a class 20 barrel and
  Kracka a class 15 TNT barrel.
- 165/166 Karbine fireballs: lobbed to the player x saved by Karbine (+0x118); burst into a flame effect (0x97).
- 167/168: barrel enemy (anim bank 146, same as Knocka, with appended arms) in Pot Hole Panic that holds up to three
  class 168 bombs and throws them; bombs explode on contact. Behaviour matches Kuchuka, but not confirmed on screen
  (the spawn test showed nothing), so 167 is not listed in .classes and its names say [tentative identity].
- 170/171 Barrel Drop Bounce: invisible spawner per column (group placement +8) and falling solid barrel platforms.
- 172 Murky Mill: invisible anchor; each frame gives its position to RoomFxMurkyMill (0x030011FC), which draws a BG2
  per-scanline shape there (HDMA on BG2HOFS). Player code also looks for the nearest 172 above the player and Sneek
  (class 88) placements of its group. Meaning of the effect not checked visually.
- 173 Tracker barrel: holds the Kong 30 frames, blasts up, then follows the player's x inside its range.
- 177/200: class 177 is the shot fired at a crosshair (by KrocCrosshair 175, or by the player-controlled crosshair 200
  in BR2 Krack Shot Kroc; 200 only fires when no 177 exists). It flies in from below the screen, shrinking, and bursts
  into flames on the ground (or splashes in zone type 0x13). KrocCrosshair states (0806B1D0, 0806B240, 0806B324) and
  helpers at 0806B09C/0806B0D4 (missed by generator) were left unnamed (class 175 not in this range).
- 178/196 Lightning Lookout: RoomFxLightning_Update spawns 178 (5-frame invisible hit area, message 0x1B to everything
  it touches, SFX 0xA9). While the player is inside a class-196 span, the lightning sequence waits.
- 181-183 Nibbla: 181 (Fish Food Frenzy) hunts Kocos (132/133) and Lurchins (146/147) within 0x1D px and eats them;
  182/183 follow the player under water. Colour index 0-3 selects palette 0xC9-0xCC (Nibbla_SetColour).
- 186-188 BarrelSpawner: invisible; spawn class 20 / 17 / 15 respectively, respawning 30 frames after the barrel is
  gone (smoke effect 0x1F, SFX 0x43).
- 189 TradeItem: 12 item kinds (index at +0x118); TradeItem_Spawn is called from hut and other code with a velocity;
  touching it calls HudItems_Collect (SFX 0x99, HUD item display via 0x03001268).
- 190 Trapdoor: solid lid; placement +8 = locked; Trapdoor_UnlockAll (called via SneekWheelGate_UnlockTrapdoors) clears that for all.
- 191 RoomFxTrigger: commands 1-6 to RoomFxSnow_HandleTrigger (fields of the state behind 0x030011D8).
- 193/194 Ripsaw Rage: saw rises 0xB0/frame; its +0x130 is the camera anchor used by RoomFxRipsawRage_Update.
  Class 194 stops it once it passes; Ripsaw_Resume is called from player code, Ripsaw_Find from code_01.
- 197/198 FlameBurst: hidden 60-239 frames, then one burst anim; no collision.
- 199 Kong-Fused Cliffs: RoomFxKongFused state +0 = phase (0 intro 120 frames, 1 camera follows the scroll line,
  2 stopped), +8 = scroll line y. Class 199 sets phase 2 when the line passes it.
- 201: decorative looping sprite (Poisonous Pipeline, anim bank 416, translucent blob); named Decor201.
- Hint said 195-228 are hut/NPC actors: in this range 196-201 are not (see above); 195 is already NpcBoomer195.

## Actor classes 215-274: bosses, Funky challenges

### Misc
- Class 215 is a second Cranky actor: Init uses anim bank 214 (Cranky wearing goggles), while class 214 (NpcCranky) uses bank 215. BossVictory_Update spawns 215 instead of 214 in rooms 0x13, 0x1F and 0x26 (helper 080A87A4); BirdCave_Update also spawns it. It moves freely in X and Y, driven by scripted d-pad bits written into +0x68/+0x6A.
- Classes 241-243 share one set of callbacks (AmbientFish_*): banks 104/105/106, no hitbox, patrol plus sine bob. They are hidden (flag 0x40) unless they sit at least 0xC00 below the water level. Rooms: Bazza's Blockade, Fish Food Frenzy, Ripcurl Reef, Floodlit Fish.
- Class 240 has empty callbacks and no anim. No placement uses it [unidentified; named Dummy240_*].

### Funky challenge actors (Cobra Track rooms 0xB7 Destroy, 0xB8 Protect, 0xB9 Disarm, 0xEA Race)
- Score block: *(0x03001218)+0x84. +0x10 counts boats destroyed and +0x14 counts mines disarmed (FunkyGame_AddDestroyed/AddDisarmed). FunkyGame_Count* walk the actor list to give the Protect result.
- Craft actors keep a control block at +0x110 and hit points at +0x1A8.
- 233 mine (bank 169). A boat tows it with hit code 0x24. Taking it into a type-1 zone disarms it and bumps +0x14. When the class-235 thief has it inside a type-0 zone, it goes back to its home position. Zone type 0x12 is the safe/disarm zone used by the Kong/mine logic.
- 234 and 239 enemy boats (bank 165, wake bank 166). They follow waypoint paths and share Update/Destroy; their own Init differs. A wreck bumps the Destroy count.
- 235 thief boat: chases the player and takes mines. Ramming it (hit code 0x70) hands its towed mine to the rammer.
- 236 shot (bank 167, collision group 0x75), fired along the craft heading.
- 237 swimming Kong. Placement +8 picks one of banks 0xAB-0xB3, nine Kong characters. Group 0x74 marks a Kong already inside the safe zone; the Protect result counts these.
- 238 raider boat: heads for the nearest free class-237 Kong and tows it off.

### Belcha's Barn
- 247 spiked drum (bank 221): harmful (group 0x41), looping grind sfx 0x6E.
- 248 floor plank (bank 286): falls when Belcha is defeated.
- Belcha state flow: Idle -> BeginAttack -> Attack (spits a class-245 barrel) -> Hop. A Knik found in sensor slot 2 or 4 sends him to Hurt. After the last hit comes Defeated: it spawns the reward, drops the 248 planks and calls Boss_SetDefeated.
- The Belcha, Barbos and K. Roolenstein reward helpers give a Bonus Coin unless that level's coin is already collected; in that case they give a Bear Coin.

### KAOS (249)
- Driven by a script of 12-byte steps {fn, a, b}. Table 0x080E0274 is used in room 0x19 (Kaos Karnage) and 0x080E07FC in room 0x32 (Kastle Kaos). Kaos_GotoStep loads a step; the Kaos_Op* functions are the step routines.
- Part 251 is the actor stored at Kaos+0xF4; its states are called with (part, kaos). Its bombard state spawns 255 fire bursts (bank 151) on the floor.
- 253 white puff (bank 243): a short-lived platform.
- 254 boxing glove on a spring (bank 246, group 0x44), thrown toward the player.
- 256 green missile (bank 247): lobbed by Kaos_OpFireMissile and explodes on the floor.
- Dialog text ids: 395/396 in Kaos Karnage, 397 in Kastle Kaos. The Kastle Kaos table ends by jumping into 0802C99C, the K. Roolenstein intro.

### Baron K. Roolenstein (258)
- Script steps are 16 bytes. Table 0x080E0A18 is for Kastle Kaos, and 0x080E0FB8 for Knautilus (selected when +0x1A8 is set). Dialog ids: 399/401 (Kastle Kaos), 403/405 (Knautilus).
- gKRoolFx (0x030011C0) points to a 0x50-byte effect state allocated by KRoolFx_Init (0802DB44) for rooms 0x32/0x38. It handles blending and, in room 0x38, a split IRQ. It also arms and shows the wall orbs.
- 259 handle (bank 289) lowered from the ceiling; hit code 4 drops a class-20 barrel.
- 260 floating plank platform (bank 290), solid, bobs [layout per room tentative].
- 261 cannon (bank 260, 5 aim frames), Knautilus only. It fires 262 fireballs (bank 151) and can also spawn 264 droppers and 266 sparks (bank 262) that sweep along the floor.
- 263 caged electric orbs on the walls (bank 291), armed or disarmed as a group through KRoolFx.
- 264 drops 265 steel kegs (bank 39 drawn at half scale). 264 itself has no art of its own [kept out of .classes].

### Barbos (267)
- Script of 8-byte steps at 0x080DF9BC (Barbos_GotoStep, Barbos_Op*).
- 268 eye (banks 267 and 268): Barbos_Init spawns two. They follow the player and blink.
- 269 Lurchin (bank 142), 270 homing spiral shell (bank 270), 271 spines fired as a fan of five.
- 272-274 invisible solid blocks with shared callbacks and different hitboxes. 272 is placed in the room; Barbos_Init spawns 273 and 274. Barbos_OpRemoveBarrier destroys the highest 272 still present.

## Actor classes 280-327

### Evidence summary
- Emulator runs (own dir emu_r2_c280): the Kaos ending (284-289), the end sequence in room 227 (297-302), and Squirt's Showdown (323-326).
  After the Kaos-ending iris wipe the harness dropped back to the boot screen. This looks like a harness side effect.
- Most other classes were identified by rendering their class-table +4 anim bank (tools/anims.py), plus their spawners and placements.
- Text ids are often built as `movs rX, #imm; lsls rX, #1`, so the literal is half the id. 0xCB is 406 and 0xCC is 408. Kaos ending texts are 406-411; Banana Queen texts are 412-415.

### Banana birds and the bird caves (280-282, 291, 292, 307, 308)
- BananaBird (282) is spawned by every hut owner's Init (Funky, Cranky, Bramble, Barnacle, Bachelor, Banana Queen) and by the bird cave.
  - States are Fly, Turn, Perch and PerchAnim.
  - BananaBird_FlyToHud / FlyAsIcon fly the bird to the HUD counter.
  - BananaBird_IsAmongFirstTwo limits how many birds are drawn as full sprites at the same time [tentative].
- Bird cave:
  - BirdCave_SpawnKongs creates two BirdCaveKong (281) stand-ins seen from behind (Dixie bank 6, Kiddy bank 4; state table 0x086F3304).
  - BirdCave_RunPrisonBreak spawns five BirdCaveShard (280) when the crystal breaks.
- Banana Queen room (203):
  - BananaQueenGlyph (291) lights 15 glyphs, then shows a full seal.
  - BananaQueenBarrier (292) shakes and shatters before text 415.
  - NpcBananaQueen290_StartReunion / StateReunion (class 290) drive this scene.
- World-map event handlers (in the WorldMapEvent_Init jump table):
  - WorldMapEvent_StartBirdFlight: MapBananaBird (308) carries the lead Kong to room 203.
  - Event 6 follows Hut_ExitToMap(6) after the reunion: MapBananaQueen (307) carries the Kongs.
  - Event 8 (WorldMapEvent_StartKRoolEscape): MapKRoolHovercraft (306) follows a path, then sets game mode 11 and room 227 (end sequence).

### Kaos ending (284-289)
- When Kaos is beaten, the Kaos code (KRoolenstein_OpDefeatKastle) spawns KaosCapsule (284).
  - It falls and breaks. RescuedKong (285) DK and Diddy come out.
  - DK speaks 406, then 407 and 408.
- KaosEndCranky (286) walks in, an old ape with glasses (bank 0xD6). It speaks 409/411, then starts an iris wipe to room 232 (credits).
  Calling him Cranky is from the sprite and the text; the class has no other name in the code. [tentative]
- KaosEndKongBack (287) shows Dixie/Kiddy seen from behind.
- KaosEndStandIn (288/289) share callbacks. They mirror the player actors' position and facing, so the real players can be hidden. [tentative]

### End sequence, room 227 (297-302)
- EndSeqKRool (297): K.Rool's craft. EndSeq_DecayToZero is a small helper that moves a value toward 0.
- EndSeqEgg (300) drops on K.Rool and spawns EndSeqEggShard (301).
- EndSeqKong (302): Dixie and Kiddy sit on the egg.
- EndSeqSkiBoat (298): boats pass with skiers.
- EndSeqTheEndSign (299) rises at the end.

### Kastle Kaos and Knautilus scenery (303-305, 309-315)
- The following are placed only in the Kastle Kaos boss room:
  - 303 arch at (304,105).
  - 304 bars at (29,100), made visible when the fight starts.
  - 305 curtain at (283,105), opened from Kaos code via KastleKaosCurtain_Open (0x0802F004).
  - 309 random blue arcs.
  - 310/311 green orb with a palette-cycling glow.
- 312 (KastleKaosSwirl): no placements found. Kept as a descriptive name only. Not in .classes.
- 313-315 are placed in the Knautilus arena (class 341 in r2_c328) and named structurally: KnautilusArenaBar / KnautilusArenaDeco.
  What they look like in play is not confirmed. Not in .classes.
- 316 RoomFxTrigger: no placements.
  - Its code sets the Stormy Seas room-fx state flag at +0x14C (RoomFxStormySeas_RequestBigWave). [tentative] Not in .classes.

### Kroctopus (294-296)
- Kroctopus_Init spawns three KroctopusTentacle (295).
  - Each is a chain of green segments placed by KroctopusTentacle_PlaceSegments.
  - Its swing direction is set by SetHeading.
- Kroctopus_DropBomb spawns KroctopusBomb (296).
- Kroctopus_ResetSequence / GotoStep walk an attack-step table.

### Bleak's House (317-322)
- When Room_IsBleaksHouse is true, code_0A calls BleakKong_SpawnPair (0x08074BB4), which spawns BleakKong (320).
  - The player controls the Kong (an input helper drives Motion_SetPatrolAccel/SetTargetVelX from button bits 0x10/0x20).
  - It throws KongSnowball (321) at Bleak (317).
- KongSnowball update uses gravity plus Motion_Apply.
  - While rising it records the peak X.
  - Draw order/layer switch with vertical direction (0x81/2 or 3 going down, 0x7F/1 going up).
  - The sprite scale (AnimChannel +8/+0xA) = 0x80 minus the distance travelled, clamped to 0xF6, so the ball shrinks with depth.
- BleakDkBarrel (322): spawned only when the partner Kong is missing. It breaks with the shared DK-barrel effect (Barrel_SpawnBreakEffects).
- BleakKong_SetRestartPoint (0x08074570) writes gGameState +0x52/+0x54/+0x5C/+0x60. It looks like a restart/checkpoint record. [tentative]

### Squirt (323-326)
- Squirt (323) is the only boss class in Squirt's Showdown. It uses four channels: mouth ring, eyes, face and water.
- SquirtSpray 324/325/326 are water emitters sharing one pool of 27 drops (bank 0xE9). Shared helpers:
  - SquirtSpray_FindFreeDrop
  - SquirtSpray_CountDrops
  - SquirtSpray_MoveDrops
  - SquirtSpray_CheckPlayerHit
  - SquirtSpray_DrawAll
- The three emitters differ in aim: 324 sweeps, 325 uses a fixed direction, 326 aims at the player.
  - Each has StateEmit and StateFade.

### Other
- SwankyDashPillar (327): orange pillar in 8 sizes (anim index = size) used on Swanky's Dash tracks.

### Missed by the generator
- 36 even-aligned function starts are proposed with "missed by generator" in the comment. Most are tiny stubs: empty destroy callbacks, empty updates and `bx lr` returns.
- Examples: 0x08099440, 0x0801AF2C, 0x08054C94, 0x0809B3A0, 0x0802EF44, 0x08076310, 0x080744AC, 0x08030EE8, 0x08096AEC.

### Surprises
- The Kaos ending uses a dedicated Cranky-like class (286) that walks into the boss room and starts the credits.
- The capsule DK and Diddy come out of (284) is its own class with a falling/breaking state machine.
- The banana bird used by the huts and the one used in the bird cave are the same class (282).

## Actor classes 328-372

### Version difference (prototype)
- US classes 328-372 all exist in the 2005-05-06 prototype as e3 classes 320-364 (same Init/Update/Destroy shapes, same
  placement/alloc sizes). So the last classes are *not* late additions; the 8 retail-only classes are below US 320
  (a shape alignment of the two tables puts the differences between US ~14 and ~320).
- Animation bank ids differ by a constant in this range: e3 = US + 4 for the 0x13D-0x155 banks (e.g. waterfall 0x141 vs
  0x13D), US + 0xE for 0x1A6-0x1B7 (e.g. map fish e3 0x1B7 vs US 0x1A9), US + 5 for the intro banks (0x17B-0x17E vs 0x176-0x179).

### General
- Class record +0x04 is the default animation bank for the AnimChannel (written to channel +0x1A); 0xFFFF = set by Init.
- Collision node +0x14 is a "contact" word written by whoever detects the contact (sensor owner): 1 = touched, or a
  message id (0x26: written by the fuse spark to boulders, and by the Rocket Rush rocket to group-0x49 contacts). Classes read and clear it each frame.
- Many Destroy callbacks and idle states in this range are 4-byte `bx lr` stubs hidden in .incbin (listed, "missed by generator").

### Swanky's Dash (328-330)
- Track objects: {class, a, b, distance}; star (329) a = angle; spiked ball (330) a = angle, b = size; class 327 is the third type.
- Objects keep +0x68 angle, +0x6C distance (24.8), project with SwankyDash_Project (screen centre 120,80; scale = 2^28/depth >> 5,
  capped 0x280). They are collidable when 0x7800..0x95FE ahead and destroyed when less than 0x4400 ahead.
- Dixie (328): +0x68/+0x6A keys new/held (zeroed when time is up), +0x6C turn rate (+-0x600), +0x70 speed (0..0xC00),
  +0x74 vertical speed, ground line y = 0x96. Keys: Left/Right steer, A or Up jump, B or Down duck.
- Group 0x7A star (collect -> IncPickups), 0x7B spiked ball (sfx 0xA, ResetPickups, stumble).
- SwankyDash_GetTimeLimit = word 0 of the world record at 0x086F10C0; SwankyDash_CountStars counts class-329 entries (used
  by the Swanky record display in code_07).

### Logo intro / frontend (333-341)
- LogoIntro_Update (frontend screen 1) runs: Knautilus pass 0 (sfx 0xAA) -> at its cue frame the Nintendo logo shatters;
  pass 1 -> Rare logo shatters; then id 3 (class 340) charges head-on and the screen goes to the title.
- Classes 339/340 are found by placement +8 id; placement +0xA nonzero = mirrored. They are hidden (actor flag 0x40) until started.
- The Nintendo logo breaks into left/right halves (x -0x44/+0x43), the Rare logo into upper/lower parts (y -0x2D/+0x2D).
- Knautilus (341) surfaces on the title screen at (110,138) and on the world map (event with flag 0x56, position 0x11D,0xE1).

### Rocket Rush / bananas (344, 345, 347)
- 344 sits 14 px under the rocket's start (156,1642); 345 sits at the bottom of the shaft (386,5030). The rocket's contact
  loop (RocketRushRocket_HandleContacts) handles 0x7E fuel barrel, 0x7F boost barrel (state 0x08070FA8, left/right only, until y <= 330),
  0x49 hazards (hit effect, rocket damage path); 0x1B/0x2A/0x2B contacts are only acknowledged.
- 08033068 is shared by classes 49 and 347 (class 49 is additionally hidden with flag 0x40). Class 49 itself was not checked.

### World maps (349-372)
- Secrets: 353 (main map) counts alternating crossings of the lines rock0-rock2 / rock1-rock3 while the map Kong is in a water
  vehicle (gGameState+0xCC 1-3) 20..90 px from it; 13 crossings -> rocks vanish, volcano (354) rises, flag 0x65.
  355 (Kaos Kore) does the same around two rocks on foot: 17 crossings -> node 0x23 opened, flag 0x50, which also removes 358.
- MapCover (359-363, 366, 367, 370): flags 0x6A-0x71; cleared when the flag is set or the lead map Kong's target node
  (+0xA4) equals the class's trigger node (0x23/0x24/0x25). Covers in: main map 359/360/366/367, Kremwood 361, Cotton-Top 362,
  Lake Orangatanga 363, Pacifica 370. What they hide was not checked.
- World-map event 3 (Boomer): spawns fuse sparks (351) every 60 frames, camera follows the leading spark, waits until no spark
  and no exploding boulder (350, flags 0x51-0x55 by placement +8), then enters room 172 (Boomer Bear).
- World-map event 7: Mekanos cannon (371) raises its barrel and fires the map Kongs out (classes 57/58 spawned at the muzzle).
- Waterfall (349) placement: +0x10 layout 0-11 (per-layout banks and visibility margins), +0x12 nonzero = draw order 0x1C.

### Not identified
- 357: looping metal bar piece (bank 0x124) seen in Fire-Ball Frenzy via emu; purpose unknown -> structural Decor357.
- 365 (bank 0x1B0, white mound) and 368 (bank 0x1B3, yellow glow): not placed in any room, no spawner found; structural names.
- 344 identity as "launch pad" is from position only.

## Engine, HUD, huts and gGameState (round 2)

Scope: code_01 engine helpers, frontend raster effect, HUD panels and counters, hut menu code, checkpoint bookkeeping, 12-entry trade-item helpers, save-slot summary, bubbles object. Actor-class callbacks and their state routines were left alone.

### Particles (code_01, 0x080147BC-0x08015C1C)
- Emitter, 0x58 bytes:
  - +0 flags: 1 respawn, 2 follow the object at +0x28, 4 respawn on anim end, 8 ping-pong frames, 0x10 spawn in an ellipse, 0x20 screen space, 0x40 permanent, 0x80 kill outside bounds, 0x100 animate.
  - +4 lifetime; +8/+0xC origin; +0x10/+0x14 particle life range; +0x18 tile; +0x1A palette; +0x1C count (-1 = free slot); +0x1E gravity.
  - +0x20/+0x22 angle range; +0x24/+0x26 speed range; +0x28 follow target; +0x2C particle array; +0x30/+0x34 list links.
  - +0x38 attr0 bits (0x400 = semi-transparent); +0x3A attr1 size; +0x3C priority; +0x40 size.
  - +0x44/+0x46 frame speed range; +0x48/+0x4A ellipse radii; +0x4C frame count; +0x4D/+0x4E offset; +0x50..+0x56 bounds rectangle.
- Particle, 0x14 bytes: +0/+4 position; +8/+0xA velocity; +0xC frame (8.8); +0xE life (-1 = respawn); +0x10 frame speed.
- gParticlePool (0x0300115C): pool head with an active emitter list. In practice the list stays empty: the only routine that links into it (ParticlePool_AllocEmitter) has no callers. Emitters live inside actors and inside the bubbles object, which call ParticleEmitter_Update directly.
- Particles_BuildOam: the ARM wrapper is at 0x08015C10; the Thumb body (0x08015C1C) writes particle OAM entries.

### BG tile animation and video hooks (0x08015F0C-0x080161F0)
- gBgTileAnimLayers (0x03001190): 4 layers of {first timer index, set pointer}. gBgTileAnimTimers (0x030011B0) holds the timers.
- A set is {u32 count, entries}. Each entry is {u16 first tile, u8 tile count, u8 frame count, frame pointers}.
- BgTileAnim_SetFrame DMAs the frame's tiles to VRAM at charbase*0x4000 + (layer base + entry tile)*32. BgTileAnim_Advance (BgTileAnim_Advance) steps the timers.
- gFrameHook (0x030011B4) runs after Camera_Update. gLateFrameHook (0x030011B8) runs in levels and bonus rooms after RoomFx_RefreshOnEnter. gFlushHook (0x03001180) runs from the *_FlushFrame routines when the game is not paused.
- VBlankCallback_Default (0x080161F0) was missed by the generator.
- **Correction:** the existing RoomFxKonveyor_VBlank comment says "scanline table 0x080D2230". That data is really a BgTileAnim set (8 entries x 4 frames, layer 3), advanced at speeds taken from gLevelState+0x50/+0x52. Proposed name: gKonveyorTileAnim.

### Other code_01 helpers
- ResCache_* (0x08014300-0x08014410): a resource cache gated by gResCacheEnabled. Everything except SetEnabled was missed by the generator and has no callers.
- HDma_Free / HDma_SetBuffers / HDma_FillColumn: all missed by the generator.
- Grid_*: a cell grid of node lists. Grid_RemoveValue is buggy: it only finds the value when it sits at the head of the list.
- Blend_LerpAlpha: interpolates the BLDALPHA coefficients. The frontend uses it for sprite fades.
- Fragments, not functions (generator artifacts inside larger functions): sub_08011130, 080119B0, 08011B28, 08012568, 0801257E, 08012FE6, 08013168, 08013A0E, 08013A2E, 080142F0, and code_0A sub_080A0326.
- 080156DC, 080158BC, 08015A58 and 08015ABC are ARM/Thumb mode thunks. The ARM code at 0x08016200 is an unreferenced sprite routine.

### Frontend raster effect (gSpriteWave, 0x03001238)
- A 0x2BCC-byte block that makes sprites wobble per scanline:
  - +0: 160 per-line lists (head, tail).
  - +0x500: 600 nodes of 0x10 bytes {sprite, OAM pointer (sprite+0x28), next, prev}.
  - +0x2A80/+0x2A84: free list.
  - +0x2A88: OAM shadow copy, refreshed each frame.
  - +0x2A8C: 160 s16 x offsets, set to 3*sin>>9 with the phase taken from gVBlankCount.
- SpriteWave_HBlank is installed in IRQ slot 1 by Frontend_EnterScreen.
- IrqSafeList_Append/Remove are list operations that mask IRQs while they run.
- Frontend fades:
  - The screen record's u32 at +4 holds byte 0 = fade-in type and byte 1 = fade-out type. Type 1 is a brightness fade up to record byte +2; any other value is an IrisWipe of that kind.
  - If the room does not change, sprites fade through OBJ alpha instead.
  - gFrontend+0x14 is the working fade level and gFrontend+4 the brightness. gFrontend+0x30 is the bubbles object (0x110 bytes); gFrontend itself is 0x144 bytes.
- Bubbles_* (0x0807F7C4..): the 3-layer object. It holds embedded particle emitters for small bubbles (anim banks 0xBB/0xBD).

### HUD
- HudFly struct (an icon flying to or from a counter): +0 state (1 incoming, 2 outgoing); +6/+8 position; +0xA/+0xC start; +0xE/+0x10 delta; +0x12 progress; +0x14 sprite.
- HudPanel struct (at block +0x18):
  - Positions: +4/+8 hidden; +0xC/+0x10 shown; +0x14/+0x18 current; +0x1C slide step.
  - +0x20 hold timer; +0x24/+0x28 text offset; +0x2C/+0x30 icon offset.
  - +0x34 state: 0 hidden, 1 sliding in, 2 holding (80 frames), 3 sliding out, 4 sliding in then 5 pinned.
  - +0x38 icon; +0x3C 12 glyph sprites; +0x6C string.
- Counter blocks: gHudCog, gHudDkCoin, gHudEnemyCount, gHudItems, gHudBearCoin, gHudBonusStar, gHudBananaBird, gHudBonusCoin (0x0300125C-0x0300127C).
- The HudBonusCoin count mode at +0x98 (mode 1) shows the coins available, i.e. collected minus spent at Boomer's gates.
- HudEnemyCount is shown for bonus type 2 (defeat the enemies) and counts the enemies left.
- HudItems has slots for the 12 trade items. HudItems_GiveAway flies an item out when it is handed over.

### Collectibles and progress
- Banana Birds are game flags 0x3A-0x4D (20 birds). The HUD icon uses anim 0x18A.
- Cogs: rooms 51-55 are the Krematoa levels. Cogs handed to Boomer are flags 0x57-0x5B.
- Boomer gate prices (HutBoomer_GetGatePrice): 18 Bonus Coins for the gates behind flags 0x51-0x54, 26 for flag 0x55.
- Level status values: 1 not cleared, 2 cleared with Dixie leading, 3 cleared with Kiddy leading. Level_SetClearedByLeadKong picks 2 or 3.
- Trade items 0-11 (TradeItem_GetAnim / IsCollected / SetCollected / IsHeld). Item identities come from rendered sprites [tentative]:
  - 0: anim 0x180, white X placeholder; 1: 0x184 ski; 2: 0x185 ski; 3: 0x185 frame 1, pair of skis.
  - 4: 0x183 shell; 5: 0x17F mirror; 6: 0x17B bowling ball; 7: 0x181 present.
  - 8: 0x186 wrench; 9: 0x17E red flower; 10: 0x187 purple flower; 11: 0x188 orange item.
  - Collected flags, in item order: 0x30, 0x31, 0x32, (0x31 and 0x32), 0x33, 0x34, 0x35, 0x13, 0x2F, 0x20, 0x37, 0x36.
  - Handed-over flags: item 0 -> 2; 4 -> 0x10; 5 -> 0x15/0x1C/0x1D; 6 -> 0x1A; 7 -> 0x18; 8 -> 0x28; 9 -> 0x21; 10 -> 0x24; 11 -> 0x25. Items 1-3 use flags 5/6.
- Boss_IsRewardCollected (Boss_IsRewardCollected): tests a boss room's reward flag.
- BossVictory_UsesCranky215 (left unnamed): rooms 19/31/38 load boss anim banks 0xD6/0xD7.

### Checkpoints and KONG letters
- gs+0x78 is the current checkpoint room. It is set by the Star Barrel and not saved.
- gs+0x7A is the furthest level entered (save slot +0x12).
- gs+0x7C is the saved checkpoint room (save slot +0x14).
- Touching a Star Barrel (class code 0801DE30 -> 0801E12C) sets +0x78 and +0x7C and snapshots gKongLetters (KongLetters_SnapshotCheckpoint/Saved). When the level is re-entered, the letters are restored from the matching snapshot (KongLetters_Restore*).
- Room_IsPastFurthestLevel, Room_IsBeforeFurthestLevel and Room_IsPastSavedCheckpoint compare rooms against these fields. Checkpoint_IsSavedStale decides whether +0x7C is cleared.
- gActorUnfreezeRequest / ActorFreeze_ApplyRequests: a queued freeze/unfreeze applied once per frame [tentative].

### Huts
- HutFunky_*:
  - Menu open/update/close; prize icons; challenge-won flags.
  - IsChoiceUnlocked gates the menu entries. FindVehicleActor and ChoiceToMapVehicle map a menu choice to a map vehicle.
  - HutFunky_CanSelectPrevVehicle, 080A06E4 and 080A0F94 are small helpers, left unnamed.
- HutSwanky_*: Init/Update/Draw, menu, prize icons, SayResult. Swanky_IsPrizeScore checks a score against the prize threshold.
- HutWrinkly_Init/Update: Update sets gs+0x220 (the Banana Queen ride is unlocked) and sets gs+0x210 to 0xE if it was 0.
- SaveSlotSummary_Create overwrites gGameState with the slot's data (via SaveSlot_Unpack) before it builds the summary sprites.

### gGameState field map (gs = gGameState; ends before 0x0300066C)
| off | size | meaning |
|---|---|---|
| +0x00 | u32 | player mode, 0 single / 1 team (set by the PlayerModeMenu handler PlayerModeMenu_OnItemEvent; slot +0x10) [tentative] |
| +0x04/+0x06 | u16 | cheat state |
| +0x08 | u32 | play time |
| +0x0C | 3+1 | file name (3 chars; a default is written by GameState_InitNewFile) |
| +0x10..+0x13 | 3+1 | second 3-char text (global save +9; cleared by GlobalState_SetDefaults) |
| +0x14 | u32 | lead Kong |
| +0x18 | u16 | lives (new file: 5) |
| +0x1A | u8 | skip history recording |
| +0x1B | u8 | both Kongs present |
| +0x1C/+0x1D/+0x1E | u8 | partner events |
| +0x20 | u16 | saved ridden-animal value (gPlayerData+0x358), used by Player_RemountSavedAnimal |
| +0x22 | u16 | animal transformation active (StateToAnimal sets it; cleared at level entry) [tentative] |
| +0x24.. | | lives HUD sprites [tentative] |
| +0x38 | | written by GameMode_ResetGlobals |
| +0x50 | | banana HUD |
| +0x52..+0x6C | | animal icon: +0x52 active, +0x53 done, +0x54 anim, +0x58 sprite, +0x5C/+0x60 position, +0x64/+0x68 step, +0x6C frames (40) |
| +0x6E | u16 | bananas |
| +0x70 | u16 | bonus counter remaining |
| +0x74/+0x76 | u16 | Hud_Update beep counter and delay (sfx 0x22 every 3 frames) |
| +0x78 | u16 | current checkpoint room (not saved) |
| +0x7A | u16 | furthest level entered (slot +0x12) |
| +0x7C | u16 | saved checkpoint room (slot +0x14) |
| +0x80 | | level status table (1/2/3) |
| +0x90 | u32 | level exit type |
| +0x94 | u32 | slot +0x30, read by RiversideRace_Update |
| +0x98/+0x9C/+0xA0 | u32 | race times |
| +0xA4 | u8 | Bear Coins |
| +0xA5 | | Bonus Coin bits |
| +0xB2 | | DK Coin bits |
| +0xB8 | | cog bits |
| +0xB9 | u8 | slot +0x48 (new file: 0xFF) |
| +0xBA | | game flags |
| +0xC9 | u8 | extras unlocked |
| +0xCA | s16 | KONG-complete room (-1 = none; while >= 0 every letter reads as collected) [tentative] |
| +0xCC | u32 | map vehicle |
| +0xD0..+0xE0 | | map vehicle state |
| +0xE4 | u32 | map area |
| +0xE8 | u16 | map node |
| +0xEC/+0xF0/+0xF4 | | map state |
| +0xFC/+0x100 | | map position |
| +0x104 | | map state |
| +0x108 | | map event |
| +0x10C | s16 | previous screen |
| +0x10E | s16 | requested frontend screen (reset to -1 on entry) |
| +0x110 | s16 | screen shown (copied from +0x10E by Frontend_EnterScreen) |
| +0x112/+0x114 | s16 | screen rooms |
| +0x118/+0x11C | | screen stack |
| +0x12C..+0x13C | | Dojo state |
| +0x140/+0x15B/+0x164 | | Dojo records |
| +0x170 | | Swanky score (pickups) |
| +0x174..+0x180 | | Swanky state |
| +0x184/+0x19C/+0x1A4 | | Swanky records |
| +0x1AC/+0x1B0 | | Funky result |
| +0x1B4 | | Funky challenge room (0xB7/0xB8/0xB9/0xEA/0xEB) |
| +0x1B8/+0x1BC | | Funky state |
| +0x1C0 | | Funky initials |
| +0x1CC..+0x1D8 | | Funky records |
| +0x1EC/+0x200/+0x20A | | All-Time Greats |
| +0x210 | | written by AllTimeGreats_Update and HutWrinkly_Update (0 -> 0xE) |
| +0x214 | | Credits |
| +0x216/+0x218 | u16 | SFX volume / music volume |
| +0x21C | | written by the name entries, Options and GameOver |
| +0x220 | u8 | Banana Queen bird ride unlocked (set by HutWrinkly_Update, read by HutBananaQueen_Init) |
| +0x221 | u8 | read by KRoolenstein_OpIntroKnautilus |

## Engine core and player Kong (round 3: 0x08000000-0x0801FFFF, 0x08030000-0x0803FFFF)
The proposed symbols are in `r3_a.sym`: 235 listed functions, 11 functions missed by the generator, and 10 data symbols. No `.classes` file: the one class that could be identified (120) is not certain enough, see below.

### Subsystem notes

#### Collision and grid helpers (code_00)
- `Grid_GatherLineCells` (0x08002F58) does not depend on terrain. It is called with `(grid, out list, line record {x0,y0,x1,y1})` and returns the cells that the line crosses. The callers are `Grid_CountLineCells`, `Grid_InsertLine` and the terrain/edge builders in code_08 (CameraLines_BuildGrid, WallList_BuildGrid, TerrainList_BuildGrid, ObjGroup4_BuildGrid). See Corrections.
- The box counterparts at 0x080030EC, 0x0800316C and 0x08003180 have no callers. The generator missed them because nothing references them.
- `Segment_FlagsFromAngle` gives each segment a single direction bit, stored in segment +0x1C. Floor directions use the bit set 0xA9, ceiling directions 0x56.
- Edge records carry the unit normal at +0x14/+0x18 (2.14 fixed point). `Grid_SweepPointPushOut` pushes the point back along that normal by the penetration depth plus 0x10, makes at most 3 passes, and restores the start point if the point is still inside. `Edge_CrossDepth` and `Edge_PushOut` (both missed by the generator, no callers) are the same steps written as separate functions.
- One-frame collision boxes: `Collision_AddTempBox` takes an 0x18-byte node from the pool at 0x03000E68 (the count is at 0x03000E58), sets its world box and links it into gCollisionList. `Collision_TestAll` removes these nodes after its test.

#### World-map surfaces (code_00)
- The surface records are 0x38 bytes. `gMapSurfaces` (0x03000DFC) points to them and `gMapSurfaceCount` (0x03000E08) holds their number. The records are sorted by +0x18.
- Surface edges are 0x28 bytes and hold a height at +0x20 (at x0) and +0x24 (at x1).
- Flag 0x100 means the surface is enabled for the height query. Flag 0x200 means `MapSurface_Sweep` skips the surface or edge; `MapSurface_Enable` and `MapSurface_Disable` toggle it.
- `Mover_MoveOnMap` is the world-map version of Mover_Move. It is used by WorldMapKong, WorldMapPartner and MapVehicle4.

#### Toboggan fields (class 41, code_01)

| Offset | Meaning |
|---|---|
| +0x150 | on ground |
| +0x151 | on ground in the previous frame |
| +0x154 | ground angle (`Toboggan_GetGroundAngle`) |
| +0x158 | ground angle in the previous frame |
| +0x160 / +0x164 | velocity |
| +0x168 | buffered jump |
| +0x16C | tilt |
| +0x170 | spin speed |
| +0x174 / +0x178 | rider anchor |
| +0x182 / +0x184 | tilt limits |
| +0x192 | tilt threshold for damping |

- In pipe rooms (room flag 0x10000), `Toboggan_SpawnSprayEffect` spawns water spray with sfx 0xB3. In snow rooms (room flag 0x20000) it spawns snow with sfx 0xD.

#### Animal crates
- `EllieCrate_GetAnimalClass` maps placement +8 values 0-4 to classes 22-26: Ellie, Enguarde, Squawks, Squawks (purple) and Squitter.
- `ParryCrate_HandleMessage` spawns class 27 (Parry) and stores it in gPlayerData +0x3A8.
- 0x08018E0C (Init) and 0x08018E90 (Update) have no references. They implement a flying follower that keeps a singleton in gPlayerData +0x39C, and its animations sit next to Parry's. Its three helpers are named `UnusedFollower_*` and marked dead code.

#### Carryable barrels
Classes 20, 17 (SteelBarrel) and 15 (TntBarrel) share one layout:
- states: Float (in water, registered as a Solid platform), Idle (resting or falling, node group 26), Held, Thrown and Dropped (TNT only);
- a HandleHits routine that runs over the sensor hit list.

`Barrel_GroundFriction` is shared by classes 15, 17, 18 and 20. `Barrel_SpawnDebris` spawns the effect-0x25 pieces.

#### Squirt (boss)

Eye records:

| Location / offset | Meaning |
|---|---|
| actor +0xB8 | left eye record |
| actor +0x148 | right eye record |
| eye +0x24 | collision node, group 0x67 |
| eye +0x38 | node message (0x14 = hit) |
| eye +0x3C | anim channel, bank 0xE7 |
| eye +0x40 | hit count, at most 2 |
| eye +0x44 | eye state |
| eye +0x4C | open request |
| eye +0x50 | close request |
| eye +0x54 | blink request |

Eye states: 1 open, 2 closed, 3 opening, 4 closing, 5 hit once, 6 hit twice.

Mouth and boss fields:

| Offset | Meaning |
|---|---|
| +0x1E4 | mouth part (bank 0xE6) |
| +0x1F8 | mouth state: 0 open, 1 closed, 2 opening, 3 closing |
| +0x1D8 / +0x1DC | blink timer / blink request |
| +0x1E0 | 1 while Squirt can be hit |
| +0x238 | internal step |
| +0x240 | rounds left (`Squirt_CountRounds`: 0x1C-byte pattern records at 0x086ED1AC) |
| +0x244 / +0x254 | 4 spray actor slots and their ids |
| +0x264 / +0x268 | reward actor and its id |
| +0xA8 / +0xAC / +0xB0 / +0xB4 | shake strength / shake timer / shake offset |

Boss state order: Attack, then EyesCycle, then Vulnerable. From Vulnerable it goes to NextRound (back to Attack) or to Beaten, then Defeated.

#### Held enemies
`HeldEnemy_Set{Drop,Held,Released,Thrown}State` choose a state routine by the object's class:
- 140/141 KnikKnakYellow;
- 161/162 Knocka/Kracka;
- 246.

`HeldObject_CopyMover` copies the mover into the slot each class uses: +0x118 for KnikKnakYellow, +0xD4 for Knocka and 246, +0x104 for the others.

#### Class 120 ("Sled120") [tentative]
- It uses the same sled bank 342 (0x156) as the Toboggan and attaches the lead Kong through gPlayerData +0xBC. It has ride, zone-ride, hop and jump states.
- It has no placements. Its Init destroys the new actor when another class-120 actor already exists.
- 0x08033904, missed by the generator and unreferenced, is a second init. It counts class-55 actors and starts `UnusedToboggan_StateWaitRiderInZone`.
- It is probably an older toboggan implementation. That is not certain enough to rename the class, so it is not in a `.classes` file.

#### NpcCranky (class 214)
- `NpcCranky_SetKeys` lets a cutscene drive the actor with scripted d-pad bits at +0x68/+0x6A.
- 0x080351BC is a missed entry point that starts `NpcCranky_StatePlayAnim`.

#### Player Kong (0x0803xxxx)
- `PlayerKong_UpdateFrame` checks for water entry. A submerged Kong in a normal state switches to Dixie_StateSwim, or to 0x080433B4 when riding an animal. It then calls `PlayerKong_UpdateInWater` or `PlayerKong_UpdateOnLand`.
- `Dixie_StateHangHandle` handles grab handles in node group 0x54 (DoorHandle, KRoolBarrelSwitch). It keeps the handle in gPlayerData +0x1A0.
- `PlayerKong_ScanTobogganBoxHits` checks the three extra toboggan boxes at data +0x280.

### Fake function starts
These are listed as functions by the generator, but they are labels inside other functions. Do not name them.

- **Epilogues reached by a long-branch `bl` used as a goto:**
  - 0x08011130: epilogue of BgLayer_StreamRows;
  - 0x080119B0: epilogue of BgLayer_StreamColumns.
- **Internal labels of BgLayer_StreamRowsTiles** (branch targets of `bl`-as-goto): 0x08011B28, 0x08012568, 0x0801257E, 0x08012FE6.
- **Internal labels of BgLayer_StreamColumnsTiles:** 0x08013168, 0x08013A0E, 0x08013A2E, 0x080142F0.
- **Thumb halves of the ARM-to-Thumb veneers:** 0x080156DC (AdaptiveHuffman_InitTree_Arm) and 0x080158BC (AdaptiveHuffman_Rescale_Arm).
- **Mode-switch tail of RandomBelow_impl:** 0x08015AAC and 0x08015ABC (the ARM/Thumb tail).
- **Particles_BuildOam veneer:** 0x08015C04 (ARM entry) and 0x08015CB4 (exit).
- **Labels and epilogue in PlayerKong_ResolveContacts:** 0x08037CD2, 0x08037D9C, 0x08037E24.
- **Labels in PlayerKong_ScanSensorHits:** 0x080382D4, 0x0803A592, 0x0803A5A0, 0x0803A744, 0x0803A748, 0x0803A7A4, 0x0803A7AE.

That makes 26 fake starts.

### Missed by generator, not named
- **0x0801F544:** an unreferenced class-17 roll state, the counterpart of `Barrel20_StateRoll`. It has no setter, so its role is not confirmed.
- **0x08033904:** an unreferenced alternate init for Sled120 (see above).

### Corrections
- **0x08002F58 `Grid_GatherLineCells`:** the routine is a generic grid line walk `(grid, out, line)` and is used for edge grids and camera grids as well as terrain. Suggested name: `Grid_GatherLineCells`. The comment "touched by the sweep" should become "cells crossed by the line".
- **0x08020F04 (outside this range, unnamed, unreferenced):** it sets the roll/release state for classes 15 and 20. This is the only place `Barrel20_StateRoll` is set.

### Counts
- **Unnamed functions in range at start:** 261.
- **Named by me:** 235 of those 261, 55 marked [tentative].
- **Also named:** 11 missed-by-generator functions and 10 data symbols.
- **Fake function starts:** 26.
- **Still unknown:** 0 of the listed functions. The 2 missed starts above (0x0801F544, 0x08033904) are left unnamed because they have no references to confirm their role.

## Barrels, enemies and boss script engines (round 3: 0x08020000-0x0802FFFF)
This range holds actor-class code, not player code: carryable barrels,
Bazuka (98-102), Bazza (105/106), Booty Bird (125/126), and the bosses Arich (202/203),
Barbos (267 plus missile shell), Belcha's Knik (246), Bleak (317-319), Kaos (249-252),
KRoolenstein (258 and the electric field) and Kroctopus (294). The only player-related pieces are the
throw speeds (Barrel_SetThrowVelocity, BelchaKnik_SetThrowVelocity) and the HUD animal icon lookup.

### Barrels (classes 15, 17-20)
- Throw speeds depend on the lead Kong (Dixie, Kiddy) or on Ellie. Holding Up gives a high throw and
  turns on friction mode 10 (Barrel_ApplyFriction instead of Barrel_UpdateThrownVelX).
- Barrel data block (actor +0x68): +4 vy, +8 gravity, +0xC max fall speed, +0x10 friction.
- DkBarrel_UpdateCallSfx plays sfx 0x70/0x71 on a timer while the partner Kong is missing
  (gGameState+0x1B and +0x1D both 0). Only the first visible barrel plays it, so several barrels do
  not play it together.
- AnimalBuddy_GetHudIconAnim maps an animal class to its HUD icon anim. HudAnimalIcon_Start stores the result
  in gGameState+0x54, which HudAnimalIcon_Update reads.
- gPlayerData+0x74 seems to hold the object the Kong stands on: Barrel_AnimateRoll copies the barrel's
  roll speed to the player's anim when it equals the barrel [tentative].

### Unreferenced critter code (0x08022680-0x08022E70)
There is a group of init/update/destroy routines with their states (0x08022680 setup, inits
0x080226CC/E4/FC/714/72C, update 0x08022744, destroy 0x08022760; inits 0x08022CA4/BC; a path-follower
block around 0x08022D54-0x08022DB0). No class table entry or literal pool points to them. The generator
did not split the inits, so I named only the states it did split, as UnusedCritter_* /
UnusedPatroller_* / UnusedPathCritter_* [tentative]. These names describe what each state does, not
which enemy it was.

### ActorList_FindNone / ActorList_UnhideFound
The search loop always ends with NULL. The caller then clears flag 0x40 on a NULL result, so it does
nothing. Dixie_StateLevelEnd and others call it. It is probably a search that was left stubbed out.

### Boss script engines
- Arich: script pointer +0x1AC walks an array of state pointers (table 0x086ECD28). The value
  0x08023BCD separates phases (Arich_RewindToMarker / Arich_SkipToNextMarker). A barrel hit
  (message 0xD) skips to the next phase. Pose index +0x198 (0-9) drives the leg/body frames.
- Barbos: 8-byte steps at 0x080DF9BC (+0xD0 step pointer, +0xD4 index; Barbos_GotoStep).
  Enguarde attacks (messages 0xB/0x12) are the damage source.
- Bleak: 12-byte {fn, a, b} steps at 0x086ECE38, index +0x138. Sub-states use +0x130 (fn) and
  +0x134 (entered flag). The step table refers to three `bx lr` stubs as markers. The generator missed
  them, and I added them as Bleak_OpLoopStart (0x08028DA4), Bleak_OpLoopEnd (0x08028DA8) and
  Bleak_StateIdle (0x08028DAC).
- Kaos: 12-byte steps (+0x114 step pointer, +0x11C index). In Kastle Kaos (room 0x32) with game flag
  0x67 set, it goes straight to the break-apart op.
- KRoolenstein: 16-byte steps (+0x15C step pointer, +0x1B0 index). The alternate anim banks 0xFB/0xFC
  show the tumbling form, and bank 0xFD is the skeleton overlay used when he is electrocuted.
- Kroctopus: 12-byte steps at 0x080E172C (+0x1A0 record, +0x1A4 index; record +0 = state,
  +4/+8 = arguments). +0x1A8 = loop index, +0x1B0 = timer, +0x1B4 = bomb fuse, +0x1B8 = double bite
  flag, +0x1CC = hurt-flash phase, +0x114 = chosen tentacle (0 left, 1 middle, 2 right; see
  Kroctopus_GetPlayerZone). The eye structs are at +0x120 and +0x160 (+0 mode, +4 saved mode).
- A common pattern: X_AdvanceOnHit / Kroctopus_OnTentacleHit step forward through the list until the
  step's state is the hurt state. They set flag 0x400 to re-enter it if it is already active.

### KRoolFx (gKRoolFx 0x030011C0)
The electric field used in the KRoolenstein fight. Fields: +4 mode, +8 blend, +0xC timer,
+0x10/+0x14 window x, +0x18/+0x1C window x set by the spark, +0x20 on-time, +0x24 delay. It has its own
VBlank and split-line handlers. a_core's Camera_SplitLineIrq calls KRoolFx_SplitIrq. Hum sfx 0xB5.

### Weak / structural names
Barbos_OpSet90, Kaos_OpSet1A0, KRoolenstein_OpSetCannon8C and KRoolenstein_OpSetCannonHold only
store a field, and I do not know what the field means.

### Fake function starts
None found in this range.

### Corrections
None.

### Counts
- Unnamed at start: 287
- Named by me: 287, plus 3 missed by the generator (Bleak markers), 290 lines in r3_b.sym; 36 marked [tentative]
- Fake starts: 0
- Still unknown: 0 (the four structural names above are the weakest)

## Dixie/Kiddy twins and partner states (round 3: 0x08040000-0x0805FFFF)
Method: I wrote a token matcher over asm/us. It masks labels and literal-pool words but keeps immediates. Each unnamed
function was paired with its byte-structure twin, usually the other Kong's copy. I named the Dixie side from the code
and gave the twin the same name with the other prefix. Partner replay states were matched to lead states through the
action ids. I read the action -> state jump table in Partner_ReplaySnapshot and the action each lead state records
with Player_RecordAction.

### Layout facts
* Lead copies: Dixie code_03/04 up to 0x08047F00, Kiddy 0x08047F28-0x08054B00. Order and shape match one-to-one.
  Animation literals differ: Dixie uses 0x086ED9xx-0x086EDCxx and Kiddy uses 0x086EE2xx-0x086EE44x. Ellie, Squitter,
  Squawks and Enguarde anims (0x086EC4xx-0x086EC5xx) are on the animal's channel, so their helpers are shared by both
  Kongs (prefix `Player_`).
* Some helpers are used across the copies. DixiePartner barrel states call the Kiddy-block decel copy (0x08052ECC).
  KiddyPartner barrel states call the Dixie-block copy (0x0804629C). DixiePartner_StateRun calls the Kiddy run accel.
  The two ThrownAccelX copies are each used by the other Kong's Thrown state. I named those by their user.
  0x08044728 and 0x08044970 are byte-identical functions.
* Kiddy physics differs from Dixie's: walk max 0x180 (Dixie 0x1B0), swim decel 5 (Dixie 0x14), slower run anim
  rates (0x2D/0x19 vs 0x41/0x24).

### Action ids completed (Player_RecordAction -> partner state)
* 2 JumpLow, 3 ClimbJump, 4 JumpAlt, 5 Hop, 6 HangDrop, 7 SwimExit, 8 HandleJump, 9 jump/fall, 0xB Fall, 0xC FallAlt.
  The Dixie_StateJump entry stubs pick the id from the anim the wrapper set. The partner states for 3-8 and 0xC are
  tiny stubs that run *Partner_StateJump.
* 0x12/0x13 BallJump, 0x14/0x15 HardFall, 0x16-0x19 Ellie, 0x24/0x25 fuse climb, 0x26 InBlast, 0x27 InBarrel33,
  0x28 InBarrel93, 0x29 WarpBarrel, 0x2A InBarrel35, 0x2B InBarrel21, 0x2C ToAnimal, 0x2D HiddenInObject,
  0x2E/0x2F Blasted, 0x37 barrel-carry fall, 0x38 room entry, 0x3D/0x3E pit deaths, 0x40 InBonus/InBarrel28,
  0x49/0x4A LevelEnd, 0x50/0x51 Climb, 0x52/0x53 handle, 0x54/0x55 Hang, 0x56/0x57 WalkOut, 0x58/0x59 Offstage,
  0x5A flagpole.
* Partner "Match*Anim" helpers convert the lead's snapshot anim (+0x2C, the other Kong's script) to the equivalent
  own script. The time is rescaled with Anim_RescaleTime, and they return 1 when the anim was recognised.

### New state/field facts
* Handle hanging: ScanSensorHits stores the DoorHandle (class 135) or KRoolBarrelSwitch (259) in gPlayerData +0x1A0.
  0x08065C74 returns the grip y offset by class (0x87/0x103). The lead hangs (0x0803FFB0 / Kiddy_StateHangHandle). A
  partner thrown into a handle pulls the lead after it (`*_StateFlyToPartner`, sfx 0x5F). That partner then holds
  the handle (data +0x3FC).
* Fuse rope: FuseFlame (class 179) registers group 95. The Kong climbs it with the climb anims, and +0x310 holds the
  node pointer, whose +0 is the x the Kong is snapped to. Actions are 0x24/0x25. Rope climbing uses 0x50/0x51.
* Toboggan: 0x0803F748 / Kiddy_StateRideToboggan is the ride state (group 0x43 contact, data +0x1C8 = sled,
  actor +0x104 = 4, sfx 0x88). Dying in a pit while on it uses *_StateFallInPitToboggan.
* Pit death: Mover_TouchesSolidType4 (mover contact list +0x22 count, entries from +0x30) tests for contact type 4. The land
  physics routine then enters *_StateFallInPit. Ellie_/Squitter_StateRunAway use the same test to stop.
  Kong-Fused Cliffs forces the pit death via Player_StartFallInPit.
* Flagpole: group 56 stores the flagpole actor in data +0x3BC, and *_StateFlagpole snaps the Kong to it.
  LevelFlagpole_UpdateFlag recolours the flag by level status: palette 0x35 for status 2, 0x36 for 3, 0x37 for 1.
* Ride object: falling (vy > 0) onto a SteelBarrel in state 0x0801F2C0 stores it in data +0x74 and enters
  *_StateRideObject. With Dixie leading, falling onto the partner does the same, with sfx 0x6E.
* Ellie: +0x14C drink tick counter, +0x14D water count (max 7), +0x178 drink sfx handle, +0x160 stampede forced run.
  +0x3A4 holds the Murky Mill Sneek anchor that scares Ellie. That only happens in room 6 when the anchor is within
  0x31 px.
* Stampede Sprint (room 51): PlayerKong_UpdateMain starts *_StateEllieStampedeStart while riding Ellie in the x
  window 0x460-0x2697 px.
* Enguarde: +0x3B0 dash flag, +0x3B4 brake amount.
* Rocket Rush: RocketRushRocket code sets gPlayerData +0x1AE (hit with a partner), +0x1AF (hit with no partner) and
  +0x1B0 (rocket anim done).
* Star Barrel restart: EnterLevel stores the star barrel record in data +0x1A8 and sets *_StateCheckpointStart. That
  state is hidden, and Player_TransformIntoAnimal places the Kong by the barrel's type.
* Krack-Shot Kroc crosshair and Funky's hut put the lead in *_StateOffstage (hidden, still) via Player_EnterHiddenState.
* Hitbox_SetRotated: gHitboxDefs entries are 8 bytes {s16 x0, x1, y0, y1}. Toboggan_Update rotates the box centre
  with Sin/Cos (8.8).

### Fake function starts
* 0x08056BC6, 0x08057884, 0x08057CE6: internal labels of Partner_Follow, reached with b/bl (as documented).
* 0x08058698: the epilogue of Partner_ReplaySnapshot, used as a long-branch target.

### Generator-missed functions proposed (in r3_c.sym, comment says "missed by generator")
* Partner hidden states: 0x0805A7B8-0x0805A818 step 0xC (Dixie) and 0x0805E80C-0x0805E86C (Kiddy). Each is 12 bytes
  and sets flag 0x40.
* Other stubs: 0x0805ADF0 / 0x0805EE18 (action 0x36, bx lr), 0x0805B2D8 / 0x0805F340 (action 0x3E) and 0x0805BD1C
  (action 0x58). The Kiddy copy of 0x0805BD1C, at 0x080600AC, is outside my range.

### Suggestions outside my range (not in .sym)
* code_03: 0x0803FFB0 Dixie_StateHangHandle, 0x0803F748 Dixie_StateRideToboggan, 0x0803AB44 Dixie_StateHurtToboggan,
  0x0803AC94 Dixie_StateHurtHandOver, 0x0803E190 Dixie_AnimMove, 0x0803FBC8 Dixie_ClimbAccelY,
  0x0803626C Dixie_UpdateMovement, 0x080363F0 Dixie_PhysicsWater, 0x08036564 Dixie_PhysicsLand.
* code_06 predicates and helpers, by the state pair each one compares:
  * 0x08062E18 Player_IsHurtToboggan, 0x08062E70 Player_IsFlyingToPartner, 0x08062EC8 Player_IsAtLevelEnd,
    0x08062EF4 Player_IsEnteringRoom, 0x08062F20 Player_IsHanging, 0x08062F4C Player_IsClimbing,
    0x08062FA4 Player_IsInBarrel28, 0x0806302C Player_IsTaggingInSwim, 0x08063098 Player_IsCheckpointStart.
  * 0x080630C4 Player_IsHurtHandOver, 0x0806311C Player_IsRidingObject, 0x080631F4 Player_IsRidingToboggan,
    0x080632D0 Player_IsSettingDownBarrel, 0x0806355C Player_IsAtFlagpole, 0x080636D8 Player_IsFallingOffLedge.
  * 0x0806371C Player_IsHardFalling, 0x080637DC Player_IsTeamHardFalling, 0x0806388C Player_IsHangingOnHandle,
    0x080638B8 Player_IsWalkingOut, 0x0806393C Player_IsEllieSwimming, 0x08063A44 Player_IsEllieInhaling.
  * 0x08063A70 Player_IsEllieScared, 0x08063A9C (same test as 0x08054B18), 0x08063B98 Player_IsHiddenInObject,
    0x08063BC4 Player_IsClimbingFuse, 0x08064454 Player_SetOffstage.
  * 0x08065C74 Handle_GetGripOffsetY, 0x0806455C Mover_TouchesContactType4.

### Corrections
* Dixie_StateLoseKong2 (0x0803A864): the comment says it calls Player_PlayAnimalCrySfx. It is only a 12-byte wrapper
  that runs Dixie_StateLoseKong. The Kiddy twin, 0x08048D64, just runs Kiddy_StateHurt. The name is fine; the
  comment needs fixing.
* Player_SlowDownX (0x08040DFC) is the Dixie-block copy, used by Dixie's Ellie states. Its byte-identical copies are
  Kiddy_SlowDownX and the two *_EnguardeSlowDownX.

### Counts
* Unnamed at start: 294.
* Named by me: 290, plus 23 generator-missed stubs (313 lines in r3_c.sym).
* Fake starts: 4 (above).
* Still unknown: 0. Weakly understood ones are marked [tentative] in their comments:
  * Partner_HasFlag400: the meaning of +0x400 is unknown.
  * SteelBarrel_IsAnim27: structural name only.
  * the *_StateHardFall family: inherits the tentative Dixie_StateHardFall meaning.
  * *_StateWalkOut and *_StateRoomEntry: these exit and entry walks were not checked in the emulator.
* No new actor classes identified, so there is no r3_c.classes file.

## Player helpers, huts and sound internals (round 3: 0x08060000-0x0806FFFF, 0x080A0000+)
0x0806xxxx is the end of the player library (movement helpers, Kong/animal spawning, the long run of
`Player_Is*` state predicates, held-object placement, rider offsets, per-room player quirks), followed by
actor classes: Gleamin' Bream, grab handles, Karbine, Klasp, Knik-Knak, Knocka, KONG letters, Kroc crosshair,
Kuff 'n' Klout, Lemguin, Lurchin, Nibbla, Nid, the moving platforms, Platform344 and Re-Koil.
0x080A0000+ is huts (Funky, Swanky, build effects), the save prompt, menu sprite lists, background
trims, room names, the iris wipe, level pause, boss victory, water splash, HUD panels, bonus rooms, the banana
drawer, the ARM sound mixer internals, small sound reset helpers and two libgcc helpers.

### Player data block (gPlayerData, 0x428 bytes): fields used here
- +0x2C/+0x30 velocity, +0x34 gravity, +0x40/+0x44/+0x48 pending push velocity and its flag
  (PlayerKongs_SetPushVelocity) [tentative], +0x50/+0x52 keys, +0x58 in water, +0x70 held object,
  +0x74 object the Kong stands on, +0x91 clamp to the screen.
- +0x1A8 animal barrel / source object (its +0xC names the animal class), +0x1B4 hurt flicker timer,
  +0x1B6 second timer, +0x1B8 invincibility timer, +0x1BC sfx handle, +0x1C4 low-gravity flag
  (Player_SetLowGravityRoom: Low-G Labyrinth rooms 24/95/96), +0x2F8 blocking object, +0x30C push x velocity.
- +0x344/+0x346 position of the barrel's placement (Player_HandleBarrelContact), +0x350/+0x358 ridden animal
  actor and class, +0x3F7 = 1 for Dixie's block.
- PlayerKong_GetMoveVelocity scales by 0x90 in low gravity (0xC0 for the class-1 Kong riding animal 0x19).

### Player_Is* predicates (0x08062E18-0x08063DA8)
Each compares gPlayerActor+0x5C with a Dixie state and its Kiddy twin (some add animal states). I named them
after what the tested state does. When I identified the state only from its code, the name is marked
[tentative] and the comment gives the state address. Two predicates (0x08062FFC, 0x08063718) are `return 0`.
0x08063220 and 0x0806324C are two more predicates. The generator missed them and nothing references them.

### Carry events
Carryable objects (KnikKnak 140/141, Knocka 161/162, class 246) get four callbacks through dispatchers outside
this range: 0x08033690 dropped (PlayerKong_DropHeldObject), 0x080336C4 picked up, 0x080336F8 put down
(called from state 0x08045E3C) and 0x0803372C thrown. CarriedObject_GetCarryData returns actor+0x68+0x10 for
barrels and 0 for these classes.

### Classes
- Gleamin' Bream (144/145): a hit lights the room through 0x08084ED0 for placement x 60 frames (+0xDC).
- GrabHandle_GetHangOffsetY: class 135 uses the hitbox middle - 4 px; class 259 (KRoolBarrelSwitch) -7 px.
- Karbine (163/164): class 164 follows the player's y; the fire state spawns fireball 165/166 with sfx 0x65.
- Klasp (97): patrols its rope and chases a player hanging (Player_IsHanging) within 60 px vertically.
- KrocCrosshair: Seek drifts to the nearest class-175 placement; Target follows the player for 300 frames
  with sfx 0xA4 beeps, then Fire waits 60 frames and spawns CrosshairShot. When placement +8 is 0, Init sets
  an empty state at 0x0806B1CC (missed by generator).
- Lurchin_StateKnockedAway is the Barbos Barrier (room 38) version: it bounces between x 0xA0 and 0x168
  and goes to Defeated below y 0x190.
- Nibbla 181: hunger timer at +0x154. The follow point is 48 px behind the player.
- Moving platforms (classes 127-131 and 344 share Platform_GetSizeParam). Platform344_Init sets an empty
  state at 0x0806F76C (missed by generator). Platform344_Activate(id) starts the platform with that id.
- No new classes, so there is no r3_d.classes file.

### 0x080A range notes
- HutBuildFx_*: the spark (effect 0x31, sfx 0xA2) and wood-chip (effect 0x77, sfx 0x6B) sequence that
  Bjorn's and Funky's huts run after an item hand-over.
- NpcFunky_CheckUnlocked: three NPC variants gated by game flags 0x30, 0x31+0x32 and a 46-DK-Coin count.
- MenuSpriteList_Alloc: n x 0x14-byte nodes {sprite, SpriteWave flag, x, y, next}, used by the
  0x0807D7xx-0x0807D9xx menus. MenuWidget_FreeSprites frees them.
- Room_GetNameTextRef: level record +0x30 text id (441 = world names, 4 = hut names), +0x34 line index.
- IrisWipe table 0x087000E8: one entry {u16 anim 0x4B, u8 0, u8 3}. The meaning of the last byte, which
  IrisWipe_GetKindPalette returns, is [tentative].
- Bonus_IsChallengeComplete gates BonusCoin_StateHidden. It reads the boss-victory state
  (LevelState_GetBossVictoryState, gLevelState+0x68) in boss rooms and the bonus counters for types 1-4.
- Sound mixer (all ARM, run from IWRAM):
  - 0x03001410 is the per-frame channel budget. Snd_SetMaxMixChannels sets it to 8.
  - SndArm_Mix copies the budget, and SndArm_MixChannel calls SndArm_MixChannelSamples for each sfx channel
    and track channel in state 0x11/0x12.
  - The first mixed channel stores into the buffer 0x03002850 and later channels add to it. Each mixed
    channel uses one unit of the budget.
  - When the budget runs out, the remaining channels only advance (SndArm_SkipChannelFrame).
  - When no channel was mixed, SndMix_ClearBuffer clears the buffer.
  - SndArm_HandleSampleEnd handles loop types: 1/3 stop the channel (state 0x10), 2/4 rewind by the loop length.
- Snd_ResetTrackPitchBends fills 16 words at 0x03001420 with 0x2000. That is the usual pitch-bend centre
  value, so the name is [tentative].
- 0x080DF3F0 is a 64-bit logical shift right and 0x080DF494 a 64-bit negate. They are the libgcc helpers of
  the soft-double code (__fixdfsi, __pack_d, _fpadd_parts), named __lshrdi3 and __negdi2.

### Fake function starts
- 0x080A0326: tail of HutFunky_Update (already known).
- 0x080AD224: a default-case tail inside Bananas_InitForRoom's jump table. Bananas_InitForRoom reaches it
  with `bl` used as a long branch. It is not a separate function.
- 0x080C01FA: data decoded as Thumb code (meaningless stores into `[rX, #0x64]`, `bx pc` at the end) and
  never referenced.
- 0x080C03D0: data (119896 bytes) decoded as ARM. It has `.word`-style garbage and no references.
- 0x080DF510: everything after memcpy to the end of the ROM (7.4 MB) is data, not one function.

### Corrections
- 0x08049418 Kiddy_StateSwitchSwim should be Kiddy_StateSwitchSwim. It is entered on L/SELECT while both
  Kongs swim, is the Kiddy twin of Dixie_StateSwitchSwim, and Player_IsSwitchingSwim tests the two together.
- docs/subsystems.md (Partner_UpdateMotion): "swim-hurt state" should read "swim-switch state" for the
  same reason.
- Player_IsStompBouncing (existing) tests 0x0803D458, which us.sym names Dixie_StateStompBounce. One of the two names
  is wrong. Player_IsInFallState (0x080636D8) tests the real fall states. Someone should check the
  0x0803D458 state.

### Counts
- Unnamed at start: 242 (175 in 0x0806xxxx, 67 in 0x080A0000+).
- Named by me: 228 (173 + 55), plus 4 missed by the generator (0x08063220, 0x0806324C, 0x0806B1CC,
  0x0806F76C). That is 232 lines in r3_d.sym, 29 of them marked [tentative].
- Fake starts: 5 (0x080A0326, 0x080AD224, 0x080C01FA, 0x080C03D0, 0x080DF510).
- Still unknown: 9
  - 0x0806311C: predicate for Dixie state 0x080467F4. A jumps off at y-20, and sfx 0x6E plays when data
    +0x74 is the partner. I could not identify the move.
  - 0x08063BC4: predicate for state 0x080400CC (actions 0x24/0x25). Not identified.
  - 0x080AC550: empty `bx lr` stub called from EnterLevel. Gives no evidence.
  - 0x080AC554: empty stub called from PlayerKong_ResolveContacts. Gives no evidence.
  - 0x080AC55C: empty stub called from Enguarde_HandleAttackHits and 0x080382D4. Gives no evidence.
  - 0x080AC560: empty stub called from EnterLevel. Gives no evidence.
  - 0x080AF468: zeroes 16 entries (stride 8) at 0x030012F0 on song start. The table's meaning is unknown.
  - 0x080AF4E8: fills 16 words at 0x030023F0 with -1 on song start. The table's meaning is unknown.
  - 0x080AF554: zeroes 16 bytes at 0x030014B0 in Snd_Init. The table's meaning is unknown.

## Rocket Rush, frontend menus and room effects (round 3: 0x08070000-0x0807FFFF)
### Actor classes

#### ReKoil (111-114)
- Hop state 0x0806FE84 and air state 0x0806FF30 are outside my range. On landing (+0xA4 bit 0), 0x0806FF30 goes to ReKoil_StateLand. That state plays a landing script once, then goes back to the hop.
- 0x0806FAF0 (outside my range) is the ReKoil message handler. Its hit codes lead to ReKoil_StateDefeated. Suggested name: ReKoil_HandleMessage.
- In most actor states, actor flag 0x400 at +0x10 means "first frame in this state". Code tests it to reset the animation channel (+0x20) and do one-time setup.

#### BarrelSpawner (186-188), multi mode
- Placement +8 = extra barrels allowed. The spawner keeps up to placement +8 + 1 barrels:
  - 4 slots: +0x70 actor, +0x80 actor id (-1 = free), +0x90 spawn sequence number (counter at +0xA4);
  - +0x68/+0x6C = the newest barrel and its id.
- When the newest barrel has left the spawn point:
  - list not full: spawn another one;
  - list full: the oldest barrel is removed (Barrel_StartBlinkOut).
- While the list is full and the newest barrel is still on the spawn point, it blinks (flag 0x40 toggles every 16 frames).
- This confirms the existing [tentative] on BarrelSpawner_StateMulti.

#### Rocket Rush rocket (342), actor fields
- Position and velocity:
  - +0x204/+0x208: position at the start of the frame;
  - +0x304/+0x308: x/y velocity, clamped to +-0x180 x and +-0x240 y (+-0x300 y while boosting);
  - +0x30C: deepest y reached. The main jet only pushes up while the rocket is moving down or is within 10 px of that depth.
- Animation channels:
  - +0x20C body (bank 0x114, frames 0-8 = movement direction);
  - +0x210 timer that makes the body frame random;
  - +0x214 boarding animation.
- Jets, each a 0x14-byte block {+0 on, +4 flip, +8 phase 0-3, +0xC intensity, +0x10 channel}:
  - +0x2C8 main jet (bank 0xF5);
  - +0x2DC jet that pushes right;
  - +0x2F0 jet that pushes left (bank 0x116 for both side jets).
  - Each jet also has a sensor (+0xD8, +0x118, +0x158) that sends message 0x26 to group-0x49 hazards. The flames destroy hazards.
- Fuel:
  - +0x228 fuel, 0x10000 = full tank. Boarding gives half a tank. A fuel barrel adds a quarter.
  - Burn per frame: 4 base, +0x28 for the main jet, +0x18 per side jet.
  - Wall impacts also cost fuel. A wall hit with an empty tank makes the rocket explode.
  - +0x22C is the fuel level shown on the gauge (three HUD sprites from bank 0xD). It flashes below a quarter tank.
- +0x318/+0x31C blink flag and timer; +0x320 hidden; +0x324/+0x328 engine loop (sfx 0x66) pitch and volume.
- State flow: Idle -> (Kong touches it) Board -> Fly.
  - Boost barrel (class 345, group 0x7F) -> Boost -> AscendToPad (y <= 330 px, steers to x = 205) -> Land (y <= 250 px) -> Exit -> Idle.
  - Explode -> Crashed. Crashed is at 0x08071230, missed by the generator.
- Player-side flags set through the code_05 helpers: gPlayerData+0x1AE (hazard hit with a partner present), +0x1AF (crash), +0x1B0 (rocket landed, Kong gets out), +0x1B1 (explosion finished).
- Pad trigger: Platform344_Activate(id) puts the class-344 actor with placement +8 == id into state 0x0806F770.

#### Sneek (87-89)
- Shared init: node group 0x40, mover, snapped to the ground.
- Walk -> Turn at the patrol end. Hit codes -> Defeated.
- Sneek_SpawnDefeated is the "knocked-out Sneek" spawned by SneekWheel.
- Class 89 is placed only in Stampede Sprint.
  - After a turn, a class-89 Sneek checks one player state (Dixie 0x08043514 / Kiddy 0x080506D0). That state sits between the Ellie-barrel and Enguarde states and reads the ridden animal at gPlayerData+0x350, so it is an Ellie state.
  - If the player is in it, the Sneek stops in a special pose (script 0x086EF078). This is probably the "Ellie is scared of Sneeks" interaction [tentative].

#### Other classes
- KillerBees (169) fields: +0xB4 start x; +0xB8 start x + placement +0xA px.
  - The wait state compares the player's *y* with +0xB8, which is an x value. This looks like an original bug.
- SwitchBarrel (103) placement fields:
  - +0xA group; +0xC look in the normal state, +0xE look in the switched state (0/1/2 -> banks 0x28/0x2E/0x27);
  - +0x10 revert timer (value * 60 / 256 frames, 0 = stays switched).
  - SwitchBarrel_GetGroupType is called from the code_02 barrel code (BazukaUp_Fire, 080214EC, 08021594).
- RocketBarrel (185) fields:
  - +0xD8 = top y (placement +6 - +0xC);
  - +0xDC = rest y (top + placement +0xA);
  - +0xD4 = blast speed sqrt(placement +0xE * 0x8C);
  - +0xE0 = placement +0x12. While it is nonzero, the barrel is hidden (flag 0x40).
- Bleak's House:
  - BleakKong walk-in states compare the placement x with half the room width to choose a direction.
  - After a hit, the Kong walks back out to its placement x and enters again (180 invulnerable frames).
  - 0x08074224 / 0x0807423C are not trade-item code. They are a height-to-scale helper used by the Bleak snowballs 318/319 (shrinking as they fly into the distance).

#### World map walker (map Kong actor +0x68)
- Struct fields:
  - +0 state: 0/2 standing anims, 1 walk with dust (frames 4/7), 4 jump, 5 still pose, -1 none;
  - +4 previous state; +8 speed; +0xC MapNav block (first word = next path point {+2 x, +4 y});
  - +0x34 facing 1-8; +0x38/+0x3C from/to node; +0x40 jump frames; +0x44 step counter.
- Map_GetDirection8 is also used by the map vehicles (WorldMapPartner_StateFollow, WorldMapPartner_StateRoamMove, WorldMapKong_StateWalkFromHut).

### Frontend
- MenuList widget handlers here follow the existing TextMenuItem_Handler convention: (list, widget, event).
  - Events: 2 destroy, 3 draw, 4/5 focus change (the text sprite is rebuilt with or without the 0x1000 highlight), 8/9 up/down, 10 A, 11 B.
- TextMenu screens pass a simpler (id, event) callback to TextMenu_Create. These are named `*_OnItemEvent`.
  - Screen targets: Main menu: 6 save slots, 4 Extras, B -> 2. Extras: 44 Funky, 47 Swanky, 41 Dojo, B -> 3. Player mode: id -> gGameState+0, then 13 (name), B -> 6.
- Many screens create a raw sprite whose draw callback is only Frontend_DrawBubbles (`*_DrawBubbles`).
- Extras record panels use these holder-initial arrays: Funky 0x03000600, Dojo 0x03000580, Swanky 0x030005C4 (3 bytes per entry).
- Starting a challenge/course/run sets gGameState +0x1B4/+0x1BC (Funky), +0x134/+0x13C (Dojo), +0x178/+0x180 (Swanky): room, then 1. Swanky also forces gGameState+0x1B = 1 (partner present).
- The menu item text comes from Room_GetNameTextRef (outside my range). It returns level record +0x30/+0x34, the text block/line of a room's name. Suggested name: Room_GetNameText.
- Name / cheat entry (screens 13/15, one set of callbacks):
  - Keyboard struct: +0 length; +1 cursor char; +2 character stride; +4 text; +0xE focused key (0-29; 0x1C backspace, 0x1D end); +0x28 30 key sprites; +0x1A8 max length.
  - Key table 0x080E1C0C (gKeyboardKeys) holds per-key neighbour indices for the d-pad.
  - Shared by Dojo/Funky/Swanky name entry and TextEntry.
- Cheat table 0x086EF33C: 7 codes, each with a gGameState+4 bit (0x1, 0x4, 0x100, 0x200, 0x80, 0xC0, 0x400).
  - Immediate effects on entry: bit 1 starts the credits (room 0xE8, mode 12); 0x100 opens the music player (screen 18); 0x400 sets gGameState+0xC9 bit 0 and goes to screen 16.
  - This confirms that +0xC9 bit 0 = Extras unlocked (docs had it [tentative]).
- Options volume: stored 0-255 (+0x216 SFX, +0x218 music), shown as 10 steps (value = step * 25.5).
- Save slot status 0 = valid. The Erase button needs one valid slot. The Copy button needs one valid and one non-valid slot. The two compilation units each have their own copy of these checks.
- Game-over screen: six letter sprites (banks 0x162-0x167) that hop and bounce at y = 155.
- Logo intro:
  - The camera point comes from map object 1, with two sine bobs added.
  - The background colour is a per-scanline HDMA gradient from palette 0x1D5, chosen by camera depth.
  - The same gradient code exists for underwater rooms (DepthGradient_*). It is turned off during bonus-room and level transitions (iris wipe).

### Room effects (gRoomFxState 0x030011D8)
- RoomFx_Init cases using code here:
  - room 38 Barbos's Barrier (RoomFxBarbos);
  - room 31 Bleak's House (BG0 priority split);
  - room 25 Kaos Karnage (WIN0/WIN1 windows during KaosPart251's bombard);
  - room 56 Knautilus (BG1 scroll bob; K. Roolenstein reads the bob delta).
- Barbos effect: state 0x4C8 bytes, with fields +0x250 mode, +0x254 BG2 y offset (moved by Barbos_OpMoveToY), +0x25C phase, +0x25D ripple sign, +0x260 player line.
- Floodlit Fish: BG2 holds a 144-px light disc. It is positioned per scanline with BG2HOFS/VOFS. Lines outside the disc point at a blank row.

### Unreferenced code
- 0x08079784-0x0807A813 (about 4 KB, 25 push-lr function starts): not disassembled, with no pointer or bl references.
  - It writes BLDALPHA and calls 0x0800DB64. It looks like an unused frontend screen. Not named.

### Corrections
- None to existing names. One comment can be upgraded: BarrelSpawner_StateMulti is no longer tentative (see above).

### Fake function starts
- 0x0807BD44: the shared epilogue of SaveSlotSelect_Update. That function reaches it with long `bl` branches, so it is not a function.

### Counts
- Unnamed at start: 202.
- Named: 201 of them, plus 1 generator-missed state (0x08071230) and 4 data symbols (gRoomFxState, gDepthGradientOn, gCheatCodes, gKeyboardKeys).
- Fake starts: 1 (0x0807BD44).
- Still unknown: 0. Weakest names, marked [tentative]:
  - Sneek_ShouldStop / Sneek_StateStop (Ellie link inferred);
  - TrackerBarrel_GetWarpEntry;
  - structural map walker names MapWalker_SetStatePose / MapWalker_ClearStateIfToNode.

## Room effects, object lists and world map (round 3: 0x08080000-0x0808FFFF)
This range holds the per-room visual effects (RoomFx*, mostly HDMA scanline tables), the object-list
loader with its collision groups, the Swanky's Dash sprite reveal, and almost all of the world map:
the map Kong, the partner, the four vehicles, the scripted map events, node and progress helpers,
and the name panel. r3_f.sym has 322 function names and 19 data symbols (341 lines). 24 names are
marked [tentative].

### Room effects (RoomFx*)
- Every effect allocates a state block. The pointer goes into the holder at 0x030011D8 (gRoomFxState,
  already proposed by another agent and also used in code_07). Several effects also keep a private
  pointer: 0x030011E8-0x03001208, see the data symbols.
- Effects write per-line tables through HDma_GetLineTarget(reg, line, &stride). Their "_Frame"
  routines run from gFrameHook or gLateFrameHook. Water effects register a raw-sprite draw callback
  with Sprite_CreateRaw, which calls Bubbles_Draw on state +0x18. All the *_DrawBubbles names are those
  callbacks.
- WaterWave (WaterWave_Init 0x080828B8): +0 BG mask, +4 phase, +8 phase step, +0xC amplitude/frequency,
  +0x10. WaterWave_Update picks a writer by mask (Bg0, Bg1, Bg2, Bg3, Bg01, Bg23, or AnyMask for the
  rest).
- WaterLineFx_* draws a split at the water line: one writer for a line below the screen, one for a
  line above it, and a band writer when the line is on screen.
- Riverside Race / Lightning Lookout share code. The water writers read BLDALPHA from
  RoomFxLightning_GetBlend, and RoomFx_RefreshOnEnter redraws both after a room change.
- Lightning state (0x030011F8): +0 state, +8/+0xC strike y/x, +0x10 saved palette, +0x54 blend | 0x1000.
  The flash runs as SavePalette, DarkenSky, then FlashStep1-3. RandomDelay times the next strike.
  ClampToWater, AimAhead and FindGround place the bolt.
- Floodlit Fish (0x030011F0): +0/+4 light position, +8 light level, +0xC brighten frames.
  GleaminBream code drives it.
- Murky Mill (0x030011FC): RoomFxMurkyMill_DrawShape writes BG2HOFS/VOFS for a 0xC6-line shape around
  an anchor (+0x14/+0x18) with a sin/cos wobble. Lines outside the shape use the empty-row trick of
  RoomFxMurkyMill_HideBg2.
- OamStretch_* (Swanky's Dash): up to two sprites, one per HDMA channel, with their slots at
  0x030011E0/E4. Each one rewrites OAM attributes per scanline so the sprite grows into view, bottom
  edge first, then top edge. State +8 == 2 means done. The visual description is [tentative].
- LevelMusic_UpdateSwimMix is [tentative]. While song 0xC plays, it ramps the per-channel volumes at
  0x03001400 (channels 0-3 against 4-8) depending on the swimming / underwater state.

### Object list loader (type-5 resource, Room_LoadObjectList -> ObjectList_Build)
- gObjectTypeSizes (0x086EF444) is a 16-byte record per type: {id, count fn +4, build fn +8, entry
  size +0xC, per-point size +0xD}.
- gObjectListGroups (0x086EF3CC) holds 6 records of 0x14 bytes: {id, reset +4, alloc +8, finalize +0xC,
  free +0x10}. ObjectList_Build calls reset on every group. It then runs the per-entry count callbacks,
  each group's alloc, the per-entry build callbacks, and finally each group's finalize (a
  grid build). ObjectList_FreeGroups runs from GameLoop on room exit.
  - Group 0: empty.
  - Group 1: terrain (TerrainList_*, gTerrain, 0x20-byte segments, 0xC-byte polylines).
    Terrain_DirMatchesMask is the direction filter.
  - Group 2: type 15, CameraLines_*. Grid 0x03000830 is read by Camera_SweepPoint, so the
    "camera lines" meaning is [tentative]. CameraLines_Count (0x08083550) was missed by the generator.
  - Group 3: zones, ZoneList_*. List 0x03000880, count 0x03000878. ZoneList_Count (0x08084718) was
    missed by the generator.
  - Group 4: type 2, ObjGroup4_* (0x030011C4-0x030011D0). It builds 0x20-byte segments and a grid, but
    I found no reader outside the group, so the purpose is unknown.
  - Group 5: walls, types 0x10/0x11/0x14-0x16/0x1A/0x1B, WallList_*. Records are 0x38 bytes at
    0x03000DFC (count 0x03000E08). Segments are 0x28 bytes at 0x03000E0C, and the grid is at
    0x03000DF4. Record flag 0x200 means disabled: MapSurface_Enable clears it and MapSurface_Disable sets it.
    The map craft code (MapSurface_FindHeightBelow) uses the walls.
- The solid handler table 0x086EF3B8 is called by Mover_CollideSolids. It is referenced only from
  code_00, so I did not name it.
  - Type 1: Solid_CollideBox.
  - Type 2: Solid_CollideTopLine.
  - Type 3: Solid_CollideTopBox.
  - Type 4: Solid_CollideBoxNoCeiling [tentative].
- Zones_*: zone type 5 is a hang grip and type 6 is a climb grip, both on a 24-px grid phase. Zone
  types used on the world map are 0xE (hop), 0x17 (actor layer) and 0x19 (WorldMap_CheckZone19,
  [tentative]).

### World map
- Map state (gWorldMap 0x03001214) fields:
  - +0 state
  - +8 camera actor
  - +0x10 name panel state
  - +0xA8 node state array
  - +0xAC node count
- Event state: gWorldMapEvent 0x03001210.
- Node record (0x20 bytes) fields:
  - +0x18 auto-walk node
  - +0x1C pointer to up to 4 node ids to unlock (WorldMapNode_GetUnlockList)
- Node state fields:
  - +0: 0 hidden, 1 shown, 2 appearing after the delay in +4
  - +0x18 map entry
- gGameState fields used here:
  - +0x14 lead Kong, toggled 1/2 [tentative]
  - +0x90 level result (WorldMap_RecordLevelResult / GetLevelResultKind)
  - +0xD0 vehicle dock node
  - +0xD4/+0xD8/+0xDC vehicle x/y/direction
  - +0xE8 node to enter after landing
  - +0xEC/+0xF0/+0xF4 Kong position
  - +0xFC/+0x100/+0x104 partner position
- Map Kong (class 57) states:
  - WalkToNode, Hop, CannonFlight, OnSwingHut, JumpFromHut, WalkFromHut.
  - RoamMove and RoamIdle are free d-pad movement on the main map.
  - InVehicle, RideCableCar.
- Partner states: CannonRide, OnSwingHut, Follow, Wait, Hop, RoamMove, RoamIdle, InVehicle, CableCar.
- Vehicles 1-4 are classes 59-62. Vehicles 1-3 drive on water through Craft_SetInput, with the states
  Parked, WaitPartner, Drive and ReturnToDock. Vehicle 4 flies: its altitude is at +8, and its states
  are Parked, WaitPartner, TakeOff, Fly and LandAndEnter. The Funky menu items 2-5 map to vehicles
  1/3/2/4. I have not proven which in-game vehicle each class is, so the numbered names are neutral.
- World-map events (WorldMapEvent_*):

  | Event | What | Room |
  |---|---|---|
  | 1 | log, sets flag 0x64 | 0xB0 |
  | 2 | cable car, flag 0x29 | 0xAE |
  | 3 | Boomer fuse | 0xAC |
  | 4 | Knautilus, flag 0x56 | 0xAC |
  | 5 | uncover MapCover 366 | 0x99 |
  | 6 | K. Rool escape | none |
  | 7 | cannon | 0xD5 |
  | 8 | bird flight | none |

- The pause-screen quit confirmation (PauseScreen_*QuitConfirm) uses the yes/no dialog at
  SavePrompt_SetLayout/SavePrompt_UpdateYesNo.

### Callees outside the range (notes for whoever owns them)
- PlayerKongs_SetPushVelocity: sets the player/partner +0x40/+0x44 push (water current, used by Ripcurl Reef).
- MapSurface_Enable / MapSurface_Disable: enable/disable a wall record (clear/set flag 0x200).
- Banana348_SetAllBoxShape: sets box shape 2 on class 348 placements.
- SavePrompt_SetLayout / SavePrompt_UpdateYesNo: yes/no dialog open/update.
- MapWalker_StartJump / MapWalker_StepJump: map jump arc.
- MapWalker_CheckReverse / MapWalker_Step: map path walking.

### Unreferenced code
- 0x080812B0 / 0x08081320 are an Init/Frame pair like the Lakeside effect (wave mask 0xF). Nothing
  references them, and the generator did not split them as functions.
- 0x08086C70 (init), 0x08086D24 (frame), 0x08087028, 0x0808706C and 0x0808709C form an unreferenced
  effect with state 0x0300120C. Only its draw callback 0x08087100 was split, so I named only that one
  (RoomFxUnused_DrawBubbles) and the state pointer (gRoomFxUnused).

### Fake function starts
- 0x0808587A (sub_0808587A): the epilogue of RoomFx_Init. It is reached by `b sub_0808587A` from the
  function body, not called, and has no other references.

### Corrections
- RoomFxStormySeas_RequestBigWave (0x08081BE4) -> RoomFxStormySeas_RequestBigWave. Setting +0x14C makes
  the next wave state 3, a big wave with sfx 0x44 (RoomFxStormySeas_UpdateWaves). StormySeasTrigger
  (class 316) calls it.
- WorldMapKong_IsRoaming (0x0808C030) -> WorldMapKong_IsRoaming [tentative]. The two states it checks,
  0x0808C968 and 0x0808CC48, are the free-roam states on the main map (RoamMove/RoamIdle), not path
  walking.
- gObjectTypeSizes (0x086EF444): suggest the comment "16-byte record per object type: {id, count fn
  +4, build fn +8, entry size +0xC, per-point size +0xD}". The current comment only describes +0xC.

### Counts
- Unnamed at start: 321
- Named by me: 320 of those, plus 2 missed by the generator (CameraLines_Count, ZoneList_Count), so
  322 function lines in r3_f.sym; 24 marked [tentative]. Also 19 data symbols for globals used only in
  code_08.
- Fake starts: 1 (0x0808587A)
- Still unknown: 0. ObjGroup4_* are structural names: what the type-2 objects do is not known.
- No r3_f.classes: I found no class missing from tools/actor_names.py.

## Crafts, Funky/Swanky/Dojo games and huts (round 3: 0x08090000-0x0809FFFF)
### Craft physics library (control block = actor+0x110, i.e. craft struct +8)
- The craft struct at actor+0x108 is: +0 animation mode, +4 previous mode, +8 the shared control block. Hit points
  sit at craft +0xA0 for the boats (actor +0x1A8) and craft +0x9C (actor +0x1A4) for hovercraft / turbo ski.
- Control block fields found here (adds to the existing notes): +4/+8 previous x/y, +0xC movement angle,
  +0x10 heading, +0x14 target heading, +0x18 steering target (-1 none), +0x1C/+0x20 velocity x/y,
  +0x24 vertical speed, +0x28 gravity, +0x2C turn rate, +0x30 thrust, +0x34 base drag, +0x38 max speed,
  +0x3C slip angle, +0x40 grip, +0x44 slip drag, +0x48 reverse slip bias, +0x50 lap count (AI), +0x54 on the surface,
  +0x5C control mode (0 = rotate with Left/Right + B thrust; 1 = d-pad gives an absolute direction),
  +0x60 "no thrust while airborne", +0x64 thrusting, +0x68/+0x6C wake timer / interval.
- Per-frame order used by every craft drive: wall bounce (mover contact bit 2, wall angle at mover +0x23, 16 damage),
  Craft_HandleInput, Craft_UpdateHeading, Craft_ApplyDrag, Craft_TurnVelocity, Craft_LimitSpeed, type-specific
  animation, wake spray, Craft_Move (3D: z at actor +8 with gravity), Craft_UpdateShadow.
- Craft types (anim banks from gActorClasses): 0x9E boat (classes 59, 229), 0x9F hovercraft (61, 230),
  0xA0 turbo ski (60, 231), 0xA1 gyrocopter with rotor bank 0xA2 (62, 232). Banks 0xA3/0xA4 are the riding
  Dixie/Kiddy (16 directions). The type-specific drives are Hovercraft_Drive, TurboSki_Drive, Gyrocopter_Drive;
  the boats use the existing FunkyEnemyBoat_Drive.
- Shadow: a second channel using the craft's bank with palette 0x132 at channel +0x1C, shown only when the craft is
  more than 1 px above the ground, offset by the height and scaled down.
- Effects: wake spray bank 0x136, impact star 0x31, smoke puff 0xAA, explosion 0xB4.

### Funky's challenges
- gGameState+0x1B4 = challenge room, +0x1B8 = 1 when started, +0x1BC = replay mode (set to 1 by the challenge
  select frontend screen, 0 when started from Funky's hut). In replay mode the run ends with "MISSION END" and the
  record is checked; otherwise "MISSION COMPLETE!/FAILED!".
- FunkyGame_Update states: 0 fade in, 1 play, 2 fade (quit), 3 fade out to the state in +8, 4 "GET READY!",
  5 "GO!" (FunkyGame_UnlockInput), 6 failed, 7 complete (StoreResult), 8/9 not examined (9 follows FunkyGame_Quit), 10 replay end with record check,
  11 replay end without result.
- Challenge score block (state +0x84) is allocated per room by FunkyGame_InitChallenge. Timers: Destroy 3600 frames,
  Protect and Disarm 7200, Race counts up, unused Slalom 14400.
- Laps: every craft counts finish-line crossings at actor +0x160. Destroy (0xB7) and Race (0xEA) have checkpoint
  lists (gFunkyDestroyCheckpoints / gFunkyRaceCheckpoints); a checkpoint is a type-2 map object id whose linked
  object defines a line. The player's race place is the number of class-239 boats with more laps, a later checkpoint,
  or the same checkpoint and a smaller distance to its line.
- FunkyHovercraft_SpawnById and FunkyTurboSki_SpawnById start their placement search with class 229 (0xE5) and only
  continue with their own class; FunkyGyrocopter_SpawnById uses its own class throughout.
- Protect: at most one raider normally; when none is present one is spawned at once.
- The unused fifth challenge (room 0xEB, class 232, "FunkySlalom") is a gyrocopter: class bank 0xA1, driven by
  Gyrocopter_Drive. Its win check always returns 0 and its HUD routine is empty. Its rotor channel uses the body bank
  0xA1 rather than 0xA2 (as in MapVehicle4).

### Swanky's Dash / Cranky's Dojo
- Swanky exit: gGameState+0x170 = pickups, +0x180 = record mode (frontend screens 0x2F/0x30), else room 0xC9.
- Dojo exit: gGameState+0x12C = critters deflected, +0x130 = all deflected, +0x13C = record mode (screens 0x29/0x2A),
  else room 0xC7. State +0xD4 (Dojo) and +0xCC (Swanky) zero the score when set [tentative: quit].
- Dojo spawner (state +0x4C, 0x24 bytes): +0 wave table (records 0x24 bytes, +0 critter count, +4/+8 RandomRange bounds,
  +0x14/+0x18 random thresholds), +4 wave count (3), +8 delay, +0x10 wave index, +0x20 first-wave flag, +0x21 done.
  Tables per room 0xBF-0xC6 and 0xEF at 0x086F2E70.. (0x6C apart).
- DojoKong (class 331) is a pose graph: three guard poses (up, side, down) entered and left by playing the pose
  script forwards/backwards (DojoKong_SeekScript sets the start time), plus direct side<->up and side<->down
  transitions. +0x68 = held side key (Left/Right), +0x6C = the opposite key. A swing box (group 0x78, sensor 0x79)
  is set per animation frame; contacts on it count deflections at +0x114.

### Huts
- NpcFunky213 is moved by scripted d-pad bits written to +0x70 (NpcFunky213_SetInput from the Funky hut code),
  same idea as the class-215 Cranky.
- NpcBananaQueen290: the reunion raises the scene by 74 px (+0xB8; BG layer offset at gBackground+0xFC and the
  glyph channels' y offsets); NpcBananaQueen290_SetRisen applies the end position when the flag is already set.
- Cranky prize icons: thresholds 5/10/15/20/25/30 deflected critters (score gGameState+0x12C).

### Corrections
- 08093A1C FunkyGame_CheckFailed -> FunkyGame_CheckFailed: it returns 1 on failure only (player wrecked, time up or lap
  done with fewer than 10 boats, no Kongs left, race finished but not first). Its result leads to state 6
  "MISSION FAILED!" (state 11 in replay mode). The success test is 08093B24 (FunkyGame_CheckWon).
- 08092510.. FunkyGyrocopter_* (class 232): the craft is the gyrocopter (bank 0xA1, Gyrocopter_Drive); consider
  FunkyGyrocopter_*. "Slalom" is not supported by the code.
- MapVehicle1-4 (classes 59-62) are boat, turbo ski, hovercraft and gyrocopter (banks 0x9E, 0xA0, 0x9F, 0xA1);
  names could become MapBoat/MapTurboSki/MapHovercraft/MapGyrocopter.
- 08090A10 FunkyEnemyBoat_ShouldStop: +0x160 is the lap counter (finish-line crossings, Craft_AiFollowCheckpoints),
  so the [tentative] can go.

### Fake function starts
- None found: every listed start is a real routine (0809441C is a referenced `bx lr`, 08094514 a referenced
  `return 0`).

### Generator-missed
- 0809B550 NpcBananaQueen290_StateIdle: `bx lr` state routine installed by NpcBananaQueen290_Init.

### Counts
- Unnamed at start: 167. Named: 167 functions + 1 generator-missed function + 11 data symbols (179 lines).
- Fake starts: 0. Still unknown: 0. Weak names are marked [tentative] (BG tile animation = water,
  SwankyDash_LoadCommonData, Brash "beaten" animation).
