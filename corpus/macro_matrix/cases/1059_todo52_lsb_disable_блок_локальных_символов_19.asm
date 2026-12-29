; TODO item 52: | `LSB` | disable | Блок локальных символов | (case 19/20, expected OK)
        .ASORG 1000
START:  MOV #46, R0
        INC R0
        .END START
