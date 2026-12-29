; TODO item 64: | `BEX` | list | Расширения двоичного кода (подмножество `BIN`) | (case 1/20, expected OK)
        .ASORG 1000
START:  MOV #2, R0
        INC R0
        .END START
