; Decode the two quiet bits of each signed sample into executable vertex
; displacements. The 68000 has no instruction cache. No mesh file is linked.
compile_lights:
        lea samples,a0
        lea plotter,a1
        bsr emit_lights
        lea samples+16384,a0
        lea plotter_ray,a1
emit_lights:
        move.w #1023,d7
compile_vertex:
        lea prototype(pc),a2
        moveq #3,d6
compile_axis:
        move.w (a2)+,(a1)+
        moveq #0,d0
        moveq #3,d5
read_pair:
        lsl.w #2,d0
        move.b (a0)+,d1
        andi.w #3,d1
        or.w d1,d0
        dbra d5,read_pair
        ext.w d0
        lsl.w #2,d0
        move.w d0,(a1)+
        addq.l #2,a2
        dbra d6,compile_axis
        move.l (a2)+,(a1)+
        move.l (a2)+,(a1)+
        move.w (a2)+,(a1)+
        cmpi.w #1024-split,d7
        bne no_break
        move.w #$4e75,(a1)+
no_break:
        dbra d7,compile_vertex
        move.w #$4e75,(a1)+
        rts
prototype:
        move.l 0(a0),d0
        add.l 0(a1),d0
        add.l 0(a2),d0
        add.l 0(a3),d0
        move.l d0,d1
        asr.l #3,d1
        not.w d0
        bset d0,(a4,d1.w)
prototype_end:

; One plane is being drawn, four others are a time aperture on consecutive
; exposures. Intersections do not overwrite one another: the palette sees
; a four-bit history of presence at that exact pixel.
clear_history:
        bsr idle_blitter
        move.l #$01000000,$40(a6)
        move.w #0,$66(a6)
        move.l #history,$54(a6)
        move.w #$f018,$58(a6)
        bra idle_blitter
clear_target:
        bsr idle_blitter
        move.l #$01000000,$40(a6)
        move.w #0,$66(a6)
        move.l screen,$54(a6)
        move.w #$3018,$58(a6)
        rts
idle_blitter:
        tst.w 2(a6)
blit_busy:
        btst #6,2(a6)
        bne blit_busy
        rts

exposure:
        move.w #$4200,2(a3)
        move.w #$4081,250(a3)
        move.l #$fffffffe,252(a3)
        cmpi.b #1,1(a5)
        beq scope
        btst #0,frame+1
        bne pass_two
        bsr clear_target
        ; Four columns of a 2 x 4 projection. Each entry holds the complete
        ; signed bit displacement contributed by one quantized coordinate.
        move.l 8(a5),a1
        lea columns,a2
        lea ybits+512,a3
        moveq #3,d7
make_column:
        move.l (a1)+,d0             ; x start, 16.16
        move.l (a1)+,d1             ; 4*y start, 16.16
        move.l (a1)+,d2
        move.l (a1)+,d3
        move.w #159,d6
next_value:
        move.l d1,d4
        swap d4
        andi.w #$fffc,d4
        move.l (a3,d4.w),d5
        move.l d0,d4
        swap d4
        ext.l d4
        add.l d4,d5
        move.l d5,(a2)+
        add.l d2,d0
        add.l d3,d1
        dbra d6,next_value
        dbra d7,make_column
        bsr idle_blitter
        bsr point_base
        move.w 12(a5),d2
        lea plotter,a5
        lea plotter_ray,a6
        bsr crossfade
        bra show_history
pass_two:
        bsr point_base
        move.w 14(a5),d2
        lea plotter_two,a5
        lea ray_two,a6
        bsr crossfade
        bra advance_history
; Splice two generated drawing programs at the same vertex boundary.
; Draw MANTA's prefix, restore that word, then draw MEDUSA's suffix.
; A changing mix always plots exactly 1,024 points. No per-point branch.
crossfade:
        move.w (a6,d2.w),d3
        move.w #$4e75,(a6,d2.w)
        jsr (a6)
        move.w d3,(a6,d2.w)
        add.w d2,a5
        jsr (a5)
        move.l cursor,a5
        lea $dff000,a6
        rts
point_base:
        lea columns+320,a0
        lea 640(a0),a1
        lea 640(a1),a2
        lea 640(a2),a3
        move.l screen,a4
        lea 4632(a4),a4
        rts

; The audible waveform of sample 01 before its hidden model comes into view.
scope:
        bsr clear_target
        move.l 8(a5),a0
        lea scope_rows,a1
        add.w 12(a5),a1
        move.l screen,a2
        lea 4420(a2),a2
        move.w #319,d7
        moveq #7,d5
        bsr idle_blitter
scope_pixel:
        moveq #0,d0
        move.b (a0)+,d0
        add.w d0,d0
        move.w (a1,d0.w),d1
        bset d5,(a2,d1.w)
        neg.w d1
        bset d5,(a2,d1.w)
        subq.w #1,d5
        bpl next_pixel
        moveq #7,d5
        addq.l #1,a2
next_pixel:
        dbra d7,scope_pixel
advance_history:
        lea screen,a0
        move.l 16(a0),d0
        move.l 12(a0),16(a0)
        move.l 8(a0),12(a0)
        move.l 4(a0),8(a0)
        move.l (a0),4(a0)
        move.l d0,(a0)
show_history:
        lea screen+4,a0
        move.l back,a1
        lea 144(a1),a1
        moveq #3,d7
set_exposure:
        move.l (a0)+,d0
        tst.w d7
        bne link_exposure
        cmpi.b #1,1(a5)
        bne link_exposure
        move.l #scope_card,d0
link_exposure:
        addq.l #2,d0
        move.w d0,6(a1)
        swap d0
        move.w d0,2(a1)
        addq.l #8,a1
        dbra d7,set_exposure
        rts
screen:
        dc.l history,history+9216,history+18432,history+27648,history+36864
