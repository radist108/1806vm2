; Feature: .CROSS/.NOCROSS (15_cross_nocross) | case 18/20 | expected=OK
        .CROSS
START:  MOV #22, R0
        .NOCROSS
        .END START
