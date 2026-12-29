; TODO item 52: | `LSB` | disable | Блок локальных символов | (case 17/20, expected OK)
        .ASORG 1000
START:  MOV #42, R0
        INC R0
        .END START
