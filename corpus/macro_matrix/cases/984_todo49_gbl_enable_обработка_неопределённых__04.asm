; TODO item 49: | `GBL` | enable | Обработка неопределённых символов как глобальных ссылок | (case 4/20, expected OK)
        .ASORG 1000
START:  MOV #10, R0
        INC R0
        .END START
