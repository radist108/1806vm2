; Feature: .RESTORE (09_restore) | case 1/20 | expected=OK
START:  .SAVE
        MOV #1, R1
        .RESTORE
        MOV #1, R0
        .END START
