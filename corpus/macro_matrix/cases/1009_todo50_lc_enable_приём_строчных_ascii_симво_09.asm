; TODO item 50: | `LC` | enable | Приём строчных ASCII-символов (без автоматического преобразования в верхний регистр) | (case 9/20, expected OK)
        .ASORG 1000
START:  MOV #22, R0
        INC R0
        .END START
