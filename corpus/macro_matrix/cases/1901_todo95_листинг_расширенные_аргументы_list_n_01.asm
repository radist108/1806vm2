; TODO item 95: | Листинг | Расширенные аргументы `.LIST`/`.NLIST` | `SEQ, LOC, BIN, BEX, SRC, COM, MD, MC, ME, MEB, CND, LD, TTM, SYM` | (case 1/20, expected OK)
        .ASORG 1000
START:  MOV #2, R0
        INC R0
        .END START
