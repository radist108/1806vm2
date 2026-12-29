; Feature: .ENABL/.DSABL (16_enabl_dsabl) | case 19/20 | expected=OK
        .ENABL AMA, LC
        .DSABL AMA
START:  MOV #23, R0
        .END START
