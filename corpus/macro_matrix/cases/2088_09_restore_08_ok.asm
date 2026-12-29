; Feature: .RESTORE (09_restore) | case 8/20 | expected=OK
START:  .SAVE
        MOV #1, R1
        .RESTORE
        MOV #10, R0
        .END START
