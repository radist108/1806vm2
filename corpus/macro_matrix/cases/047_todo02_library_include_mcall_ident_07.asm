; TODO item 2: > (`.LIBRARY`, `.INCLUDE`, `.MCALL`, `.IDENT`). (case 7/20, expected OK)
        .ASORG 1000
START:  MOV #16, R0
        INC R0
        .END START
