; Feature: Concat operator ' (12_macro_concat_apos) | case 18/20 | expected=OK
.MACRO BLK_GEN CNT, SZ
        .BLK'SZ CNT
.ENDM
START:  BLK_GEN 2, W
        .END START
