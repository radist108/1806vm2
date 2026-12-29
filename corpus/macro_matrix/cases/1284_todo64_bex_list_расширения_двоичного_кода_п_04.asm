; TODO item 64: | `BEX` | list | Расширения двоичного кода (подмножество `BIN`) | (case 4/20, expected OK)
        .ASORG 1000
START:  MOV #10, R0
        INC R0
        .END START
