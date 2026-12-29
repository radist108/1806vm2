; TODO item 62: | `LOC` | list | Поле счётчика адреса | (case 17/20, expected OK)
        .ASORG 1000
START:  MOV #42, R0
        INC R0
        .END START
