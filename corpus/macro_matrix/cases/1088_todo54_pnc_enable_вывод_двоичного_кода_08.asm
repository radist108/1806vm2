; TODO item 54: | `PNC` | enable | Вывод двоичного кода | (case 8/20, expected OK)
        .ASORG 1000
START:  MOV #20, R0
        INC R0
        .END START
