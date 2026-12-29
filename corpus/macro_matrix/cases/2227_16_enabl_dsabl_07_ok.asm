; Feature: .ENABL/.DSABL (16_enabl_dsabl) | case 7/20 | expected=OK
        .ENABL AMA, LC
        .DSABL AMA
START:  MOV #7, R0
        .END START
