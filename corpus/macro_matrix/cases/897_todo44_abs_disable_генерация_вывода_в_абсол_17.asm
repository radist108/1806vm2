; TODO item 44: | `ABS` | disable | Генерация вывода в абсолютном двоичном формате | (case 17/20, expected OK)
        .ASORG 1000
START:  MOV #42, R0
        INC R0
        .END START
