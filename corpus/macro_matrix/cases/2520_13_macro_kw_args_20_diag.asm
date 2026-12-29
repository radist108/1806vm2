; Feature: Keyword arguments (13_macro_kw_args) | case 20/20 | expected=DIAG
.MACRO KW_M A, B
        ADD A, B
.ENDM
START:  KW_M UNKNOWN_KW=1
        .END START
