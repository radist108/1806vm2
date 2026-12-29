; Feature: .CROSS/.NOCROSS (15_cross_nocross) | case 16/20 | expected=OK
        .CROSS
START:  MOV #20, R0
        .NOCROSS
        .END START
