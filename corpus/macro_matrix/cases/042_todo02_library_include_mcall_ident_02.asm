; TODO item 2: > (`.LIBRARY`, `.INCLUDE`, `.MCALL`, `.IDENT`). (case 2/20, expected OK)
        .ASORG 1000
START:  MOV #4, R0
        INC R0
        .END START
