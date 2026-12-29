; Feature: .CROSS/.NOCROSS (15_cross_nocross) | case 3/20 | expected=OK
        .CROSS
START:  MOV #3, R0
        .NOCROSS
        .END START
