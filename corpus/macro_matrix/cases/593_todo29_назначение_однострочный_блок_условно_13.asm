; TODO item 29: **Назначение**: однострочный блок условной ассамблеи; если `cond` истинно, ассемблируется `statement` (case 13/20, expected OK)
        .ASORG 1000
START:  MOV #32, R0
        INC R0
        .END START
