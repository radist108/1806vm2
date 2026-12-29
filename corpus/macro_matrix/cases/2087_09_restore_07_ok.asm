; Feature: .RESTORE (09_restore) | case 7/20 | expected=OK
START:  .SAVE
        MOV #1, R1
        .RESTORE
        MOV #7, R0
        .END START
