; TODO item 51: | `LCM` | disable | Чувствительность к регистру в условных директивах `.IF IDM`/`.IF DIF` | (case 4/20, expected OK)
        .ASORG 1000
START:  MOV #10, R0
        INC R0
        .END START
