; Feature: .MDELETE (01_mdelete) | case 17/20 | expected=OK
.MACRO M_TMP X
        MOV X, R0
.ENDM
        M_TMP #21
.MDELETE M_TMP
.MACRO M_TMP Y
        ADD Y, R0
.ENDM
START:  M_TMP #2
        .END START
