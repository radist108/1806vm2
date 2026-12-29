; Feature: .ENABL/.DSABL (16_enabl_dsabl) | case 18/20 | expected=OK
        .ENABL AMA, LC
        .DSABL AMA
START:  MOV #22, R0
        .END START
