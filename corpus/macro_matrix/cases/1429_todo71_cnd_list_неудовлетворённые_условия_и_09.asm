; TODO item 71: | `CND` | list | Неудовлетворённые условия и директивы `.IF`/`.ENDC` | (case 9/20, expected OK)
        .ASORG 1000
START:  MOV #22, R0
        INC R0
        .END START
