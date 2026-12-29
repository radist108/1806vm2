; TODO item 57: **Параметры**: `arg1, arg2, ...` (символьные аргументы, можно комбинировать) (case 9/20, expected OK)
        .ASORG 1000
START:  MOV #22, R0
        INC R0
        .END START
