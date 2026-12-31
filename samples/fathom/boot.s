; FATHOM. Standard OFS boot signature, no filesystem or ROM on this disk.
; Entry: a1 = open trackdisk IOStdReq, a6 = ExecBase. No write commands.
        dc.l $444f5300,0,880
        move.l a1,a5
        ; KS 1.3 can keep its stack above the last Exec MemHeader. Query
        ; the actual end of our staging buffer, below the reserved 16 KiB.
        move.l #packed_top-4,a1
        jsr -534(a6)                 ; TypeOfMem: insist on the A501 address
        tst.l d0
        beq no_ram
        move.l #packed_size,d0
        moveq #2,d1                  ; MEMF_CHIP
        jsr -198(a6)
        tst.l d0
        beq no_ram
        move.l d0,a4
        move.l d0,a3
        move.l #1024,d6
        move.w #chunks-1,d7
        lea loading(pc),a2
        move.l a2,$dff080
        move.w #0,$dff088
read_chunk:
        move.l a5,a1
        move.w #2,28(a1)
        move.l #chunk_bytes,36(a1)
        move.l a3,40(a1)
        move.l d6,44(a1)
        jsr -456(a6)                 ; CMD_READ via the boot device
        tst.b d0
        bne read_error
        add.l #chunk_bytes,a3
        addi.l #chunk_bytes,d6
        lea progress(pc),a0
        addi.w #progress_step,(a0)
        move.l a2,$dff080
        dbra d7,read_chunk
        move.l a5,a1
        move.w #9,28(a1)             ; TD_MOTOR off
        clr.l 36(a1)
        jsr -456(a6)
        jsr -120(a6)                 ; Disable. No more OS calls
        lea $dff000,a6
        move.w #$7fff,d0
        move.w d0,$9a(a6)
        move.w d0,$9c(a6)
        move.w d0,$96(a6)
        move.w d0,$9e(a6)
        move.w #$200,$100(a6)
        move.w #$001,$180(a6)
        lea relocate(pc),a0
        lea $400,a1
        move.w #relocate_end-relocate-1,d0
copy_loader:
        move.b (a0)+,(a1)+
        dbra d0,copy_loader
        jmp $400

no_ram:
        move.w #$fc0,d0
        bra stop
read_error:
        move.w #$f13,d0
stop:
        move.w #$7fff,$dff096
        move.w d0,$dff180
        bra stop

; Reclaim both banks only after leaving Exec. Copy the two LZ streams to
; high expansion RAM and expand to Chip first so source never meets output.
relocate:
        lea $7fffc,a7
        move.l a4,a0
        lea packed_base,a1
        move.l #packed_size,d0
copy_data:
        move.l (a0)+,(a1)+
        subq.l #4,d0
        bne copy_data
        lea packed_base,a0
        lea chip_start,a1
        bsr unpack
        lea code_start,a1
        bsr unpack
        jmp code_start
unpack:
        moveq #0,d0
        move.b (a0)+,d0
        beq done
        bmi backref
        subq.w #1,d0
literal:
        move.b (a0)+,(a1)+
        dbra d0,literal
        bra unpack
backref:
        andi.w #127,d0
        addq.w #2,d0
        moveq #0,d1
        move.b (a0)+,d1
        lsl.w #8,d1
        move.b (a0)+,d1
        move.l a1,a2
        sub.l d1,a2
reference:
        move.b (a2)+,(a1)+
        dbra d0,reference
        bra unpack
done:
        rts
relocate_end:

; A narrow fill line while trackdisk is active.
loading:
        dc.w $100,$0200,$180,$001
        dc.w $9c3b,$fffe,$180,$5fc
progress:
        dc.w $9c41,$fffe,$180,$135
        dc.w $9cd1,$fffe,$180,$001
        dc.w $9d3b,$fffe,$180,$5fc
        dc.w $9d41,$fffe,$180,$135
        dc.w $9dd1,$fffe,$180,$001
        dc.l $fffffffe
