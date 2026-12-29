; Feature: .RESTORE (09_restore) | case 16/20 | expected=OK
START:  .SAVE
        MOV #1, R1
        .RESTORE
        MOV #20, R0
        .END START
