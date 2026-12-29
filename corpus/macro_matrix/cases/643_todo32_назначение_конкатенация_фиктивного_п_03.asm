; TODO item 32: **Назначение**: конкатенация фиктивного параметра с окружающим текстом, например `.BLK'ARG CNT` расширяется в `.BLKB 5` (case 3/20, expected OK)
        .ASORG 1000
START:  MOV #6, R0
        INC R0
        .END START
