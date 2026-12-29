; Feature: .MDELETE (01_mdelete) | case 6/20 | expected=OK
.MACRO M_TMP X
        MOV X, R0
.ENDM
        M_TMP #6
.MDELETE M_TMP
.MACRO M_TMP Y
        ADD Y, R0
.ENDM
START:  M_TMP #2
        .END START
