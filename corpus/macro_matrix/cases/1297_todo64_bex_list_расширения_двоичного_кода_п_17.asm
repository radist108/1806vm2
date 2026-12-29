; TODO item 64: | `BEX` | list | Расширения двоичного кода (подмножество `BIN`) | (case 17/20, expected OK)
        .ASORG 1000
START:  MOV #42, R0
        INC R0
        .END START
