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
- Particle pool at 0x0300115C (0x58-byte entries) around 0x080148C4-0x08014DC4, VBlank/HBlank callback helpers 0x08015F0C-0x08016128 (incl. sub_08016128), and actor class code from 0x0801649C were not analysed enough to name.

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
- Climb (vertical rope): up -0x1A0 (B: -0x250), down 0x210/0x240; A + direction -> ClimbJump; off the rope -> ClimbFall. Rope test via sub_08084A98(x, y, 7).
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
- 0x0803B888 = PlayerKong_ApplyKongSprite; 0x0803D608 = PlayerKong_DropHeldObject (per-class drop state: class 20 -> 0x0801C454, 17 -> 0x0801F2A0, 15 -> 0x0801FF3C, 18 -> DkBarrel_StateDropped, several enemies -> sub_08033690; copies x vel when swimming; then HeldObject_ResetMover).

### Collision groups seen from the player side (CollisionNode_Register immediates)
- 3 Kong body (jump), 4 Kong attack (ball jump), 26 carryable barrels (classes 15/17/18/20), 27 collectibles (letters, coins, balloons, bear coin, switch barrel), 28 BonusBarrel, 29 StarBarrel, 30 Barrel32 (blast barrel), 31 class 33, 32 class 35, 33 class 34, 34 EllieCrate, 35 animal buddies 22-26, 41 class 28, 42 banana bunch 29, 43 banana 31, 44 class 21, 49 held barrel, 50 DkBarrel19, 53 EnguardeBarrel, 56 level flagpole, 62 class 54.

### code_02 / code_03 actor classes
- Callbacks in range (gActorClasses): 18, 19, 29-31, 49/347, 54, 68-71, 98-102, 105-106, 120, 125/126, 142/143, 179, 202-203, 214, 241-274, 294-296, 303-326, 346/348, plus PlayerKong class 1.
- Class 18 and 19 both call Player_RestorePartner when broken -> DK-barrel type objects. 18 is carryable (group 26/49; thrown/dropped states); 19 uses group 50 and removes itself when both Kongs are already present in some rooms.
- DropItem_Spawn (0x080231C4) maps drop type 1-15 to classes; used by BootyBird and KocoRed (type from placement +0xA or +0x10).
- Bazuka (98) fires classes 100 (barrel), 101 (TNT), 102 (keg) via three spawners taking (x, y, dir, speed); class 99 shares Bazuka graphics.
- Bazza_Init spawns class 106 (Bazza's fish, tentative). Arich spawns class 203; Belcha spawns 245 (barrel art), which spawns 246 (Knik-Knak art).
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
  the copy (`sub_0806493C` Dixie / `sub_08064BEC` Kiddy, physics, replay targets).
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
* Partner_UpdateMotion: if the lead is in its swim-hurt state, the partner moves on its own physics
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
  (`sub_08018698`). Lakeside Limbo uses param 0.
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
  * 52/53: breakable object; when hit: sfx 0x14, debris via `sub_08055F24`, then destroyed.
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
* sub_0806BAA8, sub_0806BE9C and sub_0806C550 are therefore not terrain code. 0806BAA8 is the shared init of classes 72/73 (hitbox, node group 0x47, mover, snap to ground). 0806C550 is class 155's init.

### Classes / other
* KONG letters: the collected flags are 4 u32s at 0x030003C4 (base 0x030003C0 + 4). The update/destroy callbacks shared by classes 10-13 were unnamed only because actor_names gives each letter its own base name.
* GhostBarrel placement fields:
  * +0x0A: shown time; +0x0C: hidden time (value * 60 / 256 = frames);
  * +0x0E: used for the initial timer (exact meaning unchecked); +0x10/+0x12: a point handed to the camera (Camera_SetTarget) while loaded, or -1;
  * +0x14: allowed-direction mask (high byte 0xFF = random from the mask).
  * Directions for Player_BlastFromBarrel: 0 = up, 4 = right, 8 = down, 12 = left. The speed table is cos/sin of 22.5 and 45 degrees (0xEB, 0xB5, 0x64).
* sub_08073F00 / sub_08073E64 / sub_08074084 (23/13/24 calls) take a 12-entry index.
  * sub_08073F00 tests a game flag per index (0x30-0x37, 0x13, 0x20, 0x2F, ...).
  * sub_08073E64 maps the index to a hut-dialogue text id (0xC0, 0x17B-0x188).
  * sub_08074084 combines them. Callers are hut/NPC code in code_09/0A. These are probably per-Brothers-Bear progress checks, not named.
* sub_0807C0B8 / sub_0807C284 build and free the 6 sprites of a save-slot summary (SaveSlotSelect, GameOverSave). They are not named because the sprite contents were not checked.
* sub_0807F7C4 / sub_0807F868 / sub_0807F8A4 are init / update / draw of a 3-layer object (+8, +0x60, +0xB8) used by code_08/0A scenes. Not named.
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
- RoomFx_Init (0x08085070) switches on gBackground+6 (room id - 2) and sets up the effect for that room: a scanline/HDMA table (HDma_Setup), frame callbacks at 0x030011B4/0x030011B8 (sub_08015FC8), and a VBlank hook at 0x03001180 + gVBlankCallback (sub_08015FDC). Each effect usually has an Init, a per-frame routine and a VBlank routine. RoomFx_Update (0x08085884) runs every frame.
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
- 0x080DD900+ library: memcpy (0x080DF4AC), fp-bit soft double (__muldf3 = unpack x2 + _fpmul_parts + pack;
  __floatsidf; __fixdfsi), used only by sub_08071700/sub_08071808 (int * 2.5).
- Lfsr33Step_FromThumb is a Thumb `bx pc` veneer whose ARM half branches to Lfsr33Step (0x08015AF4).
- Not named (unclear): the frontend raster effect at 0x03001238 (sub_080A35E0..sub_080A39C0, HBlank-style list),
  per-hut scripts at 0x080A03F8-0x080A1144 (Swanky's hut uses Swanky_GetRoomForMapLocation), HUD panel helpers
  sub_080A9A90/9B40/9B7C/9C90, sub_080A87EC (boss coin check), sub_080A7518/75A8/7654 (gGameState +0x7A/+0x7C
  room bookkeeping via Room_GetLevelSlot).
