; Even and odd bitplanes address different sources. Every scanline gets
; two phases, independently integrated through a pair of 256-entry curves.
; The change in the word address, minus what Agnus fetched, is the modulo.
; The residual pixel motion for BOTH fields fits in a single BPLCON1 write.
surfaces:
        move.w #$5200,2(a3)
        move.l #$2001fffe,252(a3)
        move.w #191,d0
        sub.w 28(a5),d0
        lsl.w #8,d0
        addi.w #$4081,d0
        move.w d0,250(a3)
        move.l 8(a5),a2
        move.l 24(a2),a0
        move.l 28(a2),a1
        move.l 20(a2),a2
        move.l 12(a5),a4
        move.w 16(a5),d0
        move.w 18(a5),d1
        moveq #0,d6
        moveq #0,d7
        move.w #191,d3
        lea 288(a3),a3
scanline:
        move.w d0,d4
        lsr.w #6,d4
        andi.w #1020,d4
        move.l (a0,d4.w),d4
        move.w d1,d5
        lsr.w #6,d5
        andi.w #1020,d5
        move.l (a1,d5.w),d5
        and.l 4(a2),d4
        and.l 4(a2),d5
        move.w d4,d2
        or.w d5,d2
        move.w d2,6(a3)             ; horizontal scroll
        swap d4
        swap d5
        add.w (a2)+,d4
        add.w (a2)+,d5
        cmp.w 28(a5),d3
        bne not_origin
        move.w d4,first_a
        move.w d5,first_b
not_origin:
        sub.w d4,d6
        sub.w d5,d7
        neg.w d6
        neg.w d7
        move.w d6,-22(a3)           ; previous row's BPL1MOD
        move.w d7,-18(a3)           ; previous row's BPL2MOD
        move.w d4,d6
        move.w d5,d7
        addi.w #42,d6
        addi.w #42,d7
        addq.l #4,a2
        move.l (a2)+,16(a3)         ; two material colours
        move.l (a2)+,20(a3)
        move.l (a4)+,24(a3)         ; two moving lights
        move.l (a4)+,28(a3)
        add.w 20(a5),d0
        add.w 22(a5),d1
        lea 32(a3),a3
        dbra d3,scanline
        ; Replace one light with a fetch stop at the exit pupil.
        move.w 30(a5),d2
        beq no_cut
        move.l #$01000200,(a3,d2.w)
no_cut:
        move.l 8(a5),a0
        move.l back,a1
        lea 144(a1),a1
        moveq #0,d4
        move.w first_a,d4
        add.w 24(a5),d4
        ext.l d4
        moveq #0,d5
        move.w first_b,d5
        add.w 26(a5),d5
        ext.l d5
        moveq #4,d7
link_plane:
        move.l (a0)+,d0
        add.l d4,d0
        move.w d0,6(a1)
        swap d0
        move.w d0,2(a1)
        addq.l #8,a1
        move.l d4,d0
        move.l d5,d4
        move.l d0,d5
        dbra d7,link_plane
        rts
first_a:        dc.w 0
first_b:        dc.w 0

; Six channels, eight separated vertical bands per channel. The control
; words are rolled into the list that belongs to the inactive copper bank.
shoal:
        lea 184(a3),a3
        moveq #0,d0
        move.b (a5),d0
        beq hide_sprites
        subq.w #1,d0
        lsl.w #3,d0
        move.l #spr_tables,a2
        move.l (a2,d0.w),a0
        move.l 4(a2,d0.w),a1
        cmpi.l #copper_a,back
        beq spr_left
        lea spr_bank_size(a0),a0
spr_left:
        lea spr_seeds,a2
        move.w frame,d6
        lsl.w #2,d6
        moveq #5,d5
spr_channel:
        move.l a0,d1
        move.w d1,6(a3)
        swap d1
        move.w d1,2(a3)
        addq.l #8,a3
        moveq #7,d4
spr_item:
        move.w (a2)+,d0
        add.w d6,d0
        andi.w #1020,d0
        move.l (a1,d0.w),d1
        add.l (a2)+,d1
        move.l d1,(a0)
        lea 24(a0),a0
        dbra d4,spr_item
        addq.l #4,a0
        dbra d5,spr_channel
        moveq #1,d5
        bra empty_channels
hide_sprites:
        moveq #7,d5
empty_channels:
        move.l #silent,d1
        move.w d1,6(a3)
        swap d1
        move.w d1,2(a3)
        addq.l #8,a3
        dbra d5,empty_channels
        rts
