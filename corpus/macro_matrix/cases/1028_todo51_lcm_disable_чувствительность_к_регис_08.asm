; TODO item 51: | `LCM` | disable | Чувствительность к регистру в условных директивах `.IF IDM`/`.IF DIF` | (case 8/20, expected OK)
        .ASORG 1000
START:  MOV #20, R0
        INC R0
        .END START
