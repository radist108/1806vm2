; TODO item 49: | `GBL` | enable | Обработка неопределённых символов как глобальных ссылок | (case 14/20, expected OK)
        .ASORG 1000
START:  MOV #34, R0
        INC R0
        .END START
