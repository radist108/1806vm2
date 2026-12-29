; TODO item 45: | `AMA` | disable | Ассемблирование всех относительных адресов как абсолютных | (case 2/20, expected OK)
        .ASORG 1000
START:  MOV #4, R0
        INC R0
        .END START
