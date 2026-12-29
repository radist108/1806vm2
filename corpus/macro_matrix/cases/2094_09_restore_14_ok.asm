; Feature: .RESTORE (09_restore) | case 14/20 | expected=OK
START:  .SAVE
        MOV #1, R1
        .RESTORE
        MOV #16, R0
        .END START
