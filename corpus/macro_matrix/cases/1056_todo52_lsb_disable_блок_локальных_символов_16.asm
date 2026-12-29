; TODO item 52: | `LSB` | disable | Блок локальных символов | (case 16/20, expected OK)
        .ASORG 1000
START:  MOV #40, R0
        INC R0
        .END START
