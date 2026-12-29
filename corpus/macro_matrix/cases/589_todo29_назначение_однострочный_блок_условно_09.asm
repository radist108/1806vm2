; TODO item 29: **Назначение**: однострочный блок условной ассамблеи; если `cond` истинно, ассемблируется `statement` (case 9/20, expected OK)
        .ASORG 1000
START:  MOV #22, R0
        INC R0
        .END START
