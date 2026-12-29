; TODO item 40: **Параметры**: `arg1, arg2, ...` (символьные аргументы) (case 16/20, expected OK)
        .ASORG 1000
START:  MOV #40, R0
        INC R0
        .END START
