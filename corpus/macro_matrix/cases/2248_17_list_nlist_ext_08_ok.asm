; Feature: .LIST/.NLIST extended (17_list_nlist_ext) | case 8/20 | expected=OK
        .NLIST ME
        .LIST BIN, BEX, MEB, SYM
START:  MOV #10, R0
        .END START
