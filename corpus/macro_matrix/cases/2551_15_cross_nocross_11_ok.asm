; Feature: .CROSS/.NOCROSS (15_cross_nocross) | case 11/20 | expected=OK
        .CROSS
START:  MOV #13, R0
        .NOCROSS
        .END START
