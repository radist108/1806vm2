; TODO item 55: | `REG` | enable | Автоматическое определение стандартных имён регистров (`R0=%0`…`PC=%7`) | (case 11/20, expected OK)
        .ASORG 1000
START:  MOV #26, R0
        INC R0
        .END START
