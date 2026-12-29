; TODO item 71: | `CND` | list | Неудовлетворённые условия и директивы `.IF`/`.ENDC` | (case 14/20, expected OK)
        .ASORG 1000
START:  MOV #34, R0
        INC R0
        .END START
