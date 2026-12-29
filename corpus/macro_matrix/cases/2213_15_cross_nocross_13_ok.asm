; Feature: .CROSS/.NOCROSS (15_cross_nocross) | case 13/20 | expected=OK
        .CROSS
START:  MOV #15, R0
        .NOCROSS
        .END START
