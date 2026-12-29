; TODO item 45: | `AMA` | disable | Ассемблирование всех относительных адресов как абсолютных | (case 17/20, expected OK)
        .ASORG 1000
START:  MOV #42, R0
        INC R0
        .END START
