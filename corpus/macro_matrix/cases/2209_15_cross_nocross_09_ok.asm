; Feature: .CROSS/.NOCROSS (15_cross_nocross) | case 9/20 | expected=OK
        .CROSS
START:  MOV #11, R0
        .NOCROSS
        .END START
