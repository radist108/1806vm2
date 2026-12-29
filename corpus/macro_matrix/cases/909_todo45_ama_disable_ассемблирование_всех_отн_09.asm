; TODO item 45: | `AMA` | disable | Ассемблирование всех относительных адресов как абсолютных | (case 9/20, expected OK)
        .ASORG 1000
START:  MOV #22, R0
        INC R0
        .END START
