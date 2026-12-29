; TODO item 50: | `LC` | enable | Приём строчных ASCII-символов (без автоматического преобразования в верхний регистр) | (case 13/20, expected OK)
        .ASORG 1000
START:  MOV #32, R0
        INC R0
        .END START
