; Feature: .CROSS/.NOCROSS (15_cross_nocross) | case 12/20 | expected=OK
        .CROSS
START:  MOV #14, R0
        .NOCROSS
        .END START
