; TODO item 16: **Назначение**: принудительное выравнивание текущего счётчика адреса по нечётному адресу (case 7/20, expected OK)
        .ASORG 1000
START:  MOV #16, R0
        INC R0
        .END START
