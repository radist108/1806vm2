; TODO item 55: | `REG` | enable | Автоматическое определение стандартных имён регистров (`R0=%0`…`PC=%7`) | (case 15/20, expected DIAG)
        .ASORG 1000
START:  MOV MISSING_TODO_55_15, R0
        .END START
