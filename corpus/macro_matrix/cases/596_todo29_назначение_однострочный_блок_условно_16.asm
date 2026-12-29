; TODO item 29: **Назначение**: однострочный блок условной ассамблеи; если `cond` истинно, ассемблируется `statement` (case 16/20, expected OK)
        .ASORG 1000
START:  MOV #40, R0
        INC R0
        .END START
