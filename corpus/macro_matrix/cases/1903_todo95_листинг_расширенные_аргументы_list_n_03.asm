; TODO item 95: | Листинг | Расширенные аргументы `.LIST`/`.NLIST` | `SEQ, LOC, BIN, BEX, SRC, COM, MD, MC, ME, MEB, CND, LD, TTM, SYM` | (case 3/20, expected OK)
        .ASORG 1000
START:  MOV #6, R0
        INC R0
        .END START
