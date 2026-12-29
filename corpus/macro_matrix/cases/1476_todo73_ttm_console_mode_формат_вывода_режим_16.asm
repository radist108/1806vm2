; TODO item 73: | `TTM` | Console mode | Формат вывода: режим телетайпа (усечение до 72 символов) или режим построчного принтера | (case 16/20, expected OK)
        .ASORG 1000
START:  MOV #40, R0
        INC R0
        .END START
