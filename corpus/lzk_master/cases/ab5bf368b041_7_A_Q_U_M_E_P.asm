M221. Код A
; m221.asm
START:  MOV #1, #2
        HALT
        .END START
Должна: ошибка A (недопустимый аргумент).

M222. Код Q
; m222.asm
START:  MOV ()+, R1
        HALT
        .END START
Должна: ошибка Q (недопустимый операнд).

M223. Код U
; m223.asm
START:  BR UNKNOWN
        HALT
        .END START
Должна: ошибка U (неопределённый символ).

M224. Код M
; m224.asm
L1:     NOP
L1:     NOP
        HALT
        .END START
Должна: ошибка M (повторное определение).

M225. Код E
; m225.asm
START:  HALT
Должна: ошибка E (нет .END).

M226. Код P
; m226.asm
        .PSECT S1, REL
L1:     NOP
        .PSECT S2, REL
        .WORD L1
        .END START
Должна: ошибка P (секция).

M227. Неверный регистр
; m227.asm
START:  MOV R8, R1
        HALT
        .END START
Должна: ошибка A/Q.

M228. Неизвестная команда
; m228.asm
START:  UNKNOWN_CMD
        HALT
        .END START
Должна: ошибка unknown mnemonic.

M229. Неизвестная директива
; m229.asm
START:  .UNKNOWN 1
        HALT
        .END START
Должна: ошибка неизвестной директивы.

M230. Ошибка в условии .IF
; m230.asm
START:  .IF 1/0
        .WORD 1
        .ENDC
        HALT
        .END START
Должна: ошибка деления на 0.

M231. Неопределённый в .IF
; m231.asm
START:  .IF UNKNOWN
        .WORD 1
        .ENDC
        HALT
        .END START
Должна: ошибка U.

M232. .END в начале
; m232.asm
        .END START
START:  HALT
Должна: ошибка U/E.

M233. Два .END
; m233.asm
START:  HALT
        .END START
        .END START
Должна: второй игнорируется/ошибка.

M234. Пустой файл
; m234.asm
(пустой)
Должна: ошибка E.

M235. Только комментарии
; m235.asm
; комментарий
Должна: ошибка E.

M236. .IF без .ENDC
; m236.asm
START:  .IF 1
        .WORD 1
        .HALT
        .END START
Должна: ошибка отсутствия .ENDC.

M237. .ELSE без .IF
; m237.asm
START:  .ELSE
        .WORD 1
        .ENDC
        .HALT
        .END START
Должна: ошибка.

M238. .ENDC без .IF
; m238.asm
START:  .ENDC
        .HALT
        .END START
Должна: ошибка.

M239. .ENDM вне .MACRO
; m239.asm
START:  .ENDM
        .HALT
        .END START
Должна: ошибка.

M240. .ENDR вне .REPT
; m240.asm
START:  .ENDR
        .HALT
        .END START
Должна: ошибка.

M241. .MEXIT вне макроса
; m241.asm
START:  .MEXIT
        .HALT
        .END START
Должна: ошибка.

M242. .IFDEF с директивой
; m242.asm
START:  .IFDEF .WORD
        .WORD 1
        .ENDC
        .HALT
        .END START
Должна: подавлено/ошибка.

M243. .IFDEF с числом
; m243.asm
START:  .IFDEF 5
        .WORD 1
        .ENDC
        .HALT
        .END START
Должна: подавлено/ошибка.

M244. .IFDEF с регистром
; m244.asm
START:  .IFDEF R0
        .WORD 1
        .ENDC
        .HALT
        .END START
Должна: подавлено/ошибка.

M245. Незакрытая строка
; m245.asm
START:  .ASCIIZ "UNCLOSED
        HALT
        .END START
Должна: ошибка [E] unterminated string.

M246. Восьмеричная 8 в MOV
; m246.asm
START:  MOV #000008, R0
        HALT
        .END START
Должна: [E] invalid octal digit.

M247. Восьмеричная 9 в MOV
; m247.asm
START:  MOV #000009, R0
        HALT
        .END START
Должна: [E] invalid octal digit.

M248. ADC с двумя операндами
; m248.asm
START:  ADC R0, R1
        HALT
        .END START
Должна: ошибка (однооперандная).

M249. SBC с двумя операндами
; m249.asm
START:  SBC R0, R1
        HALT
        .END START
Должна: ошибка (однооперандная).

M250. XOR #imm
; m250.asm
START:  XOR #1, R0
        HALT
        .END START
Должна: ошибка (R должен быть регистром).

M251. MUL с нечётным R
; m251.asm
START:  MUL R1, R2
        HALT
        .END START
Должна: ошибка (R нечётен).

M252. DIV с нечётным R
; m252.asm
START:  DIV R1, R2
        HALT
        .END START
Должна: ошибка (R нечётен).

M253. ASH с #imm в R
; m253.asm
START:  ASH #0, R2
        HALT
        .END START
Должна: ошибка (R не может быть #imm).

M254. ASHC с #imm в R
; m254.asm
START:  ASHC #0, R2
        HALT
        .END START
Должна: ошибка (R не может быть #imm).

M255. CLRB #1
; m255.asm
START:  CLRB #1
        HALT
        .END START
Должна: ошибка (байтовая с #imm в приёмнике).

M256. MOVB #1, #2
; m256.asm
START:  MOVB #1, #2
        HALT
        .END START
Должна: ошибка (#imm только для SS).

M257. MFPS #1
; m257.asm
START:  MFPS #1
        HALT
        .END START
Должна: ошибка (DD не может быть #imm).

M258. CLC R0
; m258.asm
START:  CLC R0
        HALT
        .END START
Должна: ошибка (PSW-команда без операндов).

M259. HALT R0
; m259.asm
START:  HALT R0
        HALT
        .END START
Должна: ошибка (HALT без операндов).

M260. NOP R0
; m260.asm
START:  NOP R0
        HALT
        .END START
Должна: ошибка (NOP без операндов).

M261. RESET R0
; m261.asm
START:  RESET R0
        HALT
        .END START
Должна: ошибка (RESET без операндов).

M262. ПУСК 4
; m262.asm
START:  ПУСК 4
        HALT
        .END START
Должна: ошибка (вариант вне 0..3).

M263. ЧПТ R0
; m263.asm
START:  ЧПТ R0
        HALT
        .END START
Должна: ошибка (спецкоманда без операндов).

M264. JSR #1, SUB1
; m264.asm
START:  JSR #1, SUB1
        HALT
SUB1:   RTS R5
        .END START
Должна: ошибка (R не может быть #imm).

M265. RTS #1
; m265.asm
START:  RTS #1
        HALT
        .END START
Должна: ошибка (R не может быть #imm).

M266. MARK 1+2
; m266.asm
START:  MARK 1+2
        HALT
        .END START
Должна: допустимо (выражение в NN).

M267. .BLKW -1
; m267.asm
START:  .BLKW -1
        HALT
        .END START
Должна: ошибка (отрицательная длина).

M268. .BLKB -1
; m268.asm
START:  .BLKB -1
        HALT
        .END START
Должна: ошибка.

M269. .WORD пустой
; m269.asm
START:  .WORD
        HALT
        .END START
Должна: ошибка/0.

M270. .BYTE пустой
; m270.asm
START:  .BYTE
        HALT
        .END START
Должна: ошибка/0.
