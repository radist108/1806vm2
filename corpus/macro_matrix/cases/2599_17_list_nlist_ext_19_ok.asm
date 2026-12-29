; Feature: .LIST/.NLIST extended (17_list_nlist_ext) | case 19/20 | expected=OK
        .NLIST ME
        .LIST BIN, BEX, MEB, SYM
START:  MOV #23, R0
        .END START
