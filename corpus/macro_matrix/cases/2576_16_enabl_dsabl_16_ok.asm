; Feature: .ENABL/.DSABL (16_enabl_dsabl) | case 16/20 | expected=OK
        .ENABL AMA, LC
        .DSABL AMA
START:  MOV #20, R0
        .END START
