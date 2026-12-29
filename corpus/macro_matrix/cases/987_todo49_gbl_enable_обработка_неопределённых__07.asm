; TODO item 49: | `GBL` | enable | Обработка неопределённых символов как глобальных ссылок | (case 7/20, expected OK)
        .ASORG 1000
START:  MOV #16, R0
        INC R0
        .END START
