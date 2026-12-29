; Feature: .RESTORE (09_restore) | case 11/20 | expected=OK
START:  .SAVE
        MOV #1, R1
        .RESTORE
        MOV #13, R0
        .END START
