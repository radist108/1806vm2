; Feature: .LIST/.NLIST extended (17_list_nlist_ext) | case 12/20 | expected=OK
        .NLIST ME
        .LIST BIN, BEX, MEB, SYM
START:  MOV #14, R0
        .END START
