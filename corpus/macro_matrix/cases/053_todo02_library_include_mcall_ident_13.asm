; TODO item 2: > (`.LIBRARY`, `.INCLUDE`, `.MCALL`, `.IDENT`). (case 13/20, expected OK)
        .ASORG 1000
START:  MOV #32, R0
        INC R0
        .END START
