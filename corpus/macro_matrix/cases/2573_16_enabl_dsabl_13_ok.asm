; Feature: .ENABL/.DSABL (16_enabl_dsabl) | case 13/20 | expected=OK
        .ENABL AMA, LC
        .DSABL AMA
START:  MOV #15, R0
        .END START
