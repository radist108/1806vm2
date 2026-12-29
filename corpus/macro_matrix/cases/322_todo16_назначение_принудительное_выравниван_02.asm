; TODO item 16: **Назначение**: принудительное выравнивание текущего счётчика адреса по нечётному адресу (case 2/20, expected OK)
        .ASORG 1000
START:  MOV #4, R0
        INC R0
        .END START
