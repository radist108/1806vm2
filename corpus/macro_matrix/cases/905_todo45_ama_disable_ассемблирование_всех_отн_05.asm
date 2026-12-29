; TODO item 45: | `AMA` | disable | Ассемблирование всех относительных адресов как абсолютных | (case 5/20, expected DIAG)
        .ASORG 1000
START:  MOV MISSING_TODO_45_5, R0
        .END START
