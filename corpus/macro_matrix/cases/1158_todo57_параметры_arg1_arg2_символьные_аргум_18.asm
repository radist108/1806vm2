; TODO item 57: **Параметры**: `arg1, arg2, ...` (символьные аргументы, можно комбинировать) (case 18/20, expected OK)
        .ASORG 1000
START:  MOV #44, R0
        INC R0
        .END START
