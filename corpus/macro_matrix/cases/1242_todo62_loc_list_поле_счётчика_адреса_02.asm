; TODO item 62: | `LOC` | list | Поле счётчика адреса | (case 2/20, expected OK)
        .ASORG 1000
START:  MOV #4, R0
        INC R0
        .END START
