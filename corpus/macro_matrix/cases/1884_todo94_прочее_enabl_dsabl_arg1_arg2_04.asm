; TODO item 94: | Прочее | `.ENABL`/`.DSABL` | `arg1, arg2, ...` | (case 4/20, expected OK)
        .ASORG 1000
START:  MOV #10, R0
        INC R0
        .END START
