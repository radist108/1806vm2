        .IF     NDF, CRC_MACROS_INC_LOADED
CRC_MACROS_INC_LOADED = 1

; Универсальный шаг CRC по байту без immediate XOR #POLY_OP.
; POLY_REG по умолчанию R3 (должен отличаться от ACC_REG).
        .MACRO  CRC_BYTE_STEP BYTE_VAL, ACC_REG, CNT_REG, POLY_OP, BITS, POLY_REG, ?L_LOOP, ?L_SKIP
        .IF     NB, <POLY_REG>
_CRC_PREG = POLY_REG
        .IFF
_CRC_PREG = R3
        .ENDC
        XOR     BYTE_VAL, ACC_REG
        MOV     #BITS, CNT_REG
L_LOOP: ASL     ACC_REG
        BCC     L_SKIP
        MOV     #POLY_OP, _CRC_PREG
        XOR     _CRC_PREG, ACC_REG
L_SKIP: SOB     CNT_REG, L_LOOP
        .ENDM

; Обработка слова (младший и старший байты).
        .MACRO  MIX_CRC_EX SRC_OP, ACC_REG, TMP_REG, CNT_REG, SCR_REG, POLY_OP, BITS, MODE_ORDER, SAVE_CFG, SCR_IMM, CHECK_MODE, POLY_REG
        .IF     B, <TMP_REG>
_TMP = R1
        .IFF
_TMP = TMP_REG
        .ENDC
        .IF     B, <CNT_REG>
_CNT = R5
        .IFF
_CNT = CNT_REG
        .ENDC
        .IF     B, <SCR_REG>
_SCR = R2
        .IFF
_SCR = SCR_REG
        .ENDC
        .IF     B, <POLY_OP>
_POLY = POLY_CCITT
        .IFF
_POLY = POLY_OP
        .ENDC
        .IF     B, <BITS>
_BITS = CRC_BITS
        .IFF
_BITS = BITS
        .ENDC
        .IF     B, <MODE_ORDER>
_ORD = 0
        .IFF
_ORD = MODE_ORDER
        .ENDC
        .IF     B, <SAVE_CFG>
_CFG = 7
        .IFF
_CFG = SAVE_CFG
        .ENDC
        .IF     B, <POLY_REG>
_PREG = R3
        .IFF
_PREG = POLY_REG
        .ENDC

        .IF     NE, _CFG&1
        MOV     _TMP, -(SP)
        .ENDC
        .IF     NE, _CFG&2
        MOV     _CNT, -(SP)
        .ENDC
        .IF     NE, _CFG&4
        MOV     _PREG, -(SP)
        .ENDC

        MOV     SRC_OP, _TMP
        MOV     _TMP, -(SP)
        BIC     #177400, _TMP
        .IF     EQ, _ORD
        CRC_BYTE_STEP _TMP, ACC_REG, _CNT, _POLY, _BITS, _PREG
        MOV     (SP)+, _TMP
        SWAB    _TMP
        BIC     #177400, _TMP
        CRC_BYTE_STEP _TMP, ACC_REG, _CNT, _POLY, _BITS, _PREG
        .IFF
        MOV     (SP)+, _TMP
        SWAB    _TMP
        BIC     #177400, _TMP
        CRC_BYTE_STEP _TMP, ACC_REG, _CNT, _POLY, _BITS, _PREG
        MOV     SRC_OP, _TMP
        BIC     #177400, _TMP
        CRC_BYTE_STEP _TMP, ACC_REG, _CNT, _POLY, _BITS, _PREG
        .ENDC

        .IF     NE, _CFG&4
        MOV     (SP)+, _PREG
        .ENDC
        .IF     NE, _CFG&2
        MOV     (SP)+, _CNT
        .ENDC
        .IF     NE, _CFG&1
        MOV     (SP)+, _TMP
        .ENDC
        .ENDM

; Поток из COUNT слов по адресу SRC_BASE.
        .MACRO  CRC_STREAM_N CH, COUNT, SRC_BASE, ACC_REG, TMP_REG, CNT_REG, SCR_REG, POLY_OP, BITS, MODE_ORDER, SAVE_CFG, SCR_IMM, CHECK_MODE, POLY_REG, ?L_NEXT, ?L_DONE
        .IF     B, <SCR_REG>
_SCR = R2
        .IFF
_SCR = SCR_REG
        .ENDC
        MOV     #COUNT, -(SP)
        MOV     SRC_BASE, _SCR
L_NEXT: TST     (SP)
        BEQ     L_DONE
        MIX_CRC_EX (_SCR)+, ACC_REG, TMP_REG, CNT_REG, _SCR, POLY_OP, BITS, MODE_ORDER, SAVE_CFG, SCR_IMM, CHECK_MODE, POLY_REG
        DEC     (SP)
        BR      L_NEXT
L_DONE: TST     (SP)+
        MOV     #COUNT, CH'_CNT
        MOV     ACC_REG, CH'_CRC
        .ENDM

                        .MACRO  CRC_EMIT_PAD_WORD PAD
        .IF     NB, <PAD>
        .IF     NE, PAD
        .WORD   0
        .ENDC
        .ENDC
        .ENDM

        .MACRO  _CRC_TAIL_WORDS COUNT
        .IF     GT, COUNT-1
        .BLKW   COUNT-1
        .ENDC
        .ENDM

        .MACRO  CRC_TABLE_ENTRY CH, COUNT, PAD
CH'_CRC: .WORD  0
CH'_CNT: .WORD  0
        _CRC_TAIL_WORDS COUNT
        .ENDM

        .MACRO  CRC_CHANNELS_TABLE LIST, COUNT
        .IRP    CH, <LIST>
        CRC_TABLE_ENTRY CH, COUNT
        .IF     DEF, CRC_ALIGN_PAD
        .WORD   0
        .ENDC
        .ENDR
        .ENDM

        .MACRO  EMIT_CHAN_SET LIST, PREFIX, MODE_IDX
        .IF     NB, <LIST>
        .IRP    CH, <LIST>
PREFIX'CH'_CRC: .WORD 0
PREFIX'CH'_CNT: .WORD 0
        .ENDR
        .ENDC
        .ENDM

        .ENDC
