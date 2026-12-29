; TODO item 29: **Назначение**: однострочный блок условной ассамблеи; если `cond` истинно, ассемблируется `statement` (case 18/20, expected OK)
        .ASORG 1000
START:  MOV #44, R0
        INC R0
        .END START
