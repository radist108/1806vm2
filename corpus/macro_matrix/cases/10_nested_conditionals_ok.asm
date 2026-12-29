A = 1
B = 0
.IF A
    .IF B
        CLR R0
    .IFF
        INC R0
    .ENDC
.ENDC
.END
