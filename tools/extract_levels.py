#!/usr/bin/env python3
"""Export every level/screen record with its object list, actor placements, map data and banana layout as JSON.

Sources (docs/notes.md, docs/subsystems.md; addresses US):
  level table      gLevelTable, 0x9C-byte records (tools/levels.py find_table). Field names and readers: RECORD_FIELDS
                   below; flag bits: RECORD_FLAGS; bonus types: BONUS_TYPES (BonusIntro_Init 0x080AC030,
                   Bonus_IsChallengeComplete 0x080AC444, Banana_GetAnim 0x080AD274).
  object list      archive type 5, record +0x0A (Room_LoadObjectList 0x08002EF4 -> ObjectList_Build 0x0808433C):
                   s16 count, `count` entries {u16 type, s16 x, s16 y, s16 points, ...} sized by gObjectTypeSizes
                   (+0xC entry size, +0xD per-point size), then, 4-byte aligned, the points of each entry in order.
                   Entry layouts from the build callbacks: TerrainList_Build / ObjGroup4_Build (+8 flags = edge
                   direction mask | 0x400 hazard | 0x800 | 0x2000 back plane), ZoneList_Build (+8..+0xE bounds
                   x0,y0,x1,y1, +0x10 id), CameraLines_Build, WallList_Build (+8 flags, +0xA..+0x10 bounds,
                   +0x12/+0x14/+0x16 heights). Point = s8 dx, s8 dy (x2 px) [, s8 dz (x2 px), pad] [, s16 nx, ny =
                   the edge's unit normal in 2.14 fixed point, pointing to the open side]. Every polygon is closed.
                   Zone types, wall types and the meaning of each field: OBJECT_TYPES / ZONE_TYPES below.
  actor list       archive type 6, record +0x0C (tools/actors.py): u16 count, {u16 flags, u16 class, s16 x, s16 y, ...}
                   sized by the class record +0x18. Class names: tools/actor_names.py (US numbering; prototype
                   classes are matched to US ones through their callback symbols).
  map data         archive type 7, record +0x0E (Room_LoadType7 0x080057E0): s16 count, entries grouped by type
                   {s16 type, s16 x, s16 y, s16 id, s16 links[]}, size per type from gMapDataTypeInfo (+4); type 3
                   is {s16 type, s16 x}. A link is the index of another entry of the same type (MapData_GetLink),
                   -1 = none. Entry types: MAP_DATA_TYPES below.
  banana layouts   gBananaLayouts, selected per room by Bananas_InitForRoom's switch (case = room - 1):
                   {u16 cells, u16 bananas, ptr cell[]}; cell {s16 x0, x1, y0, y1, n} + n x {u8 dx, u8 dy, u16 i<<1|f}.
  world-map nodes  the 10 per-area 0x20-byte node tables of WorldMapNode_Find ({id, up, right, down, left, room,
                   auto-walk node, unlock list ptr}), id -1 ends a table.
Output (outdir = <root>/<ver>/levels/): levels.json (overview), room_<id>_<name>.json, banana_layouts.json,
world_map_nodes.json, object_types.json, index.json, and overlays/room_<id>_<name>.png (terrain, walls, zones,
camera lines and map data drawn on the composite from the backgrounds module, when that has been run first).

Usage: extract_levels.py <ver> [-o outdir]
"""
import json
import os
import re
import struct
import sys


def _find_tools():
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (here, os.environ.get("DKC3_TOOLS", ""), os.path.join(os.path.dirname(here), "tools")):
        if p and os.path.exists(os.path.join(p, "common.py")) and os.path.exists(os.path.join(p, "levels.py")):
            if p not in sys.path:
                sys.path.insert(0, p)
            return p
    raise SystemExit("cannot find the repo tools/ directory (set DKC3_TOOLS)")


_find_tools()
from common import REPO_ROOT, ROM_BASE, cstr, load, u16, u32  # noqa: E402
from decompress import Archive  # noqa: E402
from levels import REC_SIZE, find_table  # noqa: E402
from actors import CLASS_REC, actor_lists, class_table  # noqa: E402
import text as textmod  # noqa: E402

KIND = "levels"

RECORD_FLAGS = {0x1: "bonus room", 0x2: "boss", 0x4: "level (GameMode_GoToRoom -> mode 1)", 0x8: "water",
                0x10: "world map", 0x20: "bonus room keeps the animal buddy (EnterGameMode3)",
                0x40: "icy ground (Room_IsIcy; with 0x20000)", 0x80: "toboggan rooms (Room_TestFlag80)",
                0x100: "rope/hook grabbing on (PlayerKong_UpdateOnLand, Kiddy_PhysicsLand)",
                0x200: "hut / backdrop", 0x400: "barrel/vehicle levels (actor plane code)",
                0x800: "Bleak's House", 0x1000: "cave (Banana Bird / Brothers Bear caves)",
                0x2000: "rope zones (type 7): 1 px hang offset, rounded (same code as 0x4000)",
                0x4000: "rope zones (type 7): 1 px hang offset, rounded (same code as 0x2000)",
                0x8000: "End Sequence", 0x10000: "pipe levels", 0x20000: "snow (toboggan spray)",
                0x40000: "Ellie can drink and squirt water", 0x80000: "credits", 0x100000: "hero page"}
# record +0x40, confirmed in code: BonusIntro_Init picks text 7 line / background room, Bonus_IsChallengeComplete the
# win test, BonusRoom_Init the counter (types 1/4 -> gGameState+0x70), Banana_GetAnim draws type-1 bananas as stars
BONUS_TYPES = {1: "collect stars", 2: "bash the baddies", 3: "find the coin", 4: "collect green bananas",
               5: "level warp (text and intro only; no record uses it)"}
BONUS_INTRO_ROOMS = {1: 164, 2: 166, 3: 165, 4: 163, 5: 168}   # BonusIntro_Init: LoadBackground(room)
RECORD_FIELDS = {
    "0x00": "index: room id; LoadBackground copies it to gBackground+6 (the 'current room' of most code)",
    "0x04": "name: developer name (copied by LoadBackground, never read)",
    "0x08": "bg_palette: type-0 palette id (Background_Init -> BgPalette_Load; RoomFxSnow_Get*Palette)",
    "0x0A": "object_list: type-5 entry (Room_LoadObjectList), 0xFFFF none",
    "0x0C": "actor_list: type-6 placement list (Room_LoadType6), 0xFFFF none",
    "0x0E": "map_data: type-7 entry (Room_LoadType7), 0xFFFF none",
    "0x10": "bg_stream_mode (byte): 0 = all 4 layers loaded to VRAM; 1 = layer 0 streams tiles from a RAM char "
            "set; 2 = layers 0 and 1 stream, layer 1 reuses layer 0's metatiles (Background_Init -> gBackground+4)",
    "0x14": "flags (RECORD_FLAGS)",
    "0x18": "unused_18: 0, or -1 on SPRITE GRID / SAVE PAGE / WORLDMAP PAUSE / FRONTEND; no reader",
    "0x1C": "level_number: 2-bit level status index (Room_Get/SetLevelStatus, FindRoomByLevelNumber); -1 none",
    "0x20": "parent_room: map room of a level / level room of a bonus room (WorldMap_GetAreaOfRoom, "
            "Room_GetParentMapIndex, WorldMap_GetNodeLevelIndex, CountRoomsInGroup)",
    "0x24": "unused_24: 1 on the four underwater levels and two Exit rooms; no reader",
    "0x28": "dk_coin_id: DK Coin bit (Room_GetDkCoinId) = level number without bosses; -1 none",
    "0x2C": "bonus_coin_id: Bonus Coin bit (Room_GetBonusCoinId; BonusCoin_*, boss rewards, "
            "CountCollectedBonusCoinsInGroup); -1 none, 4 = filler on screens",
    "0x30": "name_text: text id of the room name (Room_GetNameTextRef, WorldMap_CreateNameText)",
    "0x34": "name_line: line of name_text (also the cave / course / world index)",
    "0x38": "music: song (Room_PlayMusic); -1 none",
    "0x3C": "sprite_priority: OBJ priority 0-3 for new sprites (gSpriteDefaultOrder; EnterLevel, EnterGameMode3, "
            "HutScreen_Init)",
    "0x40": "bonus_type (BONUS_TYPES)", "0x44": "bonus_time: seconds", "0x48": "bonus_target: count",
    "0x4C": "4 x 0x14 BG layer blocks: +0 fours, +2 chars, +4 map, +6 flags, +8 BG priority (Background_Init "
            "-> layer +0x2D), +9 pad, +0xA/+0xC/+0x10 copied to layer +0x30/+0x34/+0x38",
}
PLACEMENT_FLAGS = {"0x0007": "movement type (Motion_InitFromPlacement)", "0x0008": "done, no respawn "
                   "(Actor_MarkPlacementDone)", "0x0010": "spawned", "0x0020": "group (id at +8) leaves together",
                   "0xF800": "box shape = flags >> 11 (gBoxShapeTable)"}
# zone type (= object type) -> meaning; "id" says what the zone's +0x10 id is used for. No data = no entry of that
# type in any of the four versions.
ZONE_TYPES = {
    3: "toboggan slide: the sled (class 55, Toboggan_Init/StateIdleInZone/StateRideZone/StateAirborne) rides along "
       "the zone's top edge (pipe slides of Demolition Drain-Pipe and Surf's Up)",
    4: "pit: a mover with flag 0x20000 collects the zones it is in (Mover_Move -> Zones_CollectAt); "
       "Mover_TouchesSolidType4 finds type 4 -> Kong falls in the pit (Dixie/Kiddy_StateFallInPit), thrown partner "
       "or runaway animal is lost",
    5: "vertical climbing rope: grabbed from a jump or from a hanging rope (Zones_GetHangGrip), climbed in "
       "Dixie/Kiddy_StateClimb; the rope is the x where (x - id - 11) mod 24 <= 4 (Zones_GetGridPhase)",
    6: "rope drop-off: a climbing Kong inside it falls off (Zones_IsClimbGripAt -> Dixie_StateClimbFall) "
       "[tentative; no data]",
    7: "horizontal hanging rope: hand-over-hand hang (Dixie/Kiddy_StateHang), entered from climbing or jumping "
       "(Zones_HasTypeAt 7 at y - 27 px); y on a 24-px grid in rooms with flag 0x2000",
    8: "web-platform stop: a Squitter web platform touching it shrinks (SquitterWebPlatform_Update) [no data]",
    9: "jump zone of the unused toboggan: A jumps (UnusedToboggan_StateRide) [no data]",
    0xA: "camera zone: while the player is inside, Camera_ApplyZones clamps the camera with Camera_ClampToZone and "
         "the player with Camera_ClampPlayerToScreen, as the id bits say (CAMERA_ZONE_BITS)",
    0xB: "free-camera zone: while the player is inside, Camera_ApplyZones does nothing (no zone clamp, no camera "
         "lines) [no data]",
    0xC: "no reader found [no data]",
    0xD: "no reader found [no data]",
    0xE: "world-map hop zone: the walking Kong / partner hops (WorldMap_IsInHopZone); id 1-16 = destination "
         "(WorldMap_ZoneIndexToNode -> node id)",
    0x12: "Funky's challenges: id 0 = start / safe zone (FunkyKong_IsInSafeZone, FunkyMine_IsInStartZone; a mine "
          "brought back here by the thief returns home), id 1 = disposal zone (a towed mine goes to its centre and "
          "is disarmed, FunkyMine_StateTowed)",
    0x13: "water pool: a Krack Shot Kroc crosshair shot landing inside splashes (CrosshairShot_StateFlyIn)",
    0x17: "world-map sprite layer: actors inside take the zone id as their layer (WorldMapKong/Partner_UpdateLayer, "
          "WorldMap_UpdateActorLayer)",
    0x18: "no reader found [no data]",
    0x19: "world-map rocks and waterfalls (WorldMap_CheckRocksAndFalls): id 1 = row of rocks (the hovercraft and turbo "
          "ski hop when they leave it), id 2 = waterfall (pushes the turbo ski back down until it falls to the foot)",
}
CAMERA_ZONE_BITS = {0x01: "camera top >= zone top", 0x02: "camera bottom <= zone bottom",
                    0x04: "camera left >= zone left", 0x08: "camera right <= zone right",
                    0x10: "player y >= camera y + 16", 0x20: "player y <= camera y + 160",
                    0x40: "player x >= camera x + 8", 0x80: "player x <= camera x + 232"}
# wall-record (group 5) types: which code enables them (they start disabled with flag 0x200 unless type 0x10)
WALL_TYPES = {0x10: "wall: always on; edges block map movers (MapSurface_Sweep)",
              0x11: "surface type 0x11: no data, no code",
              0x14: "boat-only walls (MapBoat_EnableWalls)", 0x15: "hovercraft-only walls (MapHovercraft_EnableWalls)",
              0x16: "walls for the Kong on foot (WorldMapKong_EnableWalls; disabled when boarding a vehicle)",
              0x1A: "walls enabled when the volcano has risen (WorldMap_EnableVolcanoWalls, flag 0x65)",
              0x1B: "walls enabled by WorldMap_EnableCoverWalls (flag 0x70) [tentative]"}
OBJECT_TYPES = {0: "none (no callbacks)", 1: "terrain polygon (collision)",
                2: "second terrain-like segment set (ObjGroup4): built into its own grid that nothing reads; "
                   "no data in any version",
                15: "camera boundary polygon: screen corners are pushed out of it (Camera_SweepPoint) while the "
                    "player is in no camera zone"}
OBJECT_TYPES.update({t: "zone: " + m for t, m in ZONE_TYPES.items()})
OBJECT_TYPES.update({t: "wall / map surface: " + m for t, m in WALL_TYPES.items()})
# Segment_FlagsFromAngle: direction class of an edge from ArcTan2(dx, dy) (direction of travel, clockwise from +x,
# screen y down). Polygons are wound clockwise, so the outward normal is the direction minus 90 degrees.
DIR_CLASSES = {0x01: "top face (travel -44..45 deg)", 0x80: "steep top face (45..56 deg either way)",
               0x20: "right side (travel 56..91 deg)", 0x10: "right overhang (91..124 deg)",
               0x40: "steep bottom face (124..135 / 226..238 deg)", 0x02: "bottom face (135..226 deg)",
               0x04: "left overhang (238..270 deg)", 0x08: "left side (270..305 deg)"}
DIR_MASKS = {0xFF: "solid on all sides", 0xA9: "tops and sides only (floor class): passable from below",
             0x56: "undersides only (ceiling class)"}
TERRAIN_BITS = {0x400: "hazard surface (molten vats): contact hurts the Kong / loses a thrown partner",
                0x800: "terrain: never set; walls (EU/JP): edge blocks only movers with flag 0x800 (Funky's hovercraft)",
                0x2000: "back plane: Terrain_Sweep skips it for movers whose +8 bit 1 is set (barrel levels)"}
WALL_BITS = {0x100: "set by WallList_Build for every type but 0x10: surface with a height (MapSurface_FindHeightBelow)",
             0x200: "disabled (MapSurface_Enable clears it)", 0x1000: "edges block (MapSurface_Sweep)"}
MAP_DATA_TYPES = {
    0: "world-map path point: id = world-map node id (WorldMapNode_Find tables), 0 = bend of a path; 4 links = "
       "the path graph (MapData_SearchPath, MapWalker, WorldMap_OpenPath, vehicle docks)",
    1: "level path point: id >= 0 starts path <id>, -1 = later point; 1 link = next point (PathFollower: Kopter, "
       "Swoopy, unused critter; camera goals of the logo intro; unused RoomFxUnused path in Surf's Up)",
    2: "race checkpoint line: id = checkpoint number, line from the point to its link (MapLine_IsCrossed, "
       "Craft_AiFollowCheckpoints, FunkyTurboSki_UpdateRace; Cobra Track 0 and 3)",
    3: "plane-swap marker {type, x}: an odd number of markers left of x puts actors on the other plane "
       "(Room_IsPlaneSwappedAtX; barrel levels)",
    4: "moving-platform path (Platform344, Rocket Rush): id >= 0 starts a path, link = next point (MapNav)",
    5: "world-map actor path / spot: id >= 0 starts a path (cable car, K. Rool's hovercraft, Banana Queen, Boomer's "
       "fuse, Kremwood log; EU/JP raider-boat escape points in Cobra Track 1), link = next point",
}
GROUP_OF_PREFIX = {"TerrainList": "terrain", "ObjGroup4": "group4_segments", "ZoneList": "zone",
                   "CameraLines": "camera_lines", "WallList": "wall"}
GROUP_NOTES = {"terrain": "group 1: closed collision polygons -> gTerrain grid (Terrain_Sweep, Terrain_Find*); "
                          "flags = edge direction mask | 0x2C00 bits copied to the segments",
               "group4_segments": "group 4: type 2, built like terrain into its own grid (gObjGroup4Grid) that "
                                  "nothing reads; no type-2 entries in any version",
               "zone": "group 3: polygon zones (Zones_*), zone type = object type, +0x10 id per type",
               "camera_lines": "group 2: camera boundary polygons in gCameraBoundGrid; Camera_ApplyZones pushes the "
                               "four screen corners out of them when the player is in no type-0xA zone",
               "wall": "group 5: world-map / Cobra Track wall polygons (MapSurface_*), with heights"}


def _bits(v, names):
    return [names[b] for b in sorted(names) if v & b]


def _dir_names(mask):
    return DIR_MASKS.get(mask) or [DIR_CLASSES[b] for b in sorted(DIR_CLASSES) if mask & b]
# kinds whose record +0x30/+0x34 names the room (other records hold 0 / line 0 there)
NAMED_KINDS = ("level", "boss", "exit_room", "world_map", "hut", "cave")
EXIT_CLASSES = {3: "entry marker (+8 id: 0 start, 1/2/3 bonus returns, 9/99 warp returns; +0x10/+0x12 camera point, "
                   "-1 none; +0x16 starting animal 0-4 = class 0x16-0x1A, 5 none; flags bit 0 clear = flipped)",
                16: "bonus barrel (+8 bonus room -> gGameMode3Room, +0xA return marker id -> gReturnMarkerId, "
                    "+0xC 1 = back plane, +0xE non-zero = starts hidden)",
                21: "return barrel", 28: "warp barrel (+8 = target marker id)",
                48: "exit-room warp (+8 = target room -> player data +0x34A, ExitRoomWarp_HandleMessage)",
                50: "level flagpole (end of level)"}
PLACEMENT_FIELDS = {3: {8: "marker_id", 0x10: "camera_x", 0x12: "camera_y", 0x16: "start_animal"},
                    16: {8: "target_room", 0xA: "return_marker", 0xC: "back_plane", 0xE: "hidden"},
                    28: {8: "target_marker"}, 48: {8: "target_room"}}


def load_syms(ver, by_addr=False):
    out = {}
    path = os.path.join(REPO_ROOT, "symbols", "%s.sym" % ver)
    if not os.path.exists(path):
        return out
    for line in open(path, encoding="utf-8"):
        p = line.split()
        if len(p) >= 2 and not line.startswith("#"):
            try:
                a = int(p[0], 16)
            except ValueError:
                continue
            if by_addr:
                out.setdefault(a, p[1])
            else:
                out[p[1]] = a
    return out


def _write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)


def _safe(s):
    return re.sub(r"_+", "_", "".join(c if c.isalnum() else "_" for c in s)).strip("_")[:40]


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


def s32(v):
    return v - (1 << 32) if v & 0x80000000 else v


# ---------------------------------------------------------------------------------------------- actor class names

def class_names(ver, d):
    """class -> (name, US class number or None, source). US/EU/JP use tools/actor_names.py directly; the prototype's
    classes are matched to US classes through the symbol names of their Init/Update/Destroy callbacks."""
    try:
        from actor_names import CLASSES
    except Exception:
        CLASSES = {}
    ct, n = class_table(d)
    if ver != "e3":
        return {c: (CLASSES.get(c, ("Class%d" % c, None))[0], c, CLASSES.get(c, (None, "unidentified"))[1])
                for c in range(n)}

    def sigs(v, dd):
        S = load_syms(v, by_addr=True)
        cct, nn = class_table(dd)
        out = []
        for c in range(nn):
            r = cct + c * CLASS_REC
            names = tuple(S.get(u32(dd, r + o) & ~1) if u32(dd, r + o) else None for o in (12, 16, 20))
            out.append((names, u16(dd, r + 0x18), u16(dd, r + 0x1A)))
        return out
    us = sigs("us", load("us"))
    mine = sigs(ver, d)
    out = {}
    for c, (names, psz, asz) in enumerate(mine):
        cands = [k for k, s in enumerate(us) if names[0] and s[0][0] == names[0]]
        if not cands:
            cands = [k for k, s in enumerate(us) if s[0] == names and s[1:] == (psz, asz) and any(names)]
        if len(cands) > 1:
            cands = [k for k in cands if us[k][1:] == (psz, asz)] or cands
        if len(cands) > 1:
            cands = [k for k in cands if us[k][0] == names] or cands
        if not cands and names[1]:
            cands = [k for k, s in enumerate(us) if s[0][1:] == names[1:] and s[1:] == (psz, asz)]
        if len(cands) == 1:
            k = cands[0]
            out[c] = (CLASSES.get(k, ("Class%d" % k, None))[0], k, "matched US class %d by callbacks" % k)
        elif cands:
            # same callbacks in several US classes: the prototype numbering is US minus 0-8, take the nearest
            k = min(cands, key=lambda k: (k < c, abs(k - c)))
            out[c] = (CLASSES.get(k, ("Class%d" % k, None))[0], k,
                      "ambiguous: US classes %s share the callbacks; nearest taken" % cands)
        elif c < 14 and c in CLASSES:
            out[c] = (CLASSES[c][0], c, "no callback match; classes below 14 are assumed to keep their US number")
        else:
            base = re.sub(r"\d*_Init\w*$", "", names[0] or "") or "Class%d" % c
            out[c] = (base if not base.startswith("0x") else "Class%d" % c, None, "prototype-only / from Init symbol")
    return out


# ---------------------------------------------------------------------------------------------- object list (type 5)

def object_type_table(ver, d):
    syms = load_syms(ver)
    S = load_syms(ver, by_addr=True)
    a = syms["gObjectTypeSizes"] - ROM_BASE
    types = []
    t = 0
    while u32(d, a + 16 * t) == t and t < 64:
        r = a + 16 * t
        cnt, bld = u32(d, r + 4) & ~1, u32(d, r + 8) & ~1
        fname = S.get(cnt) or S.get(bld) or ""
        group = next((g for p, g in GROUP_OF_PREFIX.items() if fname.startswith(p)), None)
        types.append({"type": t, "entry_size": d[r + 12], "point_size": d[r + 13], "group": group,
                      "count_fn": S.get(cnt, "0x%08X" % cnt) if cnt else None,
                      "build_fn": S.get(bld, "0x%08X" % bld) if bld else None,
                      "meaning": OBJECT_TYPES.get(t)})
        t += 1
    return types


def _polyline(x, y, pts):
    verts = [[x, y]]
    for p in pts:
        x += 2 * p["dx"]
        y += 2 * p["dy"]
        verts.append([x, y])
    return verts


def _normal_ok(p):
    """The stored normal is (dy, -dx) / |(dx, dy)| in 2.14 fixed point (0 for a zero-length step)."""
    dx, dy = p["dx"], p["dy"]
    ln = (dx * dx + dy * dy) ** 0.5
    if not ln:
        return p["nx"] == 0 and p["ny"] == 0
    return abs(p["nx"] - dy * 0x4000 / ln) < 64 and abs(p["ny"] + dx * 0x4000 / ln) < 64


def parse_objects(x, otypes, stats=None):
    """stats (dict) collects data checks: points whose normal is not the computed one, open polygons."""
    stats = stats if stats is not None else {}
    n = struct.unpack_from("<h", x, 0)[0]
    p = 2
    ents = []
    for k in range(n):
        t = u16(x, p)
        if t >= len(otypes) or not otypes[t]["entry_size"]:
            raise ValueError("entry %d: bad object type %d at +0x%X" % (k, t, p))
        ents.append((p, t))
        p += otypes[t]["entry_size"]
    q = (p + 3) & ~3
    out = []
    for k, (p, t) in enumerate(ents):
        ot = otypes[t]
        es, ps = ot["entry_size"], ot["point_size"]
        e = x[p:p + es]
        npts = struct.unpack_from("<h", e, 6)[0]
        rec = {"index": k, "type": t, "group": ot["group"], "meaning": OBJECT_TYPES.get(t),
               "x": s16(u16(e, 2)), "y": s16(u16(e, 4)), "points": npts}
        g = ot["group"]
        pts_raw = [x[q + i * ps:q + (i + 1) * ps] for i in range(max(npts, 0))]
        q += max(npts, 0) * ps
        pts = []
        for pr in pts_raw:
            pt = {"dx": struct.unpack_from("<b", pr, 0)[0], "dy": struct.unpack_from("<b", pr, 1)[0]}
            if ps == 6:
                pt["nx"], pt["ny"] = struct.unpack_from("<hh", pr, 2)
            elif ps == 8:
                pt["dz"] = struct.unpack_from("<b", pr, 2)[0]
                pt["pad"] = pr[3]
                pt["nx"], pt["ny"] = struct.unpack_from("<hh", pr, 4)
            elif ps > 2:
                pt["extra"] = pr[2:].hex()
            if "nx" in pt:
                stats["normals"] = stats.get("normals", 0) + 1
                if not _normal_ok(pt):
                    stats["normal_mismatches"] = stats.get("normal_mismatches", 0) + 1
            pts.append(pt)
        if g in ("terrain", "group4_segments") and es == 10:
            fl = u16(e, 8)
            rec["flags"] = "0x%04X" % fl
            rec["edge_mask"] = "0x%02X" % (fl & 0xFF)
            rec["edge_mask_meaning"] = _dir_names(fl & 0xFF)
            rec["flag_bits"] = _bits(fl & 0xFF00, TERRAIN_BITS)
            if fl & 0xD300:
                rec["flag_bits"].append("unknown bits 0x%04X" % (fl & 0xD300))
        elif g == "zone" and es == 18:
            rec["bounds"] = [s16(u16(e, o)) for o in (8, 10, 12, 14)]
            rec["id"] = u16(e, 16)
            rec["zone_type"] = t
            if t == 0xA:
                rec["camera_bits"] = _bits(rec["id"], CAMERA_ZONE_BITS)
                if rec["id"] & ~0xFF:
                    rec["camera_bits"].append("unknown bits 0x%X" % (rec["id"] & ~0xFF))
            elif t == 5:
                rec["id"] = s16(rec["id"])
                rec["id_meaning"] = "24-px rope grid offset (rope at x with (x - id - 11) mod 24 <= 4)"
        elif g == "wall" and es == 24:
            fl = u16(e, 8)
            rec["flags"] = "0x%04X" % fl
            rec["edge_mask"] = "0x%02X" % (fl & 0xFF)
            rec["flag_bits"] = _bits(fl & 0xFF00, {**WALL_BITS, **TERRAIN_BITS})
            if t != 0x10:
                rec["flag_bits"].append(WALL_BITS[0x100])
            rec["bounds"] = [s16(u16(e, o)) for o in (10, 12, 14, 16)]
            h12, h14, h16 = (s16(u16(e, o)) for o in (18, 20, 22))
            # WallList_Build: record +0x20 z0 = -h12, +0x24 = z0 + 2*h14 (highest point of a sloped top; equal to z0
            # = flat top), +0x28 = z0 - 2*h16 (bottom); edge heights run z0 + 2*sum(dz). z grows upwards (altitude).
            rec["height"] = {"raw_12_14_16": [h12, h14, h16], "top_z": -h12, "top_max_z": -h12 + 2 * h14,
                             "bottom_z": -h12 - 2 * h16}
            z = -h12
            vz = [z]
            for pt in pts:
                z += 2 * pt["dz"]
                vz.append(z)
            rec["vertex_z"] = vz
        elif es > 8:
            rec["extra_hex"] = e[8:].hex()
        rec["vertices"] = _polyline(rec["x"], rec["y"], pts)
        if rec["vertices"][0] != rec["vertices"][-1]:
            stats["open_polygons"] = stats.get("open_polygons", 0) + 1
        rec["point_data"] = pts
        out.append(rec)
    return out, len(x) - q


# ---------------------------------------------------------------------------------------------- map data (type 7)

def map_type_table(ver, d):
    syms = load_syms(ver)
    a = syms["gMapDataTypeInfo"] - ROM_BASE
    sizes = {}
    t = 0
    while s16(u16(d, a + 8 * t)) == t and t < 32:
        sizes[t] = {"links_field": s16(u16(d, a + 8 * t + 2)), "entry_size": s16(u16(d, a + 8 * t + 4))}
        t += 1
    return sizes


def parse_mapdata(x, mtypes):
    n = s16(u16(x, 0))
    p = 2
    out = []
    per_type = {}
    for k in range(n):
        t = s16(u16(x, p))
        if t not in mtypes:
            raise ValueError("entry %d: bad map-data type %d" % (k, t))
        size = mtypes[t]["entry_size"]
        e = x[p:p + size]
        rec = {"index": k, "type": t, "index_in_type": per_type.get(t, 0)}
        per_type[t] = per_type.get(t, 0) + 1
        vals = [s16(u16(e, o)) for o in range(2, size, 2)]
        if size >= 8:
            rec.update(x=vals[0], y=vals[1], id=vals[2], links=vals[3:])
        elif t == 3 and len(vals) == 1:
            rec["x"] = vals[0]
        else:
            rec["values"] = vals
        out.append(rec)
        p += size
    # links are indices within the same type (MapData_GetLink: type's first entry + link * entry size)
    first = {}
    for r in out:
        first.setdefault(r["type"], r["index"])
    for r in out:
        if "links" in r:
            r["link_entries"] = [first[r["type"]] + li if 0 <= li < per_type[r["type"]] else None
                                 for li in r["links"] if li != -1]
    return out


# ---------------------------------------------------------------------------------------------- code helpers

def _thumb_ldr_lit(d, addr):
    """Value loaded by `ldr rX, [pc, #imm]` at addr, else None."""
    h = u16(d, addr - ROM_BASE)
    if h & 0xF800 != 0x4800:
        return None, None
    lit = ((addr + 4) & ~3) + (h & 0xFF) * 4
    return (h >> 8) & 7, u32(d, lit - ROM_BASE)


def _switch_cases(d, func, max_scan=0x40):
    """Thumb switch at the start of func: returns (bias, [case code address]) for
    `subs r0, rX, #bias; cmp r0, #max; bls/bhi; lsls; ldr r1, =table; ...; mov pc, r0`."""
    bias, ncase, table = 0, None, None
    for a in range(func, func + max_scan, 2):
        h = u16(d, a - ROM_BASE)
        if h & 0xFE00 == 0x1E00:            # subs rd, rn, #imm3
            bias = (h >> 6) & 7
        elif h & 0xF800 == 0x3800 and ncase is None:   # subs rd, #imm8
            bias = h & 0xFF
        elif h & 0xF800 == 0x2800 and ncase is None:   # cmp rn, #imm8
            ncase = (h & 0xFF) + 1
        elif h & 0xF800 == 0x4800 and table is None and ncase is not None:
            _, table = _thumb_ldr_lit(d, a)
        elif h == 0x4687:                   # mov pc, r0
            break
    if table is None or ncase is None:
        raise ValueError("no switch table found at 0x%08X" % func)
    return bias, [u32(d, table - ROM_BASE + 4 * k) for k in range(ncase)]


def banana_layouts(ver, d):
    """room -> layout dict, plus {address: layout} of every layout reached."""
    syms = load_syms(ver)
    f = syms["Bananas_InitForRoom"]
    bias, cases = _switch_cases(d, f)
    per_room, layouts = {}, {}
    for k, ca in enumerate(cases):
        ptr = None
        for a in range(ca & ~1, (ca & ~1) + 8, 2):
            reg, v = _thumb_ldr_lit(d, a)
            if reg is None:          # `movs r0, #0` (no layout) or anything else: stop
                break
            if reg == 0:
                ptr = v
                break
        room = k + bias
        if not ptr:
            continue
        if ptr not in layouts:
            o = ptr - ROM_BASE
            ncell, total = u16(d, o), u16(d, o + 2)
            cells = []
            for c in range(ncell):
                cp = u32(d, o + 4 + 4 * c) - ROM_BASE
                x0, x1, y0, y1, n = struct.unpack_from("<5h", d, cp)
                items = []
                for i in range(n):
                    dx, dy, w = struct.unpack_from("<BBH", d, cp + 10 + 4 * i)
                    items.append({"x": x0 + dx, "y": y0 + dy, "index": w >> 1, "flag": w & 1})
                cells.append({"rom_address": "0x%08X" % (cp + ROM_BASE), "box": [x0, x1, y0, y1],
                              "bananas": items})
            layouts[ptr] = {"rom_address": "0x%08X" % ptr, "cells": ncell, "banana_total": total,
                            "banana_count": sum(len(c["bananas"]) for c in cells), "cell_list": cells}
        per_room[room] = ptr
    return per_room, layouts, {"function": "Bananas_InitForRoom", "address": "0x%08X" % f, "cases": len(cases),
                               "case_bias": bias}


def world_map_nodes(ver, d):
    """area -> list of 0x20-byte node records."""
    syms = load_syms(ver)
    f = syms["WorldMapNode_Find"]
    _, cases = _switch_cases(d, f)
    areas = []
    for k, ca in enumerate(cases):
        tab = None
        for a in range(ca & ~1, (ca & ~1) + 8, 2):
            reg, v = _thumb_ldr_lit(d, a)
            if reg is not None:
                tab = v
                break
        nodes = []
        if tab:
            o = tab - ROM_BASE
            while len(nodes) < 200:
                f8 = struct.unpack_from("<7iI", d, o)
                if f8[0] == -1:
                    break
                ul = []
                if f8[7] and ROM_BASE <= f8[7] < ROM_BASE + len(d):
                    for j in range(4):
                        v = struct.unpack_from("<i", d, f8[7] - ROM_BASE + 4 * j)[0]
                        if v == -1:
                            break
                        ul.append(v)
                nodes.append({"id": f8[0], "up": f8[1], "right": f8[2], "down": f8[3], "left": f8[4],
                              "room": f8[5], "auto_walk_node": f8[6], "unlocks": ul,
                              "rom_address": "0x%08X" % (o + ROM_BASE)})
                o += 0x20
        areas.append({"area": k, "table": "0x%08X" % tab if tab else None, "nodes": nodes})
    return areas


# ---------------------------------------------------------------------------------------------- overlays

OVERLAY_LEGEND = ("composite background with: terrain white (0xA9 floor-class green, 0x56 ceiling-class blue, "
                  "hazard 0x400 red, back plane 0x2000 grey), camera polygons cyan, walls magenta "
                  "(disabled-at-start pink), zones coloured by type with 'type/id' labels, map data: yellow dots "
                  "and link lines, labelled 'type:id'")
_ZONE_COL = {3: (255, 160, 0), 4: (255, 0, 0), 5: (255, 0, 200), 6: (200, 0, 255), 7: (255, 255, 0), 8: (0, 160, 255),
             9: (0, 255, 160), 0xA: (0, 200, 0), 0xB: (0, 120, 0), 0xE: (255, 128, 64), 0x12: (0, 255, 255),
             0x13: (64, 128, 255), 0x17: (255, 200, 128), 0x19: (255, 64, 64)}


def _composite_png(bg_dir, room_id):
    try:
        names = [n for n in os.listdir(bg_dir) if n.startswith("%03d_" % room_id) and n.endswith(".png")
                 and not re.search(r"_L\d\.png$", n)]
    except OSError:
        return None
    return os.path.join(bg_dir, min(names, key=len)) if names else None


def draw_overlay(room, bg_dir, path):
    """Draw the room's object list and map data on its composite; returns True when a PNG was written."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return False
    src = _composite_png(bg_dir, room["room"])
    if not src:
        return False
    img = Image.open(src).convert("RGB")
    dr = ImageDraw.Draw(img)
    for o in room.get("objects", {}).get("entries", []):
        v = [tuple(p) for p in o["vertices"]]
        g = o["group"]
        if g == "zone":
            col = _ZONE_COL.get(o["type"], (255, 255, 255))
            dr.line(v, fill=col, width=1)
            dr.text((o["bounds"][0] + 2, o["bounds"][1] + 1), "%d/%d" % (o["type"], o["id"]), fill=col)
        elif g == "wall":
            dr.line(v, fill=(255, 160, 220) if int(o["flags"], 16) & 0x200 else (255, 0, 255), width=2)
            dr.text(v[0], "W%X" % o["type"], fill=(255, 0, 255))
        elif g == "camera_lines":
            dr.line(v, fill=(0, 255, 255), width=1)
        else:
            fl = int(o.get("flags", "0xFF"), 16)
            col = ((255, 0, 0) if fl & 0x400 else (160, 160, 160) if fl & 0x2000 else
                   (0, 255, 0) if fl & 0xFF == 0xA9 else (64, 128, 255) if fl & 0xFF == 0x56 else (255, 255, 255))
            dr.line(v, fill=col, width=2)
    md = room.get("map_data", {}).get("entries", [])
    for e in md:
        for li in e.get("link_entries", []):
            if li is not None and "y" in md[li]:
                dr.line([(e["x"], e["y"]), (md[li]["x"], md[li]["y"])], fill=(255, 255, 0), width=1)
    for e in md:
        if "y" in e:
            dr.ellipse([e["x"] - 3, e["y"] - 3, e["x"] + 3, e["y"] + 3], outline=(255, 255, 0))
            dr.text((e["x"] + 4, e["y"] - 4), "%d:%d" % (e["type"], e["id"]), fill=(255, 255, 0))
        elif "x" in e:
            dr.line([(e["x"], 0), (e["x"], img.height)], fill=(255, 255, 0), width=1)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)
    return True


# ---------------------------------------------------------------------------------------------- records

def parse_record(d, r):
    f = {}
    f["index"] = u32(d, r)
    f["name"] = cstr(d, u32(d, r + 4) - ROM_BASE)
    f["bg_palette"] = u16(d, r + 8)
    f["object_list"] = u16(d, r + 0xA)
    f["actor_list"] = u16(d, r + 0xC)
    f["map_data"] = u16(d, r + 0xE)
    f["bg_stream_mode"] = d[r + 0x10]          # read as a byte (LoadBackground); bytes +0x11..+0x13 are 0
    f["flags"] = u32(d, r + 0x14)
    f["unused_18"] = s32(u32(d, r + 0x18))
    f["level_number"] = s32(u32(d, r + 0x1C))
    f["parent_room"] = s32(u32(d, r + 0x20))
    f["unused_24"] = s32(u32(d, r + 0x24))
    f["dk_coin_id"] = s32(u32(d, r + 0x28))
    f["bonus_coin_id"] = s32(u32(d, r + 0x2C))
    f["name_text"] = s32(u32(d, r + 0x30))
    f["name_line"] = s32(u32(d, r + 0x34))
    f["music"] = s32(u32(d, r + 0x38))
    f["sprite_priority"] = s32(u32(d, r + 0x3C))
    f["bonus_type"] = u32(d, r + 0x40)
    f["bonus_time"] = u32(d, r + 0x44)
    f["bonus_target"] = u32(d, r + 0x48)
    layers = []
    for n, L in enumerate((0x4C, 0x60, 0x74, 0x88)):
        fid, cid, mid, w6 = (u16(d, r + L + k) for k in (0, 2, 4, 6))
        layers.append({"layer": n, "used": fid != 0xFFFF, "fours": fid, "chars": cid, "map": mid,
                       "flags": "0x%04X" % w6, "priority": d[r + L + 8], "scroll_ratio": u16(d, r + L + 0xA),
                       "scroll_x": s32(u32(d, r + L + 0xC)), "scroll_y": s32(u32(d, r + L + 0x10))})
    f["layers"] = layers
    return f


def room_kind(f):
    fl = f["flags"]
    if fl & 0x10:
        return "world_map"
    if fl & 0x1:
        return "bonus_room"
    if fl & 0x2:
        return "boss"
    if fl & 0x4:
        return "exit_room" if f["name"].startswith("Exit") else "level"
    if fl & 0x1000:
        return "cave"
    if fl & 0x200:
        return "hut"
    if fl & 0x8000:
        return "end_sequence"
    if fl & 0x80000:
        return "credits"
    if fl & 0x100000:
        return "hero_page"
    if f["object_list"] == 0xFFFF and f["actor_list"] == 0xFFFF:
        return "screen"
    return "other"


def _line(strings, tid, line):
    try:
        return strings[tid][1].split("\n")[line]
    except Exception:
        return None


def extract(ver, outdir, log=print):
    os.makedirs(outdir, exist_ok=True)
    d = load(ver)
    ar = Archive(d)
    start, end = find_table(d)
    nrec = (end - start) // REC_SIZE
    errors = []

    def err(msg):
        errors.append(msg)
        log("  " + msg)
    try:
        strings = textmod.bank_strings(d, ar.types[8][0])
    except Exception as e:
        strings = {}
        err("text bank 0: %s" % e)
    # official song names: the bank-0 string with one line per song (Music Player list; retail only)
    song_names = None
    try:
        from songs import find_songs
        nsongs = find_songs(d)[1]
        for i in sorted(strings):
            if strings[i][1] and strings[i][1].count("\n") == nsongs - 1:
                song_names = strings[i][1].split("\n")
                break
    except Exception as e:
        err("song names: %s" % e)
    otypes, mtypes, cnames, alists = [], {}, {}, []
    for what, fn in (("object types", lambda: object_type_table(ver, d)), ("map-data types", lambda: map_type_table(ver, d)),
                     ("class names", lambda: class_names(ver, d)), ("actor lists", lambda: actor_lists(ver)[3])):
        try:
            val = fn()
        except Exception as e:
            err("%s: %s" % (what, e))
            continue
        if what == "object types":
            otypes = val
        elif what == "map-data types":
            mtypes = val
        elif what == "class names":
            cnames = val
        else:
            alists = val
    try:
        banana_room, banana_lay, banana_info = banana_layouts(ver, d)
    except Exception as e:
        banana_room, banana_lay, banana_info = {}, {}, {"error": str(e)}
        err("banana layouts: %s" % e)
    try:
        areas = world_map_nodes(ver, d)
    except Exception as e:
        areas = []
        err("world-map nodes: %s" % e)
    recs = [parse_record(d, start + i * REC_SIZE) for i in range(nrec)]
    # world-map area -> room: maps carry map number +0x0E; the main map (lowest number) is area 9 (gs+0xE4 = 9)
    maps = sorted((f["map_data"], i) for i, f in enumerate(recs) if f["flags"] & 0x10 and f["map_data"] != 0xFFFF)
    area_room = {}
    if maps:
        area_room[len(maps) - 1] = maps[0][1]
        for k, (_, i) in enumerate(maps[1:]):
            area_room[k] = i
    for a in areas:
        a["room"] = area_room.get(a["area"])
        if a["room"] is not None:
            a["room_name"] = recs[a["room"]]["name"]
    entered_from = {}
    for a in areas:
        for nd in a["nodes"]:
            if nd["room"] >= 0:
                entered_from.setdefault(nd["room"], []).append({"map_room": a.get("room"), "area": a["area"],
                                                                "node": nd["id"]})
    us_of = (lambda c: cnames.get(c, (None, None))[1]) if ver == "e3" else (lambda c: c)
    # rooms entered through placements: bonus barrels (class 16 +8) and exit-room warps (class 48 +8)
    entered_by = {}
    for i in range(nrec):
        ents = alists[i][2] if i < len(alists) and alists[i][2] else []
        for cls, _fl, raw in ents:
            if us_of(cls) in (16, 48) and len(raw) >= 10:
                t = s16(u16(raw, 8))
                if 0 <= t < nrec:
                    entered_by.setdefault(t, [])
                    if i not in entered_by[t]:
                        entered_by[t].append(i)

    def is_level(k):
        return bool(recs[k]["flags"] & 0x4) and recs[k]["level_number"] >= 0 and not recs[k]["flags"] & 0x1

    def owner_level(k):
        """Level room a bonus / Exit room belongs to. Bonus rooms: record +0x20 when that is a real level (BR3
        Stampede Sprint has its own index there). Exit rooms carry the map room at +0x20 like levels (Exit Fish
        Food Frenzy has 1 = Trev's Test Level), so they use the room whose class-48 placement enters them."""
        p = recs[k]["parent_room"]
        if recs[k]["flags"] & 0x1 and 0 <= p < nrec and p != k and is_level(p):
            return p, "parent_room (+0x20)"
        src = [r for r in entered_by.get(k, []) if is_level(r)]
        if src:
            how = "bonus barrel" if recs[k]["flags"] & 0x1 else "exit-room warp (class 48)"
            return src[0], "room whose %s enters it (+0x20 = %d)" % (how, p)
        return None, None
    overview = []
    nfiles = 0
    counts = {"objects": 0, "actors": 0, "map_entries": 0, "rooms_with_bananas": 0}
    checks = {"normals": 0, "normal_mismatches": 0, "open_polygons": 0}
    # overlays need the composites of the backgrounds module (<root>/<ver>/backgrounds/rooms/NNN_name.png)
    bg_dir = os.path.join(os.path.dirname(os.path.abspath(outdir)), "backgrounds", "rooms")
    ov_dir = os.path.join(outdir, "overlays")
    noverlays = 0
    for i, f in enumerate(recs):
        try:
            kind = room_kind(f)
            fl = f["flags"]
            # world: levels carry their map room (0x99 + world) at +0x20; bonus rooms carry their level room there
            world = None
            parent = None
            parent_src = None
            if fl & 0x1 or kind == "exit_room":
                parent, parent_src = owner_level(i)
            if 0x99 <= f["parent_room"] < 0x99 + 16:
                world = f["parent_room"] - 0x99
            elif parent is not None:
                g = recs[parent]["parent_room"]
                world = g - 0x99 if 0x99 <= g < 0x99 + 16 else None
            elif kind == "world_map":
                world = f["name_line"] - 1 if f["name_line"] > 0 else None
            room = {"version": ver, "room": i, "rom_address": "0x%08X" % (ROM_BASE + start + i * REC_SIZE),
                    "name": f["name"], "kind": kind,
                    "display_name": _line(strings, f["name_text"], f["name_line"])
                    if f["name_text"] >= 0 and kind in NAMED_KINDS else None,
                    "world": world, "world_name": _line(strings, 0, world + 1) if world is not None else None,
                    "record": f,
                    "flag_names": [v for b, v in RECORD_FLAGS.items() if fl & b],
                    "music_name": song_names[f["music"]] if song_names and 0 <= f["music"] < len(song_names)
                    else None}
            if fl & 0x1 and parent is not None:
                pf = recs[parent]
                room["display_name"] = _line(strings, pf["name_text"], pf["name_line"])
                room["display_name_note"] = "name of the level room (%s); bonus rooms carry no own name line" \
                    % parent_src
            if parent is not None:
                room["level_room"] = {"room": parent, "name": recs[parent]["name"], "source": parent_src}
            if fl & 0x1:
                room["bonus"] = {"type": f["bonus_type"], "type_name": BONUS_TYPES.get(f["bonus_type"]),
                                 "time_limit_s": f["bonus_time"], "target": f["bonus_target"],
                                 "intro_room": BONUS_INTRO_ROOMS.get(f["bonus_type"])}
            # object list
            if f["object_list"] != 0xFFFF:
                try:
                    objs, trailing = parse_objects(ar.load(5, f["object_list"]), otypes, checks)
                    groups = {}
                    for o in objs:
                        groups[o["group"]] = groups.get(o["group"], 0) + 1
                    room["objects"] = {"archive_entry": f["object_list"], "count": len(objs), "by_group": groups,
                                       "unparsed_trailing_bytes": trailing, "entries": objs}
                    counts["objects"] += len(objs)
                except Exception as e:
                    room["objects"] = {"archive_entry": f["object_list"], "error": str(e)}
                    err("room %d object list %d: %s" % (i, f["object_list"], e))
            # actor placements
            ents = alists[i][2] if i < len(alists) else None
            if f["actor_list"] != 0xFFFF:
                if ents is None:
                    room["actors"] = {"archive_entry": f["actor_list"], "error": "no list / parse error"}
                    err("room %d actor list %d: parse error" % (i, f["actor_list"]))
                else:
                    al = []
                    for k, (cls, flags, raw) in enumerate(ents):
                        nm, usc, src = cnames.get(cls, ("Class%d" % cls, None, None))
                        extra = raw[8:]
                        a = {"index": k, "class": cls, "class_name": nm, "flags": "0x%04X" % flags,
                             "box_shape": flags >> 11, "x": s16(u16(raw, 4)), "y": s16(u16(raw, 6)),
                             "extra_hex": extra.hex(),
                             "extra_s16": [s16(u16(extra, o)) for o in range(0, len(extra) - 1, 2)]}
                        if ver == "e3":
                            a["us_class"] = usc
                            a["class_match"] = src
                        al.append(a)
                    room["actors"] = {"archive_entry": f["actor_list"], "count": len(al), "entries": al}
                    counts["actors"] += len(al)
            # map data
            if f["map_data"] != 0xFFFF:
                try:
                    md = parse_mapdata(ar.load(7, f["map_data"]), mtypes)
                    room["map_data"] = {"archive_entry": f["map_data"], "count": len(md), "entries": md}
                    counts["map_entries"] += len(md)
                except Exception as e:
                    room["map_data"] = {"archive_entry": f["map_data"], "error": str(e)}
                    err("room %d map data %d: %s" % (i, f["map_data"], e))
            # bananas
            if i in banana_room:
                lay = banana_lay[banana_room[i]]
                room["banana_layout"] = dict(lay)
                counts["rooms_with_bananas"] += 1
            # world-map nodes of this map room
            for a in areas:
                if a.get("room") == i:
                    room["world_map_nodes"] = {"area": a["area"], "table": a["table"], "nodes": a["nodes"]}
            # exits / connections
            ex = {}
            if parent is not None:
                ex["parent_room"] = {"room": parent, "name": recs[parent]["name"]}
            if i in entered_from:
                ex["entered_from_map_nodes"] = entered_from[i]
            if i in entered_by:
                ex["entered_from_placements"] = [{"room": r, "name": recs[r]["name"]} for r in entered_by[i]]
            trans = []
            for a in room.get("actors", {}).get("entries", []):
                uc = us_of(a["class"])
                if uc in EXIT_CLASSES:
                    t = {"class": a["class"], "what": EXIT_CLASSES[uc], "x": a["x"], "y": a["y"]}
                    if a["extra_s16"]:
                        t["param_08"] = a["extra_s16"][0]
                        for off, nm in PLACEMENT_FIELDS.get(uc, {}).items():
                            k = (off - 8) // 2
                            if k < len(a["extra_s16"]):
                                t[nm] = a["extra_s16"][k]
                        if uc == 3 and "marker_id" in t:
                            t["facing_flipped"] = not (int(a["flags"], 16) & 1)
                        if uc in (16, 48) and 0 <= t["param_08"] < nrec:
                            t["target_room"] = {"room": t["param_08"], "name": recs[t["param_08"]]["name"]}
                    trans.append(t)
            if trans:
                ex["placements"] = trans
            if kind == "world_map" and "world_map_nodes" in room:
                ex["node_rooms"] = [{"node": n["id"], "room": n["room"], "name": recs[n["room"]]["name"]}
                                    for n in room["world_map_nodes"]["nodes"] if 0 <= n["room"] < nrec]
            room["exits"] = ex
            fn = "room_%03d_%s.json" % (i, _safe(f["name"]))
            _write_json(os.path.join(outdir, fn), room)
            nfiles += 1
            if room.get("objects", {}).get("entries") or room.get("map_data", {}).get("entries"):
                try:
                    if draw_overlay(room, bg_dir, os.path.join(ov_dir, fn[:-5] + ".png")):
                        noverlays += 1
                except Exception as e:  # noqa: BLE001
                    err("room %d overlay: %s" % (i, e))
            overview.append({"room": i, "name": f["name"], "display_name": room["display_name"], "kind": kind,
                             "world": world, "world_name": room["world_name"], "music": f["music"],
                             "music_name": room["music_name"], "flags": "0x%X" % fl,
                             "object_list": f["object_list"], "actor_list": f["actor_list"],
                             "map_data": f["map_data"], "actors": room.get("actors", {}).get("count"),
                             "objects": room.get("objects", {}).get("count"),
                             "bananas": room.get("banana_layout", {}).get("banana_count"), "file": fn})
        except Exception as e:
            err("room %d: %s" % (i, e))
    _write_json(os.path.join(outdir, "levels.json"), {"version": ver, "count": nrec,
                                                      "table": "0x%08X" % (ROM_BASE + start), "rooms": overview})
    _write_json(os.path.join(outdir, "banana_layouts.json"),
                {"version": ver, "source": banana_info,
                 "rooms": {str(r): {"room_name": recs[r]["name"] if r < nrec else None, "layout": "0x%08X" % p}
                           for r, p in sorted(banana_room.items())},
                 "layouts": {("0x%08X" % p): v for p, v in sorted(banana_lay.items())}})
    _write_json(os.path.join(outdir, "world_map_nodes.json"),
                {"version": ver, "record": "0x20 bytes {id, up, right, down, left, room (-1 none), auto-walk node, "
                                           "unlock list ptr (up to 4 node ids)}; area 0-8 = lettered worlds, 9 = main",
                 "areas": areas})
    _write_json(os.path.join(outdir, "object_types.json"),
                {"version": ver, "object_types": otypes, "groups": GROUP_NOTES, "zone_types": ZONE_TYPES,
                 "camera_zone_id_bits": {"0x%02X" % b: v for b, v in CAMERA_ZONE_BITS.items()},
                 "edge_direction_classes": {"0x%02X" % b: v for b, v in DIR_CLASSES.items()},
                 "edge_masks": {"0x%02X" % b: v for b, v in DIR_MASKS.items()},
                 "terrain_flag_bits": {"0x%04X" % b: v for b, v in TERRAIN_BITS.items()},
                 "wall_flag_bits": {"0x%04X" % b: v for b, v in WALL_BITS.items()}, "wall_types": WALL_TYPES,
                 "map_data_types": {t: dict(v, meaning=MAP_DATA_TYPES.get(t)) for t, v in mtypes.items()},
                 "placement_flags": PLACEMENT_FLAGS,
                 "record_fields": RECORD_FIELDS, "record_flags": {"0x%X" % b: v for b, v in RECORD_FLAGS.items()},
                 "bonus_types": BONUS_TYPES,
                 "placement_fields": {str(c): {"0x%X" % o: n for o, n in v.items()}
                                      for c, v in PLACEMENT_FIELDS.items()}})
    _write_json(os.path.join(outdir, "index.json"),
                {"version": ver, "kind": KIND,
                 "files": {"levels.json": "overview: room id, name, world, kind, music, list ids",
                           "room_<id>_<name>.json": "one per level-table record: record fields, objects (type 5), "
                                                    "actors (type 6), map data (type 7), banana layout, world-map "
                                                    "nodes, exits",
                           "banana_layouts.json": "every layout reached from Bananas_InitForRoom, by room",
                           "world_map_nodes.json": "WorldMapNode_Find tables per area",
                           "object_types.json": "gObjectTypeSizes / gMapDataTypeInfo decoded, zone meanings, "
                                                "level-record field / flag / bonus-type names",
                           "overlays/room_<id>_<name>.png": OVERLAY_LEGEND},
                 "rooms": nrec, "counts": counts, "overlays": noverlays, "errors": errors,
                 "data_checks": dict(checks, note="normal = (dy, -dx)/len in 2.14 for every terrain, camera-line "
                                                  "and wall point; every polygon closed"),
                 "coordinates": "pixels; object-list points are s8 steps of 2 px; 'vertices' are absolute"})
    log("%s levels: %d rooms, %d objects, %d actors, %d map entries, %d rooms with bananas, %d errors"
        % (ver, nrec, counts["objects"], counts["actors"], counts["map_entries"], counts["rooms_with_bananas"],
           len(errors)))
    if checks["normal_mismatches"] or checks["open_polygons"]:
        err("data checks: %r" % checks)
    return dict(rooms=nrec, files=nfiles + 5 + noverlays, errors=len(errors), overlays=noverlays, **counts)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ver")
    ap.add_argument("-o", "--outdir")
    a = ap.parse_args()
    out = a.outdir or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "extracted", a.ver, KIND)
    print(extract(a.ver, out))
