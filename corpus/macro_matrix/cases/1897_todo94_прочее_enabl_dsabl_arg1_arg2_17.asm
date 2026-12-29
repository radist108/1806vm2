; TODO item 94: | Прочее | `.ENABL`/`.DSABL` | `arg1, arg2, ...` | (case 17/20, expected OK)
        .ASORG 1000
START:  MOV #42, R0
        INC R0
        .END START
