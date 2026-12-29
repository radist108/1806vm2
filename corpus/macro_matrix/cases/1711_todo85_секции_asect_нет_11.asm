; TODO item 85: | Секции | `.ASECT` | нет | (case 11/20, expected OK)
        .ASORG 1000
START:  MOV #26, R0
        INC R0
        .END START
