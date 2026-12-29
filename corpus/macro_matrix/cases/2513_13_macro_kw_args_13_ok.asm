; Feature: Keyword arguments (13_macro_kw_args) | case 13/20 | expected=OK
.MACRO KW_M SRC=R1, DST=R0
        MOV SRC, DST
.ENDM
START:  KW_M DST=R2, SRC=R1
        .END START
