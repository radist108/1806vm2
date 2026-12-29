; TODO item 88: | Символы | `.WEAK` | `sym1, sym2, ...` | (case 17/20, expected OK)
        .ASORG 1000
START:  MOV #42, R0
        INC R0
        .END START
