; Feature: .CROSS/.NOCROSS (15_cross_nocross) | case 4/20 | expected=OK
        .CROSS
START:  MOV #4, R0
        .NOCROSS
        .END START
