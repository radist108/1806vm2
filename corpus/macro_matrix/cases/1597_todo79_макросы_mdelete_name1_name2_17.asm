; TODO item 79: | Макросы | `.MDELETE` | `name1, name2, ...` | (case 17/20, expected OK)
        .ASORG 1000
START:  MOV #42, R0
        INC R0
        .END START
