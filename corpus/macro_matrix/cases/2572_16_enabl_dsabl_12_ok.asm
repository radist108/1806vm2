; Feature: .ENABL/.DSABL (16_enabl_dsabl) | case 12/20 | expected=OK
        .ENABL AMA, LC
        .DSABL AMA
START:  MOV #14, R0
        .END START
