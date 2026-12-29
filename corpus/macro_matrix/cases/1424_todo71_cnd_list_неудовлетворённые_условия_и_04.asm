; TODO item 71: | `CND` | list | Неудовлетворённые условия и директивы `.IF`/`.ENDC` | (case 4/20, expected OK)
        .ASORG 1000
START:  MOV #10, R0
        INC R0
        .END START
