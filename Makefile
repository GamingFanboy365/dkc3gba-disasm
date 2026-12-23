# Rebuild every version from asm/ and check it is byte-identical to the original.
# Needs: binutils-arm-none-eabi, and baserom_<ver>.gba in the repo root (asm/ .incbin's data from it).
VERSIONS := us eu jp e3
AS      := arm-none-eabi-as
LD      := arm-none-eabi-ld
OBJCOPY := arm-none-eabi-objcopy

all: $(VERSIONS:%=build/%.gba)
	@sha1sum -c checksums.sha1

build/%.gba: asm/%/rom.s asm/%/*.s asm/macros.inc
	@mkdir -p build
	$(AS) -mcpu=arm7tdmi -I . -o build/$*.o asm/$*/rom.s
	$(LD) -Ttext=0x08000000 -e 0x08000000 -o build/$*.elf build/$*.o
	$(OBJCOPY) -O binary build/$*.elf $@

# Regenerate asm/ from the baseroms + symbols/ (after adding symbols or improving tools/gen_asm.py)
# `make -j4 regen` does the versions side by side.
regen: $(VERSIONS:%=regen-%)

$(VERSIONS:%=regen-%): regen-%:
	python3 tools/gen_asm.py $*

clean:
	rm -rf build

.PHONY: all regen $(VERSIONS:%=regen-%) clean
