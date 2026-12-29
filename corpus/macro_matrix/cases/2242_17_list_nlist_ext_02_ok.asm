; Feature: .LIST/.NLIST extended (17_list_nlist_ext) | case 2/20 | expected=OK
        .NLIST ME
        .LIST BIN, BEX, MEB, SYM
START:  MOV #2, R0
        .END START
