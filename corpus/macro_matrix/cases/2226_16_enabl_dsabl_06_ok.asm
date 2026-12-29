; Feature: .ENABL/.DSABL (16_enabl_dsabl) | case 6/20 | expected=OK
        .ENABL AMA, LC
        .DSABL AMA
START:  MOV #6, R0
        .END START
