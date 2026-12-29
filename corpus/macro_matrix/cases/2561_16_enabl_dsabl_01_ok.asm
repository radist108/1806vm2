; Feature: .ENABL/.DSABL (16_enabl_dsabl) | case 1/20 | expected=OK
        .ENABL AMA, LC
        .DSABL AMA
START:  MOV #1, R0
        .END START
