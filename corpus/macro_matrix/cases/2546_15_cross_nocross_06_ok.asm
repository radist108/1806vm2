; Feature: .CROSS/.NOCROSS (15_cross_nocross) | case 6/20 | expected=OK
        .CROSS
START:  MOV #6, R0
        .NOCROSS
        .END START
