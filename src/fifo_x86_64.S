// System V AMD64: graph (rdi), unused masks (rsi), start (dl), goal (cl),
// output (r8). The caller validates all cell IDs and pads rows with 255.
.intel_syntax noprefix
.text
.globl asm_fifo
.type asm_fifo, @function
asm_fifo:
    .cfi_startproc
    // 112 bytes for parents, then the queue. Marking on enqueue means
    // at most 99 slots in each are live. Align the vector stores to 16.
    sub rsp, 216
    .cfi_adjust_cfa_offset 216
    pcmpeqd xmm0, xmm0
    .irp offset, 0, 16, 32, 48, 64, 80, 96
        movdqa [rsp + \offset], xmm0
    .endr
    movzx edx, dl
    movzx ecx, cl
    mov [rsp + rdx], dl
    mov [rsp + 112], dl
    xor r9d, r9d
    mov r10d, 1

.Lpop:
    movzx eax, byte ptr [rsp + 112 + r9]
    inc r9d
    cmp eax, ecx
    je .Lfound

    // Visit the four slots in input order. The first parent wins ties.
    .macro visit slot
        movzx r11d, byte ptr [rdi + 4*rax + \slot]
        cmp r11d, 255
        je .Lnext
        cmp byte ptr [rsp + r11], 255
        jne .Lseen\@
        mov [rsp + r11], al
        mov [rsp + 112 + r10], r11b
        inc r10d
.Lseen\@:
    .endm
    visit 0
    visit 1
    visit 2
    visit 3
.Lnext:
    cmp r9d, r10d
    jb .Lpop
    xor eax, eax
    jmp .Ldone

.Lfound:
    // Reuse the idle queue to collect the route backwards, then copy
    // exactly the path length into the caller's buffer in forward order.
    lea rsi, [rsp + 211]
    xor eax, eax
.Lparent:
    dec rsi
    mov [rsi], cl
    inc eax
    cmp ecx, edx
    je .Lcopy
    movzx ecx, byte ptr [rsp + rcx]
    jmp .Lparent
.Lcopy:
    mov rdi, r8
    mov ecx, eax
    rep movsb
.Ldone:
    add rsp, 216
    .cfi_adjust_cfa_offset -216
    ret
    .cfi_endproc
.size asm_fifo, .-asm_fifo
.section .note.GNU-stack,"",@progbits
