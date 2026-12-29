; Feature: .CROSS/.NOCROSS (15_cross_nocross) | case 2/20 | expected=OK
        .CROSS
START:  MOV #2, R0
        .NOCROSS
        .END START
