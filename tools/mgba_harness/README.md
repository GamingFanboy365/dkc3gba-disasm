# mGBA harness

Headless dynamic-analysis harness built on libmgba. Ubuntu: `apt-get install libmgba-dev`.

```bash
cc -O2 -o tools/mgba_harness/harness tools/mgba_harness/harness.c -lmgba
```

`harness <rom> [save]` reads commands on stdin: `run N [KEYS]`, `hold KEYS`, `shot FILE.ppm`, `regs`,
`peek ADDR N`, `poke8 ADDR VAL`, `setreg R VAL`, `step N`, `trace N`, `bp ADDR N`, `save FILE` / `load FILE`
(save states). See the header of `harness.c`. PCs are reported as the *executing* address (mGBA's r15 is the
prefetch address). It stops on invalid jumps, undefined instructions and fatal errors, and counts benign noise
(null-pointer BIOS reads/writes, unused I/O, DMA from BIOS) without printing it.

`play.py <name> "<cmd>; <cmd>; shot; ..."` is a wrapper that turns every `shot` into a PNG contact sheet.

Example: reproduce the prototype Poisonous Pipeline crash (see `docs/notes.md`).

1. New game: get to the name entry screen and save a state there (`run`/`START`/`A` presses, then `save name.state`).
2. `load name.state; hold START; bp 0x0800FCFC 30000000` stops in `LoadBackground` for the world map (r0 = 153).
3. `setreg 0 49; poke8 0x0300031C 49; poke8 0x0300031D 0; step 400000000` redirects the room load to
   Poisonous Pipeline. About 3.8M instructions later the game jumps to `0x0200D04C` (EWRAM) and hits an
   invalid opcode.

`spawn_actor.py <class> [room]` identifies an actor class on screen.
* It spawns a copy of a real placement entry next to the player.
* It then compares the result with a deterministic control run without the spawn.
* It needs a world-map save state, `us_map.state`.

`call ADDR [r0..r3]` runs a game function, `list HEAD NEXT N` walks a linked list (e.g. `list 0x03000344 0x60 28`
for the actors), `pokebytes ADDR HEX` writes memory, and `watch ADDR N` logs value changes per frame.
