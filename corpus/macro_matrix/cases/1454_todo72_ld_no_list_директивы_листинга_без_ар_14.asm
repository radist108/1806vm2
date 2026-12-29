; TODO item 72: | `LD` | no list | Директивы листинга без аргументов (влияющие на уровень листинга) | (case 14/20, expected OK)
        .ASORG 1000
START:  MOV #34, R0
        INC R0
        .END START
