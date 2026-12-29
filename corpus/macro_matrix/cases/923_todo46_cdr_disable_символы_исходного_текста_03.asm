; TODO item 46: | `CDR` | disable | Символы исходного текста в столбцах 73 и далее рассматриваются как комментарий | (case 3/20, expected OK)
        .ASORG 1000
START:  MOV #6, R0
        INC R0
        .END START
