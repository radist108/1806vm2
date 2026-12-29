; Feature: .ENABL/.DSABL (16_enabl_dsabl) | case 2/20 | expected=OK
        .ENABL AMA, LC
        .DSABL AMA
START:  MOV #2, R0
        .END START
