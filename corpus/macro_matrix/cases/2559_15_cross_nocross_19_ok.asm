; Feature: .CROSS/.NOCROSS (15_cross_nocross) | case 19/20 | expected=OK
        .CROSS
START:  MOV #23, R0
        .NOCROSS
        .END START
