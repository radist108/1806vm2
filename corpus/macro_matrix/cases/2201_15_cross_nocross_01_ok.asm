; Feature: .CROSS/.NOCROSS (15_cross_nocross) | case 1/20 | expected=OK
        .CROSS
START:  MOV #1, R0
        .NOCROSS
        .END START
