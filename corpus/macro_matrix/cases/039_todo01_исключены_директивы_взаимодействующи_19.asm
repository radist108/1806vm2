; TODO item 1: > Исключены директивы, взаимодействующие с внешними устройствами/файлами (case 19/20, expected OK)
        .ASORG 1000
START:  MOV #46, R0
        INC R0
        .END START
