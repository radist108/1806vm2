; Feature: .ENABL/.DSABL (16_enabl_dsabl) | case 14/20 | expected=OK
        .ENABL AMA, LC
        .DSABL AMA
START:  MOV #16, R0
        .END START
