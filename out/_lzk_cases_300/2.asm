M089. Регистровый R0
; m089.asm
START:  MOV R0, R1
        HALT
        .END START
Должна: режим R; поле DD/SS = 0.

M090. Косвенно-регистровый (R0)
; m090.asm
START:  MOV (R0), R1
        HALT
        .END START
Должна: режим (R); поле 10.

M091. Автоинкремент (R0)+
; m091.asm
START:  MOV (R0)+, R1
        HALT
        .END START
Должна: режим (R)+; шаг +2; поле 20.

M092. Косвенно-автоинкремент @(R0)+
; m092.asm
START:  MOV @(R0)+, R1
        HALT
        .END START
Должна: режим @(R)+; шаг +2; поле 30.

M093. Автодекремент -(R0)
; m093.asm
START:  MOV -(R0), R1
        HALT
        .END START
Должна: режим -(R); шаг −2; поле 40.

M094. Косвенно-автодекремент @-(R0)
; m094.asm
START:  MOV @-(R0), R1
        HALT
        .END START
Должна: режим @-(R); шаг −2; поле 50.

M095. Индексный 4(R0)
; m095.asm
START:  MOV 4(R0), R1
        HALT
        .END START
Должна: режим X(R); поле 60 + доп. слово 4.

M096. Косвенно-индексный @4(R0)
; m096.asm
START:  MOV @4(R0), R1
        HALT
        .END START
Должна: режим @X(R); поле 70 + доп. слово 4.

M097. Непосредственный #4
; m097.asm
START:  MOV #4, R1
        HALT
        .END START
Должна: режим #imm; поле 27 + слово 4.

M098. Абсолютный @#001000
; m098.asm
START:  MOV @#001000, R1
        HALT
        .END START
Должна: режим @#addr; поле 37 + слово 001000.

M099. Относительный по метке
; m099.asm
START:  MOV L1, R1
L1:     NOP
        HALT
        .END START
Должна: режим относительный; поле 67 + смещение.

M100. Косвенно-относительный @метка
; m100.asm
START:  MOV @L1, R1
L1:     NOP
        HALT
        .END START
Должна: режим @label; поле 77 + смещение.

M101. PC как базовый
; m101.asm
START:  MOV 4(PC), R0
        HALT
        .END START
Должна: индексный с PC; смещение от следующего слова.

M102. SP как базовый
; m102.asm
START:  MOV 4(SP), R0
        HALT
        .END START
Должна: индексный с SP; SP=R6.

M103. Автоинкремент SP
; m103.asm
START:  MOV (SP)+, R0
        HALT
        .END START
Должна: шаг +2 для SP.

M104. Автодекремент SP
; m104.asm
START:  MOV R0, -(SP)
        HALT
        .END START
Должна: шаг −2 для SP.

M105. Байтовый с нечётным адресом
; m105.asm
START:  MOVB R0, 1(R1)
        HALT
        .END START
Должна: байтовый режим; X=1; смещение 1.

M106. Байтовый с чётным адресом
; m106.asm
START:  MOVB R0, 2(R1)
        HALT
        .END START
Должна: байтовый режим; X=1; смещение 2.

M107. @# vs #
; m107.asm
START:  MOV @#001000, R0
        MOV #001000, R0
        HALT
        .END START
Должна: различать абсолютный и непосредственный.

M108. @(R0) vs (R0)
; m108.asm
START:  MOV @(R0), R1
        MOV (R0), R1
        HALT
        .END START
Должна: различать косвенный и косвенно-регистровый.

M109. X(R0) vs (R0)
; m109.asm
START:  MOV 4(R0), R1
        MOV (R0), R1
        HALT
        .END START
Должна: различать индексный и косвенно-регистровый.

M110. @X(R0) vs X(R0)
; m110.asm
START:  MOV @4(R0), R1
        MOV 4(R0), R1
        HALT
        .END START
Должна: различать косвенно-индексный и индексный.
