; TODO item 64: | `BEX` | list | Расширения двоичного кода (подмножество `BIN`) | (case 7/20, expected OK)
        .ASORG 1000
START:  MOV #16, R0
        INC R0
        .END START
