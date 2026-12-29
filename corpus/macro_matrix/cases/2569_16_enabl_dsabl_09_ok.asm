; Feature: .ENABL/.DSABL (16_enabl_dsabl) | case 9/20 | expected=OK
        .ENABL AMA, LC
        .DSABL AMA
START:  MOV #11, R0
        .END START
