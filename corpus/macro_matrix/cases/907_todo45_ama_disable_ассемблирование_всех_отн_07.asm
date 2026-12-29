; TODO item 45: | `AMA` | disable | Ассемблирование всех относительных адресов как абсолютных | (case 7/20, expected OK)
        .ASORG 1000
START:  MOV #16, R0
        INC R0
        .END START
