; Feature: .CROSS/.NOCROSS (15_cross_nocross) | case 8/20 | expected=OK
        .CROSS
START:  MOV #10, R0
        .NOCROSS
        .END START
