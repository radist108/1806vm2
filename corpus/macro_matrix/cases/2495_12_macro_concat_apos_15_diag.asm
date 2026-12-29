; Feature: Concat operator ' (12_macro_concat_apos) | case 15/20 | expected=DIAG
.MACRO BAD_C P
        MOV P'MISSING, R0
.ENDM
START:  BAD_C R1
        .END START
