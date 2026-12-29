; Feature: .MDELETE (01_mdelete) | case 20/20 | expected=DIAG
.MACRO M_TMP X
        MOV X, R0
.ENDM
.MDELETE M_TMP
START:  M_TMP #1
        .END START
