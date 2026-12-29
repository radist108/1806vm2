; Feature: .RESTORE (09_restore) | case 18/20 | expected=OK
START:  .SAVE
        MOV #1, R1
        .RESTORE
        MOV #22, R0
        .END START
