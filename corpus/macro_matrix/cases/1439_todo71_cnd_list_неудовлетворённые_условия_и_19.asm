; TODO item 71: | `CND` | list | Неудовлетворённые условия и директивы `.IF`/`.ENDC` | (case 19/20, expected OK)
        .ASORG 1000
START:  MOV #46, R0
        INC R0
        .END START
