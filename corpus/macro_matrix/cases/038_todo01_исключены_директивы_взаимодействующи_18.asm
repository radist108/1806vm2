; TODO item 1: > Исключены директивы, взаимодействующие с внешними устройствами/файлами (case 18/20, expected OK)
        .ASORG 1000
START:  MOV #44, R0
        INC R0
        .END START
