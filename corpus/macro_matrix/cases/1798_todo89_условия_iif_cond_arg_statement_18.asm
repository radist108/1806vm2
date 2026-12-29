; TODO item 89: | Условия | `.IIF` | `cond, arg, statement` | (case 18/20, expected OK)
        .ASORG 1000
START:  MOV #44, R0
        INC R0
        .END START
