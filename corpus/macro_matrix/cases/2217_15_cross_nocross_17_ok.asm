; Feature: .CROSS/.NOCROSS (15_cross_nocross) | case 17/20 | expected=OK
        .CROSS
START:  MOV #21, R0
        .NOCROSS
        .END START
