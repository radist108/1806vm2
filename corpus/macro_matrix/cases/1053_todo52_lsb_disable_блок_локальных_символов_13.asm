; TODO item 52: | `LSB` | disable | Блок локальных символов | (case 13/20, expected OK)
        .ASORG 1000
START:  MOV #32, R0
        INC R0
        .END START
