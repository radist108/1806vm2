; Feature: .CROSS/.NOCROSS (15_cross_nocross) | case 7/20 | expected=OK
        .CROSS
START:  MOV #7, R0
        .NOCROSS
        .END START
