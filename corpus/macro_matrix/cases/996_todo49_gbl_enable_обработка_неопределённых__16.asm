; TODO item 49: | `GBL` | enable | Обработка неопределённых символов как глобальных ссылок | (case 16/20, expected OK)
        .ASORG 1000
START:  MOV #40, R0
        INC R0
        .END START
