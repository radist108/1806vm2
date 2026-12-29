; Feature: .ENABL/.DSABL (16_enabl_dsabl) | case 17/20 | expected=OK
        .ENABL AMA, LC
        .DSABL AMA
START:  MOV #21, R0
        .END START
