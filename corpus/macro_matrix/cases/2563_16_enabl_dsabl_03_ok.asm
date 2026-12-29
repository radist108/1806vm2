; Feature: .ENABL/.DSABL (16_enabl_dsabl) | case 3/20 | expected=OK
        .ENABL AMA, LC
        .DSABL AMA
START:  MOV #3, R0
        .END START
