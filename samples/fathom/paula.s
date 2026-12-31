; The MOD lives at module, intact. The score uses one-shot instruments and
; only 1xx/2xx/Cxx/F05. No mixed PCM stream or shadow copy of the patterns.
init_mod:
        lea module+20,a0
        lea samples,a1
        lea sample_table+8,a2
        moveq #19,d7
sample_setup:
        move.l a1,(a2)+
        moveq #0,d0
        move.w 22(a0),d0
        move.w d0,(a2)+
        move.b 24(a0),(a2)+          ; all finetunes are zero
        move.b 25(a0),(a2)+
        add.l d0,a1
        add.l d0,a1
        lea 30(a0),a0
        dbra d7,sample_setup
        bset #1,$bfe001
        move.w #5,speed
        clr.w tick
        clr.w row
        clr.w order
        rts

music:
        tst.w tick
        bne subtick
        moveq #0,d0
        move.w order,d0
        lea module+952,a0
        move.b (a0,d0.w),d0
        lsl.w #8,d0
        lsl.w #2,d0
        move.w row,d1
        lsl.w #4,d1
        add.w d1,d0
        lea module+1084,a0
        lea (a0,d0.w),a0
        lea $a0(a6),a1
        lea sample_table,a2
        lea channels,a3
        moveq #0,d5                  ; aggregate retrigger mask
        moveq #1,d6
        moveq #3,d7
each_note:
        move.w (a0)+,d0
        move.w (a0)+,d1
        move.w d1,d2
        andi.w #$0f00,d2
        moveq #0,d3
        move.b d1,d3
        clr.w 2(a3)
        move.w d0,d4
        andi.w #$0fff,d0
        beq effects
        andi.w #$f000,d4
        andi.w #$f000,d1
        lsr.w #4,d1
        or.w d1,d4
        lsr.w #5,d4                  ; instrument number x8
        move.w d6,$96(a6)
        or.w d6,d5
        move.l (a2,d4.w),(a1)
        move.w 4(a2,d4.w),4(a1)
        move.w d0,6(a1)
        move.w d0,(a3)
        move.w 6(a2,d4.w),8(a1)
effects:
        cmpi.w #$c00,d2
        bne check_speed
        move.w d3,8(a1)
        bra next_channel
check_speed:
        cmpi.w #$f00,d2
        bne check_slide
        move.w d3,speed
        bra next_channel
check_slide:
        cmpi.w #$100,d2
        bne slide_down
        neg.w d3
        bra store_slide
slide_down:
        cmpi.w #$200,d2
        bne next_channel
store_slide:
        move.w d3,2(a3)
next_channel:
        addq.l #4,a3
        lea 16(a1),a1
        add.w d6,d6
        dbra d7,each_note
        tst.w d5
        beq advance_tick
        ; Leave Paula off for eight complete PAL lines before restarting.
        ; That covers two sample periods even on the lowest note we use.
        moveq #8,d0
line_change:
        move.b 6(a6),d1
same_line:
        cmp.b 6(a6),d1
        beq same_line
        dbra d0,line_change
        ori.w #$8000,d5
        move.w d5,$96(a6)
        bra advance_tick

subtick:
        lea channels,a0
        lea $a0(a6),a1
        moveq #3,d7
each_slide:
        cmpi.w #1,tick
        bne no_reload
        ; The shortest played sample is longer than a tick. Only the next
        ; DMA reload sees this silent two-byte loop.
        move.l #silent,(a1)
        move.w #1,4(a1)
no_reload:
        move.w 2(a0),d0
        beq no_slide
        add.w (a0),d0
        cmpi.w #113,d0
        bge floor_ok
        move.w #113,d0
floor_ok:
        cmpi.w #856,d0
        ble ceil_ok
        move.w #856,d0
ceil_ok:
        move.w d0,(a0)
        move.w d0,6(a1)
no_slide:
        addq.l #4,a0
        lea 16(a1),a1
        dbra d7,each_slide
advance_tick:
        addq.w #1,tick
        move.w speed,d0
        cmp.w tick,d0
        bne music_done
        clr.w tick
        addq.w #1,row
        cmpi.w #64,row
        bne music_done
        clr.w row
        addq.w #1,order
        moveq #0,d0
        move.b module+950,d0
        cmp.w order,d0
        bne music_done
        clr.w order
music_done:
        rts
speed:          dc.w 5
tick:           dc.w 0
row:            dc.w 0
order:          dc.w 0
channels:       ds.w 8
sample_table:   ds.l 42
