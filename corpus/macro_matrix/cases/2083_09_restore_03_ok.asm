; Feature: .RESTORE (09_restore) | case 3/20 | expected=OK
START:  .SAVE
        MOV #1, R1
        .RESTORE
        MOV #3, R0
        .END START
