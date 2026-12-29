; Feature: .ENABL/.DSABL (16_enabl_dsabl) | case 11/20 | expected=OK
        .ENABL AMA, LC
        .DSABL AMA
START:  MOV #13, R0
        .END START
