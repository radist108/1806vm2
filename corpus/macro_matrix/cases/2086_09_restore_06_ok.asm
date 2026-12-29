; Feature: .RESTORE (09_restore) | case 6/20 | expected=OK
START:  .SAVE
        MOV #1, R1
        .RESTORE
        MOV #6, R0
        .END START
