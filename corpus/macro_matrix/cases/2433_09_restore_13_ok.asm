; Feature: .RESTORE (09_restore) | case 13/20 | expected=OK
START:  .SAVE
        MOV #1, R1
        .RESTORE
        MOV #15, R0
        .END START
