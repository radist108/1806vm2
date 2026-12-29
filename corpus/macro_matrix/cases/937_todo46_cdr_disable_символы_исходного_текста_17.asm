; TODO item 46: | `CDR` | disable | Символы исходного текста в столбцах 73 и далее рассматриваются как комментарий | (case 17/20, expected OK)
        .ASORG 1000
START:  MOV #42, R0
        INC R0
        .END START
