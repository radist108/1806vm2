; TODO item 1: > Исключены директивы, взаимодействующие с внешними устройствами/файлами (case 9/20, expected OK)
        .ASORG 1000
START:  MOV #22, R0
        INC R0
        .END START
