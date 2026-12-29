; TODO item 49: | `GBL` | enable | Обработка неопределённых символов как глобальных ссылок | (case 8/20, expected OK)
        .ASORG 1000
START:  MOV #20, R0
        INC R0
        .END START
