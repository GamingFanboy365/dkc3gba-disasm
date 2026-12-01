/*
 * Headless mGBA harness for dynamic analysis (needs libmgba-dev).
 *
 *   cc -O2 -o harness harness.c -lmgba
 *   ./harness <rom.gba> [save.sav] < script.txt
 *
 * Script commands (one per line, '#' = comment):
 *   run N [KEYS...]    run N frames holding KEYS (A B SELECT START RIGHT LEFT UP DOWN R L)
 *   shot FILE          write the current frame as PPM
 *   regs               print r0-r15 and CPSR
 *   peek ADDR N        hex-dump N bytes of the bus at ADDR
 *   poke8 ADDR VAL     write a byte to the bus (RAM/IO)
 *   step N             single-step up to N instructions, keeping the last 128 PCs;
 *                      stops on a logged error or a PC outside ROM/IWRAM/EWRAM/BIOS
 *   trace N            like step, but print every PC
 *   bp ADDR N          single-step up to N instructions until PC == ADDR
 *   call ADDR [r0..r3]  run a Thumb function and return (do a bp first so the CPU is in game code)
 *   pokebytes ADDR HEX  write bytes
 *   list HEAD NEXT N    walk a linked list from *HEAD via +NEXT, dumping N bytes per node
 *   watch ADDR N [KEYS] run N frames holding KEYS, print the u32 at ADDR whenever it changes
 *   hold [KEYS...]     hold keys for following step/bp/trace commands (run releases them)
 *   setreg R VAL       set register rR
 *   save FILE / load FILE   save state / load state
 *
 * Every frame/step, mGBA's ERROR/WARN/FATAL log lines are echoed with the frame number;
 * "run" stops early on the first one (game error, invalid jump, etc.).
 */
#include <mgba/core/core.h>
#include <mgba/core/log.h>
#include <mgba/core/serialize.h>
#include <mgba/internal/arm/arm.h>
#include <mgba/internal/arm/isa-inlines.h>
#include <mgba-util/vfs.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static struct mCore* core;
static uint32_t cur_pc(void);
static color_t* video;
static unsigned vw, vh;
static long frame = 0;
static int errflag = 0;

static void logger(struct mLogger* l, int cat, enum mLogLevel level, const char* fmt, va_list args) {
	(void) l;
	if (!(level & (mLOG_FATAL | mLOG_ERROR | mLOG_WARN | mLOG_GAME_ERROR))) {
		return;
	}
	struct ARMCore* cpu = core ? core->cpu : NULL;
	char msg[400];
	vsnprintf(msg, sizeof(msg), fmt, args);
	/* benign on hardware: null-pointer reads/writes of the BIOS area, unused I/O registers */
	static long quiet = 0;
	if (strstr(msg, "Bad BIOS Load") || strstr(msg, "unused I/O") || strstr(msg, "Bad memory Store") || strstr(msg, "Invalid DMA")) {
		if (++quiet == 1) {
			printf("[log frame %ld] %s (further BIOS/unused-I/O reads counted silently)\n", frame, msg);
		}
		return;
	}
	static char last[400];
	static int repeats = 0;
	if (!strcmp(msg, last)) {
		if (++repeats == 3) {
			printf("[log] (repeating message suppressed)\n");
		}
		if (repeats >= 3) {
			goto flag;
		}
	} else {
		repeats = 0;
		strcpy(last, msg);
	}
	printf("[log frame %ld %s pc=%08X] %s\n", frame, mLogCategoryName(cat), cpu ? (unsigned) cur_pc() : 0, msg);
flag:
	/* stop only on real faults; "unused I/O register" style game errors are just logged */
	if ((level & (mLOG_FATAL | mLOG_ERROR)) || strstr(msg, "Jump") || strstr(msg, "jump") || strstr(msg, "ndefined")) {
		errflag = 1;
	}
}
static struct mLogger L = { .log = logger };

/* mGBA keeps r15 at the prefetch address: executing instruction + 4 (Thumb) / + 8 (ARM) */
static uint32_t cur_pc(void) {
	struct ARMCore* cpu = core->cpu;
	return cpu->gprs[15] - (cpu->cpsr.t ? 4 : 8);
}

static uint32_t keymask(char* s) {
	static const char* names[] = { "A", "B", "SELECT", "START", "RIGHT", "LEFT", "UP", "DOWN", "R", "L" };
	uint32_t k = 0;
	for (char* t = strtok(s, " \t\n"); t; t = strtok(NULL, " \t\n")) {
		for (int i = 0; i < 10; ++i) {
			if (!strcmp(t, names[i])) {
				k |= 1u << i;
			}
		}
	}
	return k;
}

static int pc_ok(uint32_t pc) {
	return pc < 0x4000 || (pc >= 0x02000000 && pc < 0x02040000) || (pc >= 0x03000000 && pc < 0x03008000) ||
	    (pc >= 0x08000000 && pc < 0x0A000000);
}

static void regs(void) {
	struct ARMCore* cpu = core->cpu;
	for (int i = 0; i < 16; ++i) {
		printf("r%-2d=%08X%s", i, (unsigned) cpu->gprs[i], (i % 4 == 3) ? "\n" : "  ");
	}
	printf("cpsr=%08X (%s mode)  executing pc=%08X\n", (unsigned) cpu->cpsr.packed, cpu->cpsr.t ? "thumb" : "arm",
	       (unsigned) cur_pc());
}

static void shot(const char* path) {
	FILE* f = fopen(path, "wb");
	fprintf(f, "P6 %u %u 255\n", vw, vh);
	for (unsigned i = 0; i < vw * vh; ++i) {
		color_t c = video[i];
		unsigned char px[3] = { c & 0xFF, (c >> 8) & 0xFF, (c >> 16) & 0xFF };
		fwrite(px, 1, 3, f);
	}
	fclose(f);
}

#define RING 128
static void step(long n, int print, long bp) {
	uint32_t ring[RING];
	long i;
	errflag = 0;
	for (i = 0; i < n; ++i) {
		struct ARMCore* cpu = core->cpu;
		uint32_t pc = cur_pc();
		ring[i % RING] = pc;
		if (print) {
			printf("%08X\n", pc);
		}
		if (bp >= 0 && (pc & ~1u) == ((uint32_t) bp & ~1u) && i > 0) {
			printf("breakpoint %08lX hit after %ld steps\n", bp, i);
			return;
		}
		core->step(core);
		if (errflag || !pc_ok(cur_pc())) {
			printf("stopped after %ld steps: %s pc=%08X\n", i + 1, errflag ? "logged error" : "bad pc",
			       (unsigned) cur_pc());
			break;
		}
	}
	if (bp >= 0 && i == n) {
		printf("breakpoint not hit in %ld steps\n", n);
		return;
	}
	if (!print) {
		long start = i - RING + 1 < 0 ? 0 : i - RING + 1;
		printf("last PCs:");
		for (long k = start; k <= i && k < n; ++k) {
			printf("%s%08X", (k - start) % 8 ? " " : "\n  ", ring[k % RING]);
		}
		printf("\n");
	}
}

int main(int argc, char** argv) {
	if (argc < 2) {
		fprintf(stderr, "usage: %s rom [sav] < script\n", argv[0]);
		return 1;
	}
	mLogSetDefaultLogger(&L);
	core = mCoreFind(argv[1]);
	if (!core || !core->init(core)) {
		fprintf(stderr, "cannot init core\n");
		return 1;
	}
	mCoreInitConfig(core, NULL);
	core->desiredVideoDimensions(core, &vw, &vh);
	video = calloc(vw * vh, BYTES_PER_PIXEL);
	core->setVideoBuffer(core, video, vw);
	if (!mCoreLoadFile(core, argv[1])) {
		fprintf(stderr, "cannot load rom\n");
		return 1;
	}
	if (argc > 2) {
		/* EEPROM is written during play: work on a writable copy */
		char tmp[512];
		snprintf(tmp, sizeof(tmp), "%s.harness", argv[2]);
		FILE* in = fopen(argv[2], "rb");
		FILE* out = fopen(tmp, "wb");
		int c;
		while (in && out && (c = fgetc(in)) != EOF) {
			fputc(c, out);
		}
		if (in) fclose(in);
		if (out) fclose(out);
		struct VFile* vf = VFileOpen(tmp, O_RDWR);
		if (!vf || !core->loadSave(core, vf)) {
			fprintf(stderr, "cannot load save\n");
		}
	}
	core->reset(core);

	char line[512];
	while (fgets(line, sizeof(line), stdin)) {
		char cmd[32] = "";
		long a = 0, b = 0;
		if (line[0] == '#' || sscanf(line, "%31s", cmd) != 1) {
			continue;
		}
		char* rest = line + strlen(cmd);
		if (!strcmp(cmd, "run")) {
			long n = strtol(rest, &rest, 0);
			core->setKeys(core, keymask(rest));
			errflag = 0;
			for (long i = 0; i < n; ++i) {
				core->runFrame(core);
				++frame;
				if (errflag) {
					printf("run stopped at frame %ld (error)\n", frame);
					regs();
					break;
				}
			}
			core->setKeys(core, 0);
		} else if (!strcmp(cmd, "shot")) {
			char path[400];
			sscanf(rest, "%399s", path);
			shot(path);
		} else if (!strcmp(cmd, "regs")) {
			regs();
		} else if (!strcmp(cmd, "peek")) {
			sscanf(rest, "%li %li", &a, &b);
			for (long i = 0; i < b; ++i) {
				printf("%s%02X", i % 16 ? " " : (i ? "\n" : ""), core->busRead8(core, a + i));
			}
			printf("\n");
		} else if (!strcmp(cmd, "poke8")) {
			sscanf(rest, "%li %li", &a, &b);
			core->busWrite8(core, a, b);
		} else if (!strcmp(cmd, "step") || !strcmp(cmd, "trace")) {
			sscanf(rest, "%li", &a);
			step(a, cmd[0] == 't', -1);
		} else if (!strcmp(cmd, "bp")) {
			sscanf(rest, "%li %li", &a, &b);
			step(b, 0, a);
		} else if (!strcmp(cmd, "watch")) {
			/* watch ADDR N [KEYS]: run N frames, print frame + value whenever the u32 at ADDR changes */
			char* p = rest;
			long addr = strtol(p, &p, 0);
			long n = strtol(p, &p, 0);
			core->setKeys(core, keymask(p));
			uint32_t last = core->busRead32(core, addr);
			printf("watch %08lX = %08X at frame %ld\n", addr, last, frame);
			for (long i = 0; i < n; ++i) {
				core->runFrame(core);
				++frame;
				uint32_t v = core->busRead32(core, addr);
				if (v != last) {
					printf("frame %ld: %08lX = %08X\n", frame, addr, v);
					last = v;
				}
			}
			core->setKeys(core, 0);
		} else if (!strcmp(cmd, "list")) {
			/* list HEADPTR NEXTOFF BYTES: walk a linked list starting at *HEADPTR, dump BYTES of each node */
			long head = 0, nxt = 0, nb = 32;
			sscanf(rest, "%li %li %li", &head, &nxt, &nb);
			uint32_t node = core->busRead32(core, head);
			for (int k = 0; node && k < 512; ++k) {
				printf("node %08X:", node);
				for (long i = 0; i < nb; ++i) {
					printf(" %02X", core->busRead8(core, node + i));
				}
				printf("\n");
				node = core->busRead32(core, node + nxt);
			}
		} else if (!strcmp(cmd, "pokebytes")) {
			/* pokebytes ADDR hexstring */
			char* p = rest;
			long addr = strtol(p, &p, 0);
			while (*p == ' ' || *p == '\t') ++p;
			for (int i = 0; p[0] && p[1] && p[0] != '\n'; p += 2, ++i) {
				char h[3] = { p[0], p[1], 0 };
				core->busWrite8(core, addr + i, strtol(h, NULL, 16));
			}
		} else if (!strcmp(cmd, "call")) {
			/* call ADDR [r0 r1 r2 r3]: run a Thumb function from the current (Thumb) context and return */
			struct ARMCore* cpu = core->cpu;
			long fn = 0, a[4] = { 0, 0, 0, 0 };
			sscanf(rest, "%li %li %li %li %li", &fn, &a[0], &a[1], &a[2], &a[3]);
			if (!cpu->cpsr.t) {
				printf("call: CPU not in Thumb mode, use a bp first\n");
				continue;
			}
			int32_t saved[16];
			memcpy(saved, cpu->gprs, sizeof(saved));
			uint32_t savedCpsr = cpu->cpsr.packed;
			uint32_t ret = cur_pc();
			for (int i = 0; i < 4; ++i) {
				cpu->gprs[i] = a[i];
			}
			cpu->gprs[ARM_LR] = ret | 1;
			cpu->gprs[ARM_PC] = fn & ~1;
			ThumbWritePC(cpu);
			long n;
			for (n = 0; n < 50000000; ++n) {
				core->step(core);
				/* right after a BX the prefetch PC is target+2, during normal flow target+4 */
				uint32_t r15 = cpu->gprs[ARM_PC];
				if ((r15 == ret + 2 || r15 == ret + 4) && cpu->gprs[ARM_SP] == saved[ARM_SP] && cpu->cpsr.t) {
					break;
				}
			}
			printf("call %08lX -> r0=%08X (%ld steps%s)\n", fn, (unsigned) cpu->gprs[0], n, n == 50000000 ? ", DID NOT RETURN" : "");
			memcpy(cpu->gprs, saved, sizeof(saved));
			cpu->cpsr.packed = savedCpsr;
			cpu->gprs[ARM_PC] = ret;
			ThumbWritePC(cpu);
		} else if (!strcmp(cmd, "hold")) {
			core->setKeys(core, keymask(rest));
		} else if (!strcmp(cmd, "setreg")) {
			sscanf(rest, "%li %li", &a, &b);
			((struct ARMCore*) core->cpu)->gprs[a] = b;
		} else if (!strcmp(cmd, "save") || !strcmp(cmd, "load")) {
			char path[400];
			sscanf(rest, "%399s", path);
			struct VFile* vf = VFileOpen(path, cmd[0] == 's' ? O_CREAT | O_TRUNC | O_RDWR : O_RDONLY);
			bool ok = vf && (cmd[0] == 's' ? mCoreSaveStateNamed(core, vf, SAVESTATE_SAVEDATA)
			                               : mCoreLoadStateNamed(core, vf, SAVESTATE_SAVEDATA));
			if (vf) vf->close(vf);
			printf("%s %s: %s\n", cmd, path, ok ? "ok" : "FAILED");
		} else if (!strcmp(cmd, "frame")) {
			printf("frame %ld\n", frame);
		}
		fflush(stdout);
	}
	core->deinit(core);
	return 0;
}
