; Feature: .ENABL/.DSABL (16_enabl_dsabl) | case 4/20 | expected=OK
        .ENABL AMA, LC
        .DSABL AMA
START:  MOV #4, R0
        .END START
