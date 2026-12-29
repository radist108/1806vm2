; TODO item 73: | `TTM` | Console mode | Формат вывода: режим телетайпа (усечение до 72 символов) или режим построчного принтера | (case 18/20, expected OK)
        .ASORG 1000
START:  MOV #44, R0
        INC R0
        .END START
