; Feature: .LIST/.NLIST extended (17_list_nlist_ext) | case 17/20 | expected=OK
        .NLIST ME
        .LIST BIN, BEX, MEB, SYM
START:  MOV #21, R0
        .END START
