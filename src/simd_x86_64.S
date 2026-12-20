// System V AMD64: graph (rdi), N/E/S/W masks (rsi), start (dl), goal (cl),
// route (r8). The low 99 bits of each XMM register represent the whole board.
.intel_syntax noprefix
.text
.globl asm_simd
.type asm_simd, @function
asm_simd:
    .cfi_startproc
    movzx edx, dl
    movzx ecx, cl
    mov [r8], dl
    mov eax, 1
    cmp edx, ecx
    je .Lreturn

    // Space for 99 aligned layers. Only the current solve writes or reads them.
    sub rsp, 1592
    .cfi_adjust_cfa_offset 1592
    vpxor xmm0, xmm0, xmm0
    vmovdqa [rsp], xmm0
    vmovdqa [rsp + 16], xmm0
    bts qword ptr [rsp], rcx
    bts qword ptr [rsp + 16], rdx
    vmovdqa xmm0, [rsp]
    vmovdqa xmm15, [rsp + 16]
    vmovdqu xmm8, [rsi]
    vmovdqu xmm9, [rsi + 16]
    vmovdqu xmm10, [rsi + 32]
    vmovdqu xmm11, [rsi + 48]
    mov r9, rsp

    // Swap the two words once per layer to supply carry bits for all four
    // shifts. The opposite edge at each destination masks off walls and wraps.
    .macro spread l, r, n, carry, mask, dest
        \l \dest, xmm0, \n
        \r xmm6, xmm1, \carry
        vpor \dest, \dest, xmm6
        vpand \dest, \dest, \mask
    .endm
    .p2align 4
.Lexpand:
    vmovdqa [r9], xmm0
    add r9, 16
    vpshufd xmm1, xmm0, 0x4e
    spread vpsllq, vpsrlq, 1,  63, xmm11, xmm2
    spread vpsrlq, vpsllq, 1,  63, xmm9,  xmm3
    spread vpsllq, vpsrlq, 11, 53, xmm8,  xmm4
    spread vpsrlq, vpsllq, 11, 53, xmm10, xmm5
    vpor xmm2, xmm2, xmm3
    vpor xmm4, xmm4, xmm5
    vpor xmm2, xmm2, xmm4
    inc eax
    vptest xmm0, xmm2
    jc .Lunreachable
    vpor xmm0, xmm0, xmm2
    vptest xmm0, xmm15
    jz .Lexpand

    // Walk towards the goal using the earliest legal neighbor one layer
    // closer. Bit 127 is always clear and stands in for padding byte 255.
.Lwalk:
    sub r9, 16
    .irp slot, 0, 1, 2, 3
        movzx r10d, byte ptr [rdi + 4*rdx + \slot]
        and r10d, 127
        bt qword ptr [r9], r10
        jc .Lchoose
    .endr
.Lunreachable:
    xor eax, eax
    jmp .Ldone
.Lchoose:
    mov edx, r10d
    inc r8
    mov [r8], dl
    cmp r9, rsp
    jne .Lwalk
.Ldone:
    add rsp, 1592
    .cfi_adjust_cfa_offset -1592
.Lreturn:
    ret
    .cfi_endproc
.size asm_simd, .-asm_simd
.section .note.GNU-stack,"",@progbits
