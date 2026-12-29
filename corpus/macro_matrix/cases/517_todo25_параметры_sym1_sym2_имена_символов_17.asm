; TODO item 25: **Параметры**: `sym1, sym2, ...` (имена символов) (case 17/20, expected OK)
        .ASORG 1000
START:  MOV #42, R0
        INC R0
        .END START
