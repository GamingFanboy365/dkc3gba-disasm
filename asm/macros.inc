@ Shared macros for the generated disassembly. No alignment directives: output must stay byte-identical.
	.macro thumb_func_start name
	.global \name
	.thumb
	.thumb_func
	.endm

	.macro arm_func_start name
	.global \name
	.arm
	.endm
