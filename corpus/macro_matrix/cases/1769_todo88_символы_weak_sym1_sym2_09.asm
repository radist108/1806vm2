; TODO item 88: | Символы | `.WEAK` | `sym1, sym2, ...` | (case 9/20, expected OK)
        .ASORG 1000
START:  MOV #22, R0
        INC R0
        .END START
