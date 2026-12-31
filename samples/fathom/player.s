; FATHOM — PAL OCS, $000000-$07ffff Chip + $c00000-$c7ffff trapdoor
; From the bootblock: DMA and interrupts off, a6=$dff000. Poll VERTB.
start:
        move.w #$4081,$8e(a6)
        move.w #$00c1,$90(a6)
        move.w #$0030,$92(a6)       ; 21 words, first word is the scroll guard
        move.w #$00d0,$94(a6)
        move.w #$0200,$100(a6)
        move.w #$0024,$104(a6)      ; sprites in front of the playfield
        move.w #0,$102(a6)
        move.w #0,$180(a6)
        move.w #$8240,$96(a6)
        move.l #copper_a,back
        move.l #copper_b,front
        bsr init_mod
        bsr compile_lights
        bsr clear_history
        move.l #cues,cursor
        clr.w frame
        bsr prepare
        move.w #32,$9c(a6)
        bra wait_vbl

next_frame:
        bsr prepare
        btst #5,$1f(a6)
        beq wait_vbl
        addq.l #1,misses
wait_vbl:
        btst #5,$1f(a6)
        beq wait_vbl
        move.w #32,$9c(a6)
        move.l back,d0
        move.l front,back
        move.l d0,front
        move.l d0,$80(a6)
        move.w #$83e0,$96(a6)       ; master, bitplane, copper, blitter, sprite
        move.w #0,$88(a6)
        bsr music
        addq.w #1,frame
        addi.l #32,cursor
        cmpi.w #length,frame
        bne next_frame
        addq.l #1,loops
        clr.w frame
        move.l #cues,cursor
        bra next_frame

; Compose an entirely private copper list while the previous one is on screen.
prepare:
        move.l cursor,a5
        move.l back,a3
        move.l 4(a5),a0
        lea 18(a3),a1
        moveq #31,d7
load_pal:
        move.w (a0)+,(a1)
        addq.l #4,a1
        dbra d7,load_pal
        bsr shoal
        move.l back,a3
        tst.b 1(a5)
        beq surfaces
        bra exposure

front:          dc.l 0
back:           dc.l 0
cursor:         dc.l 0
frame:          dc.w 0
misses:         dc.l 0
loops:          dc.l 0
