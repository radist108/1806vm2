; TODO item 44: | `ABS` | disable | Генерация вывода в абсолютном двоичном формате | (case 18/20, expected OK)
        .ASORG 1000
START:  MOV #44, R0
        INC R0
        .END START
