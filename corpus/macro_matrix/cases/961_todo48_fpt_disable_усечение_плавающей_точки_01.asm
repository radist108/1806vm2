; TODO item 48: | `FPT` | disable | Усечение плавающей точки (вместо округления) | (case 1/20, expected OK)
        .ASORG 1000
START:  MOV #2, R0
        INC R0
        .END START
