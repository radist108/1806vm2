; Feature: .RESTORE (09_restore) | case 9/20 | expected=OK
START:  .SAVE
        MOV #1, R1
        .RESTORE
        MOV #11, R0
        .END START
