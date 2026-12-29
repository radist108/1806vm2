; Feature: .ENABL/.DSABL (16_enabl_dsabl) | case 8/20 | expected=OK
        .ENABL AMA, LC
        .DSABL AMA
START:  MOV #10, R0
        .END START
