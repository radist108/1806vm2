; TODO item 14: **Назначение**: кодирование данных в упакованном формате, по 2 символа на байт (case 17/20, expected OK)
        .ASORG 1000
START:  MOV #42, R0
        INC R0
        .END START
