; TODO item 46: | `CDR` | disable | Символы исходного текста в столбцах 73 и далее рассматриваются как комментарий | (case 1/20, expected OK)
        .ASORG 1000
START:  MOV #2, R0
        INC R0
        .END START
