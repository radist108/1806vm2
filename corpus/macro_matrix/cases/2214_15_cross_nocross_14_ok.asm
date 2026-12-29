; Feature: .CROSS/.NOCROSS (15_cross_nocross) | case 14/20 | expected=OK
        .CROSS
START:  MOV #16, R0
        .NOCROSS
        .END START
