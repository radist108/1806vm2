; TODO item 62: | `LOC` | list | Поле счётчика адреса | (case 3/20, expected OK)
        .ASORG 1000
START:  MOV #6, R0
        INC R0
        .END START
