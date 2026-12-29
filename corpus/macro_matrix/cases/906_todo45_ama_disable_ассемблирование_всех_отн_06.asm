; TODO item 45: | `AMA` | disable | Ассемблирование всех относительных адресов как абсолютных | (case 6/20, expected OK)
        .ASORG 1000
START:  MOV #14, R0
        INC R0
        .END START
