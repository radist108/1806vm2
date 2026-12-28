=====================================================================
ПОЛНЫЙ НАБОР ТЕСТОВ MACRO-11 ДЛЯ 1806ВМ2
С ПОПРАВКАМИ ПО ТАБЛИЦЕ КОМАНД
T01–T58 + LZK-01…LZK-500
Без прерываний, файловой системы, внешних устройств
=====================================================================

ПОПРАВКИ, УЧТЁННЫЕ В ТЕСТАХ:
1. MUL/DIV/ASH/ASHC имеют формат R, SS (R — первый, чётный).
   ASH #0/#32/#-1, R2 и MUL/DIV #2, R2 — ОШИБКА (R не может быть #imm).
2. Спецкоманды ПУСК..ЗКСП — диапазоны кодов 000010–000037;
   запись "ПУСК 0..3" — соглашение: номер варианта → код диапазона.
3. .RADIX, .PSECT, .CSECT, .DSECT, .ENABL, .DSABL, .ERROR, .WARN,
   .REM, .TITLE, .SBTTL, .IDENT, .LIST, .NLIST, .PAGE — директивы
   ассемблера, НЕ команды 1806ВМ2 (помечены как DIR).
4. Негативные тесты (ADC/SBC с двумя, XOR #imm, MOV #X,#Y,
   байтовая с #imm, MFPS #imm, CLC с операндом, HALT с операндом)
   — корректны как проверки ОТКАЗА.
5. Прерывания (EMT/TRAP/IOT/BPT/RTI/RTT) исключены по требованию.

---------------------------------------------------------------------
ЧАСТЬ I. БАЗОВЫЕ ТЕСТЫ T01–T58
---------------------------------------------------------------------

T01. МИНИМАЛЬНАЯ ПРОГРАММА
; T01.asm
START:  HALT
        .END START
Ожидание: 000000=001000, 000002=000340, 001000=000000.
Проверяет: запуск, вектор сброса, HALT, .END с меткой.

T02. РЕГИСТРЫ И МНЕМОНИКИ
; T02.asm
START:  MOV R0, R1
        mov r0, r1
        Mov R0, R1
        MOV SP, PC
        .END START
Ожидание: три эквивалентных MOV; SP=R6, PC=R7.

T03. МЕТКИ И ЛОКАЛЬНЫЕ МЕТКИ
; T03.asm
START:  BR LONGNAME123
LONGNAME123: NOP
1$:     NOP
        BR 1$
        .END START
Ожидание: LONGNAME123 = LONGNA (первые 6); 1$ локальная.

T04. КОММЕНТАРИИ И ПУСТЫЕ СТРОКИ
; T04.asm
; комментарий в начале
START:  NOP     ; комментарий после
        .ASCIZ "A;B"
        .WORD 1 ! 0
        .END START
Ожидание: ';' в кавычках — не комментарий; '!' — отрицание.

T05. ЛИТЕРАЛЫ
; T05.asm
        .WORD 10, 120., ^D10, ^X0A, ^O12, -1, 000010
        .WORD 000008
        .END START
Ожидание: эквивалентные 10; 000008 — ошибка.

T06. СТРОКИ И СИМВОЛЫ
; T06.asm
        .ASCIIZ "ABC"
        .ASCII 'A'
        .ASCIIZ ""
        .END START
Ожидание: "ABC",0; 'A'; пустая строка → 0.

T07. УГЛОВЫЕ СКОБКИ
; T07.asm
        .WORD <1+2>
        .WORD <2+3*4>
        .END START
Ожидание: 3; 20 (слева направо).

T08. АРИФМЕТИКА БЕЗ ПРИОРИТЕТОВ
; T08.asm
        .WORD 2+3*4
        .WORD <2+3>*4
        .END START
Ожидание: 20; 20.

T09. ПОБИТОВЫЕ И СДВИГИ
; T09.asm
        .WORD 1&3, 1|2, 3^1
        .WORD 1<<3, 8>>1
        .END START
Ожидание: 1, 3, 2; 8, 4 (если сдвиги заявлены).

T10. СИМВОЛЫ И РАЗНОСТЬ АДРЕСОВ
; T10.asm
        .WORD L2-L1
L1:     .WORD 0
L2:     .WORD .
        .WORD UNKNOWN
        .END START
Ожидание: разность; '.'; U для UNKNOWN.

T11. ПЕРЕПОЛНЕНИЕ И ОШИБКИ
; T11.asm
        .WORD 177777+1
        .WORD 1/0
        .WORD 1 2
        .END START
Ожидание: переполнение; деление на 0; A/Q.

T12. ДИРЕКТИВА ORG
; T12.asm
        ORG 001000
START:  NOP
        ORG 002000
        NOP
        ORG 000400
        NOP
        .END START
Ожидание: адреса 001000, 002000, 000400.

T13. .WORD/.BYTE
; T13.asm
        .WORD 1, 2, -1, L1
L1:     .BYTE 1, 2, 3
        .BYTE "AB"
        .END START
Ожидание: список, отрицательные, выражения, чётность.

T14. .ASCIZ/.ASCII
; T14.asm
        .ASCIIZ "AB"
        .ASCII "CD"
        .ASCIIZ ""
        .END START
Ожидание: "AB",0; "CD"; 0.

T15. .BLKW/.BLKB
; T15.asm
        .BLKW 4
        .BLKB 3
        .BLKW 0
        .END START
Ожидание: 4 слова; 3 байта; 0.

T16. .EVEN/.ODD
; T16.asm
        .BYTE 1
        .EVEN
        .WORD 2
        .ODD
        .BYTE 3
        .END START
Ожидание: выравнивание.

T17. .EQU
; T17.asm
N       .EQU 5
N       .EQU 6
        .WORD N
        .END START
Ожидание: первое N=5; повторное — M.

T18. .SET/.ASSIGN
; T18.asm
N       .SET 5
        .WORD N
N       .SET 6
        .WORD N
        .END START
Ожидание: 5, затем 6.

T19. УСЛОВНАЯ СБОРКА
; T19.asm
        .IFDEF FOO
        .WORD 1
        .ELSE
        .WORD 2
        .ENDC
        .IF 0
        .WORD 3
        .ENDC
        .END START
Ожидание: ложная ветвь .WORD 2; .IF 0 — подавлено.

T20. .MACRO/.ENDM БАЗОВЫЕ
; T20.asm
        .MACRO NOP2
        NOP
        NOP
        .ENDM
START:  NOP2
        .END START
Ожидание: два NOP.

T21. МАКРОСЫ: ПАРАМЕТРЫ
; T21.asm
        .MACRO LOAD X
        MOV #\X, R0
        .ENDM
START:  LOAD 5
        LOAD 10
        .END START
Ожидание: MOV #5,R0; MOV #10,R0.

T22. МАКРОСЫ: ЛОКАЛЬНЫЕ МЕТКИ
; T22.asm
        .MACRO DELAY
1$:     SOB R4, 1$
        .ENDM
START:  DELAY
        DELAY
        .END START
Ожидание: уникальные 1$ при каждом вызове.

T23. МАКРОСЫ: АРГУМЕНТЫ
; T23.asm
        .MACRO M A, B
        .WORD \A, \B
        .ENDM
START:  M <1,2>, 3
        M , 4
        .END START
Ожидание: <1,2> как один аргумент; пустой аргумент.

T24. .REPT/.ENDR, .IRP/.IRPC, .MEXIT
; T24.asm
        .REPT 3
        NOP
        .ENDR
        .IRP X,<1,2,3>
        .WORD \X
        .ENDR
        .END START
Ожидание: 3 NOP; .WORD 1,2,3.

T25. .NARG/.NCHR/.NTYPE
; T25.asm
        .MACRO M A
        .WORD .NARG
        .WORD .NCHR A
        .ENDM
START:  M ABC
        .END START
Ожидание: число аргументов; длина; тип.

T26. ОДНООПЕРАНДНЫЕ СЛОВНЫЕ
; T26.asm
START:  CLR R0
        COM R1
        INC R2
        DEC R3
        NEG R4
        ADC R5
        SBC R0
        TST R1
        ROR R2
        ROL R3
        ASR R4
        ASL R5
        SXT R0
        SWAB R1
        MFPS R2
        MTPS R3
        .END START
Ожидание: коды по таблице; DD; размер.

T27. ОДНООПЕРАНДНЫЕ БАЙТОВЫЕ
; T27.asm
START:  CLRB R0
        COMB R1
        INCB R2
        DECB R3
        NEGB R4
        ADCB R5
        SBCB R0
        TSTB R1
        RORB R2
        ROLB R3
        ASRB R4
        ASLB R5
        .END START
Ожидание: X=1; размер.

T28. ДВУХОПЕРАНДНЫЕ СЛОВНЫЕ
; T28.asm
START:  MOV R0, R1
        CMP R0, R1
        BIT R0, R1
        BIC R0, R1
        BIS R0, R1
        ADD R0, R1
        SUB R0, R1
        XOR R0, R1
        .END START
Ожидание: SS/DD; порядок; размер.

T29. ДВУХОПЕРАНДНЫЕ БАЙТОВЫЕ
; T29.asm
START:  MOVB R0, R1
        CMPB R0, R1
        BITB R0, R1
        BICB R0, R1
        BISB R0, R1
        .END START
Ожидание: X=1; порядок; размер.

T30. ПЕРЕХОДЫ
; T30.asm
START:  BR L1
        BNE L1
        BEQ L1
        BPL L1
        BMI L1
        BVC L1
        BVS L1
        BCC L1
        BCS L1
        BGE L1
        BLT L1
        BGT L1
        BLE L1
        BHI L1
        BLOS L1
L1:     NOP
        .END START
Ожидание: смещения; границы; нечётные — ошибка.

T31. ПОДПРОГРАММЫ
; T31.asm
START:  JMP L1
        JSR R5, SUB1
        RTS R5
SUB1:   NOP
        RTS R5
L1:     MARK 0
        SOB R4, START
        .END START
Ожидание: поля регистров; диапазон SOB; 0 итераций.

T32. СПЕЦ И PSW
; T32.asm
START:  HALT
        WAIT
        RESET
        NOP
        CLN
        CLZ
        CLV
        CLC
        CCC
        SEN
        SEZ
        SEV
        SEC
        SCC
        .END START
Ожидание: коды по таблице; без операндов.

T33. MUL/DIV/ASH/ASHC (ПОПРАВЛЕНО)
; T33.asm
START:  MUL R0, R2      ; 070RSS: R=0, SS=R2
        DIV R0, R2      ; 071RSS: R=0, SS=R2
        ASH R0, R2      ; 072RSS: R=0, SS=R2
        ASHC R0, R2     ; 073RSS: R=0, SS=R2
        .END START
Ожидание: коды 070/071/072/073; R — первый, чётный;
SS — второй. #imm в позиции R — ошибка.

T34. СПЕЦКОМАНДЫ 1806ВМ2 (ПОПРАВЛЕНО)
; T34.asm
START:  ПУСК            ; код 000010 (вариант 0)
        ШАГ             ; код 000014 (вариант 0)
        ЧПТ             ; код 000020 (вариант 0)
        ЧЧП             ; код 000021
        ЧКСК            ; код 000022 (вариант 0)
        ЧКСП            ; код 000024 (вариант 0)
        ЗЧП             ; код 000031
        ЗКСК            ; код 000032 (вариант 0)
        ЗКСП            ; код 000034 (вариант 0)
        .END START
Ожидание: коды 000010–000037 по таблице.
Соглашение: "ПУСК N" (N=0..3) → код диапазона 000010+N.

T35. НЕДОПУСТИМЫЕ СОЧЕТАНИЯ
; T35.asm
START:  CLRB #1
        MUL R0, R1
        XOR #1, R0
        MOV #1, #2
        BR 1
        .END START
Ожидание: ошибки для каждого.

T36. РЕЖИМЫ АДРЕСАЦИИ: БАЗОВЫЕ
; T36.asm
START:  MOV R0, R1
        MOV (R0), R1
        MOV (R0)+, R1
        MOV @(R0)+, R1
        MOV -(R0), R1
        MOV @-(R0), R1
        MOV 4(R0), R1
        MOV @4(R0), R1
        MOV #4, R1
        MOV @#001000, R1
        MOV L1, R1
L1:     NOP
        .END START
Ожидание: коды режимов; размеры; доп. слова.

T37. РЕЖИМЫ: ШАГ И SP/PC
; T37.asm
START:  MOV (SP)+, R0
        MOV R0, -(SP)
        MOV (PC)+, R0
        MOV R0, -(PC)
        .END START
Ожидание: шаг +2/−2; SP/PC как обычные регистры.

T38. РЕЖИМЫ: ОТНОСИТЕЛЬНЫЕ И ГРАНИЦЫ
; T38.asm
START:  BR L1
        MOV L1, R0
        MOV @L1, R0
L1:     NOP
        .END START
Ожидание: смещение от следующего слова; границы; нечётные — ошибка.

T39. РЕЖИМЫ: НЕОДНОЗНАЧНОСТИ И ЧЁТНОСТЬ
; T39.asm
START:  MOV @#001000, R0
        MOV #001000, R0
        MOV @(R0), R1
        MOV (R0), R1
        MOV 4(R0), R1
        MOV @4(R0), R1
        .END START
Ожидание: различение; чётность.

T40. ГЕНЕРАЦИЯ: РАЗМЕР И ПОРЯДОК
; T40.asm
START:  MOV #1, R0
        MOV #1, @#001000
        MOV 4(R0), @4(R1)
        .END START
Ожидание: 1/2/3 слова; SS затем DD.

T41. ДВА ПРОХОДА: МЕТКИ ВПЕРЁД
; T41.asm
START:  BR L1
        .WORD L1
        .WORD L1-L0
L0:     NOP
L1:     NOP
        .END START
Ожидание: стабилизация размеров; смещения.

T42. ДВА ПРОХОДА: U/M
; T42.asm
START:  BR UNKNOWN
L1:     NOP
L1:     NOP
        .END START
Ожидание: U для UNKNOWN; M для L1.

T43. ПЕРЕМЕЩАЕМОСТЬ И СЕКЦИИ (DIR)
; T43.asm
        .PSECT CODE, ABS
START:  NOP
        .WORD L1
L1:     NOP
        .END START
Ожидание: атрибуты; разность адресов; секции.
ПРИМЕЧАНИЕ: .PSECT — директива ассемблера, не команда 1806ВМ2.

T44. БОЛЬШИЕ ПРОГРАММЫ: МАСШТАБИРУЕМОСТЬ
; T44.asm — N строк NOP (10K/100K/1M)
START:  NOP
        .END START
Ожидание: время/память; пределы; детерминизм.

T45. БОЛЬШИЕ ПРОГРАММЫ: МАКРОБИБЛИОТЕКИ
; T45.asm — N макросов, M вызовов
        .MACRO M1
        NOP
        .ENDM
START:  M1
        .END START
Ожидание: массовые вызовы; уникальные метки.

T46. БОЛЬШИЕ ПРОГРАММЫ: УСЛОВНАЯ СБОРКА И СТРУКТУРЫ
; T46.asm
        .IF 1
        .IF 1
        .WORD 1
        .ENDC
        .ENDC
        .BLKW 100
        .ASCIIZ "LONG STRING ..."
        .END START
Ожидание: вложенность; подавление; большие таблицы.

T47. ОБРАЗ ПАМЯТИ И ДАМП
; T47.asm
START:  MOV #001234, R0
        HALT
        .END START
Ожидание: ML/ST; addr>>1; восьмеричный дамп; Intel HEX.

T48. ЛИСТИНГ: ФОРМАТ И СОДЕРЖАНИЕ
; T48.asm
START:  MOV #1, R0
        HALT
        .END START
Ожидание: адрес/код/мнемоника/строка; доп. слова; ошибки; стабильность.

T49. ЛИСТИНГ: ЗАГОЛОВОК, СЕКЦИИ, УПРАВЛЕНИЕ (DIR)
; T49.asm
        .TITLE "T49"
        .SBTTL "SUB"
START:  NOP
        .END START
Ожидание: заголовок; секции; .LIST/.NLIST; пустой листинг.
ПРИМЕЧАНИЕ: директивы ассемблера, не команды 1806ВМ2.

T50. ДИАГНОСТИКА: КОДЫ И ФОРМАТ
; T50.asm
START:  .WORD 000008
        MOV #1, #2
        BR UNKNOWN
        .END START
Ожидание: A/Q/U/M/E/P; строка/позиция; продолжение; счётчики.

T51. ДИАГНОСТИКА: СПЕЦИФИКА 1806ВМ2 (ПОПРАВЛЕНО)
; T51.asm
START:  ПУСК 9          ; вариант вне диапазона 0..3
        CLRB #1
        MUL R0, R1      ; R=0 чётен; SS=R1; допустимо
        .END START
Ожидание: ошибка для ПУСК 9; CLRB #1 — ошибка;
MUL R0, R1 — допустимо (R=0, SS=R1) или ошибка по SS-режиму.

T52. ПРИЁМКА: МИНИМАЛЬНАЯ И КОМАНДЫ
; T52.asm
START:  CLR R0
        MOV R0, R1
        HALT
        .END START
Ожидание: соответствие таблице команд; X=1; размеры.

T53. ПРИЁМКА: ОШИБКИ И ГРАНИЦЫ
; T53.asm
START:  .WORD 000008
        CLRB #1
        MUL R0, R1
        BR 1
        .END START
Ожидание: ошибки с корректными кодами.

T54. ПРИЁМКА: МАКРОСЫ И УСЛОВНАЯ СБОРКА
; T54.asm
        .MACRO M X
        NOP
        .ENDM
        .IF 1
START:  M 1
        .ENDC
        .END START
Ожидание: развёртка; локальные метки; вложенность.

T55. ПРИЁМКА: ORG, МЕТКИ, ОБРАЗ, ЛИСТИНГ, ДАМП
; T55.asm
        ORG 001000
START:  MOV #001234, R0
        BR L1
L1:     HALT
        .END START
Ожидание: всё вместе.

T56. КОМАНДНАЯ СТРОКА И ИЗОЛЯЦИЯ
Обвязка: аргументы, коды возврата, stdout/stderr,
два запуска, параллельность.

T57. ДЕТЕРМИНИРОВАННОСТЬ
Обвязка: два запуска, хеш образа/листинга/символов.

T58. УСТОЙЧИВОСТЬ К ПЛОХОМУ ВВОДУ
; T58.asm
START:  .ASCIIZ "UNCLOSED
        NOP
        .END START
Ожидание: диагностика, не падение.

---------------------------------------------------------------------
ЧАСТЬ II. LZK-01…LZK-500 (С ПОПРАВКАМИ)
---------------------------------------------------------------------

LZK-01. МИНИМАЛЬНАЯ ПРОГРАММА
START:  HALT
        .END START

LZK-02. РЕГИСТРЫ: ВЕРХНИЙ РЕГИСТР
START:  MOV R0, R1
        ADD R2, R3
        CLR R4
        HALT
        .END START

LZK-03. РЕГИСТРЫ: НИЖНИЙ РЕГИСТР
START:  mov r0, r1
        add r2, r3
        clr r4
        halt
        .end start

LZK-04. РЕГИСТРЫ: СМЕШАННЫЙ РЕГИСТР
START:  Mov R0, r1
        aDd r2, R3
        Clr R4
        Halt
        .End Start

LZK-05. SP И PC КАК СИНОНИМЫ
START:  MOV SP, PC
        MOV R6, R7
        HALT
        .END START

LZK-06. МЕТКА ДЛИНОЙ 6 СИМВОЛОВ
START:  BR L12345
L12345: NOP
        HALT
        .END START

LZK-07. МЕТКА ДЛИНОЙ 7 СИМВОЛОВ
START:  BR L123456
L123456: NOP
        HALT
        .END START

LZK-08. МЕТКА С ЦИФРОЙ В НАЧАЛЕ
START:  BR 1L
1L:     NOP
        HALT
        .END START

LZK-09. ЛОКАЛЬНАЯ МЕТКА 1$
START:  NOP
1$:     NOP
        BR 1$
        HALT
        .END START

LZK-10. ЛОКАЛЬНЫЕ МЕТКИ 1$..9$
START:  NOP
1$:     NOP
2$:     NOP
3$:     NOP
4$:     NOP
5$:     NOP
6$:     NOP
7$:     NOP
8$:     NOP
9$:     NOP
        HALT
        .END START

LZK-11. ПОВТОР ЛОКАЛЬНОЙ МЕТКИ В РАЗНЫХ ОБЛАСТЯХ
START:  NOP
1$:     NOP
        BR 1$
        NOP
1$:     NOP
        BR 1$
        HALT
        .END START

LZK-12. КОММЕНТАРИЙ В НАЧАЛЕ СТРОКИ
; комментарий
START:  NOP
        HALT
        .END START

LZK-13. КОММЕНТАРИЙ ПОСЛЕ ОПЕРАНДОВ
START:  MOV R0, R1 ; комментарий
        HALT
        .END START

LZK-14. ';' ВНУТРИ КАВЫЧЕК
START:  .ASCIIZ "A;B"
        HALT
        .END START

LZK-15. '!' В ВЫРАЖЕНИИ
START:  .WORD 1 ! 0
        .WORD !0
        .WORD !1
        HALT
        .END START

LZK-16. ПУСТЫЕ СТРОКИ
START:  NOP

        HALT

        .END START

LZK-17. СТРОКА ТОЛЬКО С КОММЕНТАРИЕМ
;
; комментарий
START:  NOP
        HALT
        .END START

LZK-18. СТРОКА ТОЛЬКО С МЕТКОЙ
START:
        NOP
        HALT
        .END START

LZK-19. ВОСЬМЕРИЧНЫЙ ЛИТЕРАЛ
START:  MOV #10, R0
        MOV #177777, R1
        HALT
        .END START

LZK-20. ДЕСЯТИЧНЫЙ ЛИТЕРАЛ С ТОЧКОЙ
START:  MOV #10., R0
        MOV #120., R1
        HALT
        .END START

LZK-21. ^D ЛИТЕРАЛ
START:  MOV #^D10, R0
        MOV #^D120, R1
        HALT
        .END START

LZK-22. ^X ЛИТЕРАЛ
START:  MOV #^X0A, R0
        MOV #^XFF, R1
        HALT
        .END START

LZK-23. ^O ЛИТЕРАЛ
START:  MOV #^O12, R0
        MOV #^O177777, R1
        HALT
        .END START

LZK-24. ВЕДУЩИЕ НУЛИ
START:  MOV #000010, R0
        MOV #000001, R1
        HALT
        .END START

LZK-25. ОТРИЦАТЕЛЬНЫЙ ЛИТЕРАЛ
START:  MOV #-1, R0
        MOV #-10, R1
        HALT
        .END START

LZK-26. ОШИБКА: ВОСЬМЕРИЧНАЯ 8
START:  MOV #000008, R0
        HALT
        .END START

LZK-27. ОШИБКА: ВОСЬМЕРИЧНАЯ 9
START:  MOV #000009, R0
        HALT
        .END START

LZK-28. ПЕРЕПОЛНЕНИЕ ЛИТЕРАЛА
START:  MOV #200000, R0
        HALT
        .END START

LZK-29. СТРОКА В КАВЫЧКАХ
START:  .ASCIIZ "ABC"
        HALT
        .END START

LZK-30. СИМВОЛЬНАЯ КОНСТАНТА
START:  .BYTE 'A'
        HALT
        .END START

LZK-31. ПУСТАЯ СТРОКА
START:  .ASCIIZ ""
        HALT
        .END START

LZK-32. ЭКРАНИРОВАНИЕ В СТРОКЕ
START:  .ASCIIZ "A""B"
        HALT
        .END START

LZK-33. УГЛОВЫЕ СКОБКИ В ВЫРАЖЕНИИ
START:  .WORD <1+2>
        HALT
        .END START

LZK-34. ВЛОЖЕННЫЕ УГЛОВЫЕ СКОБКИ
START:  .WORD <<1+2>*3>
        HALT
        .END START

LZK-35. АРИФМЕТИКА БЕЗ ПРИОРИТЕТОВ
START:  .WORD 2+3*4
        .WORD 2*3+4
        HALT
        .END START

LZK-36. УНАРНЫЙ МИНУС
START:  .WORD -5
        .WORD -<2+3>
        HALT
        .END START

LZK-37. СКОБКИ КРУГЛЫЕ В ВЫРАЖЕНИИ
START:  .WORD (1+2)
        HALT
        .END START

LZK-38. ПОБИТОВОЕ И
START:  .WORD 1&3
        .WORD 7&3
        HALT
        .END START

LZK-39. ПОБИТОВОЕ ИЛИ
START:  .WORD 1|2
        .WORD 4|1
        HALT
        .END START

LZK-40. ИСКЛЮЧАЮЩЕЕ ИЛИ
START:  .WORD 3^1
        .WORD 7^3
        HALT
        .END START

LZK-41. СДВИГ ВЛЕВО
START:  .WORD 1<<3
        .WORD 2<<2
        HALT
        .END START

LZK-42. СДВИГ ВПРАВО
START:  .WORD 8>>1
        .WORD 16>>2
        HALT
        .END START

LZK-43. ДЕЛЕНИЕ НА НОЛЬ
START:  .WORD 1/0
        HALT
        .END START

LZK-44. ПУСТОЕ ВЫРАЖЕНИЕ
START:  .WORD
        .WORD 1
        HALT
        .END START

LZK-45. ЛИШНИЕ ОПЕРАТОРЫ В ВЫРАЖЕНИИ
START:  .WORD 1 2
        HALT
        .END START

LZK-46. МЕТКА ВПЕРЁД В ВЫРАЖЕНИИ
START:  .WORD L1
        .WORD L1-START
L1:     NOP
        HALT
        .END START

LZK-47. НЕОПРЕДЕЛЁННЫЙ СИМВОЛ
START:  .WORD UNKNOWN
        HALT
        .END START

LZK-48. ПОВТОРНОЕ ОПРЕДЕЛЕНИЕ СИМВОЛА
L1:     NOP
L1:     NOP
        HALT
        .END START

LZK-49. ТЕКУЩИЙ СЧЁТЧИК '.'
START:  .WORD .
        .WORD .-START
        HALT
        .END START

LZK-50. ДИРЕКТИВА ORG
        ORG 001000
START:  NOP
        ORG 002000
        NOP
        ORG 000400
        NOP
        .END START

LZK-51. ORG НАЗАД
        ORG 002000
START:  NOP
        ORG 001000
        NOP
        ORG 002000
        NOP
        .END START

LZK-52. ORG ЗА ГРАНИЦЫ ПЗУ
        ORG 040000
START:  NOP
        .END START

LZK-53. ORG В ОЗУ
        ORG 040000
START:  NOP
        .END START

LZK-54. ORG ЗА ОЗУ
        ORG 050000
START:  NOP
        .END START

LZK-55. ПОВТОРНЫЙ ORG
        ORG 001000
START:  ORG 001000
        NOP
        .END START

LZK-56. .WORD СПИСОК
START:  .WORD 1, 2, 3, 4
        HALT
        .END START

LZK-57. .WORD ОТРИЦАТЕЛЬНЫЕ
START:  .WORD -1, -2, -10
        HALT
        .END START

LZK-58. .WORD ВЫРАЖЕНИЯ
START:  .WORD 1+2, 3*4, <1+2>*3
        HALT
        .END START

LZK-59. .WORD С МЕТКОЙ
START:  .WORD L1
L1:     NOP
        HALT
        .END START

LZK-60. .WORD ПУСТОЙ СПИСОК
START:  .WORD
        HALT
        .END START

LZK-61. .BYTE ОДИН
START:  .BYTE 1
        HALT
        .END START

LZK-62. .BYTE СПИСОК
START:  .BYTE 1, 2, 3
        HALT
        .END START

LZK-63. .BYTE СТРОКА
START:  .BYTE "AB"
        HALT
        .END START

LZK-64. .BYTE ЧЁТНОСТЬ
START:  .BYTE 1
        .BYTE 2
        .BYTE 3
        HALT
        .END START

LZK-65. .ASCIIZ
START:  .ASCIIZ "AB"
        HALT
        .END START

LZK-66. .ASCII
START:  .ASCII "AB"
        HALT
        .END START

LZK-67. .ASCIIZ ПУСТАЯ
START:  .ASCIIZ ""
        HALT
        .END START

LZK-68. .ASCIIZ СПЕЦСИМВОЛЫ
START:  .ASCIIZ "A;B"
        HALT
        .END START

LZK-69. .BLKW
START:  .BLKW 4
        HALT
        .END START

LZK-70. .BLKB
START:  .BLKB 3
        HALT
        .END START

LZK-71. .BLKW 0
START:  .BLKW 0
        HALT
        .END START

LZK-72. .BLKW ОТРИЦАТЕЛЬНАЯ ДЛИНА
START:  .BLKW -1
        HALT
        .END START

LZK-73. .EVEN
START:  .BYTE 1
        .EVEN
        .WORD 2
        HALT
        .END START

LZK-74. .ODD
START:  .EVEN
        .ODD
        .BYTE 1
        HALT
        .END START

LZK-75. .EVEN НА ВЫРОВНЕННОМ
START:  .EVEN
        .EVEN
        NOP
        HALT
        .END START

LZK-76. .EQU
N       .EQU 5
START:  .WORD N
        HALT
        .END START

LZK-77. .EQU ПОВТОРНОЕ
N       .EQU 5
N       .EQU 6
START:  .WORD N
        HALT
        .END START

LZK-78. .EQU ДО ОПРЕДЕЛЕНИЯ
START:  .WORD N
N       .EQU 5
        HALT
        .END START

LZK-79. .EQU ВЫРАЖЕНИЕ
A       .EQU 2
B       .EQU A+3
START:  .WORD B
        HALT
        .END START

LZK-80. .SET
N       .SET 5
START:  .WORD N
N       .SET 6
        .WORD N
        HALT
        .END START

LZK-81. .ASSIGN
N       .ASSIGN 5
START:  .WORD N
N       .ASSIGN 6
        .WORD N
        HALT
        .END START

LZK-82. .IF ИСТИНА
START:  .IF 1
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-83. .IF ЛОЖЬ
START:  .IF 0
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-84. .IFDEF ОПРЕДЕЛЁН
N       .EQU 1
START:  .IFDEF N
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-85. .IFDEF НЕОПРЕДЕЛЁН
START:  .IFDEF N
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-86. .IFNDEF
START:  .IFNDEF N
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-87. .ELSE
START:  .IF 0
        .WORD 1
        .ELSE
        .WORD 2
        .ENDC
        HALT
        .END START

LZK-88. ВЛОЖЕННЫЕ .IF
START:  .IF 1
        .IF 1
        .WORD 1
        .ENDC
        .ENDC
        HALT
        .END START

LZK-89. .IF БЕЗ .ENDC
START:  .IF 1
        .WORD 1
        HALT
        .END START

LZK-90. .MACRO БЕЗ ПАРАМЕТРОВ
        .MACRO NOP2
        NOP
        NOP
        .ENDM
START:  NOP2
        HALT
        .END START

LZK-91. .MACRO С ПАРАМЕТРОМ
        .MACRO LOAD X
        MOV #\X, R0
        .ENDM
START:  LOAD 5
        HALT
        .END START

LZK-92. .MACRO С ДВУМЯ ПАРАМЕТРАМИ
        .MACRO M A, B
        MOV #\A, R0
        MOV #\B, R1
        .ENDM
START:  M 1, 2
        HALT
        .END START

LZK-93. .MACRO \N
        .MACRO M
        .WORD \N
        .ENDM
START:  M 5
        HALT
        .END START

LZK-94. .MACRO \N1..\Nn
        .MACRO M
        .WORD \N1, \N2
        .ENDM
START:  M 1, 2
        HALT
        .END START

LZK-95. .MACRO ЛОКАЛЬНАЯ МЕТКА
        .MACRO DELAY
1$:     SOB R4, 1$
        .ENDM
START:  DELAY
        DELAY
        HALT
        .END START

LZK-96. .MACRO ПУСТОЕ ТЕЛО
        .MACRO EMPTY
        .ENDM
START:  EMPTY
        HALT
        .END START

LZK-97. .MACRO БЕЗ .ENDM
        .MACRO BAD
        NOP
START:  BAD
        HALT
        .END START

LZK-98. .MACRO ПОВТОРНОЕ ИМЯ
        .MACRO M
        NOP
        .ENDM
        .MACRO M
        HALT
        .ENDM
START:  M
        .END START

LZK-99. .REPT
START:  .REPT 3
        NOP
        .ENDR
        HALT
        .END START

LZK-100. .REPT 0
START:  .REPT 0
        NOP
        .ENDR
        HALT
        .END START

LZK-101. .REPT С ОТРИЦАТЕЛЬНЫМ СЧЁТЧИКОМ
START:  .REPT -1
        NOP
        .ENDR
        HALT
        .END START

LZK-102. .REPT С ОГРОМНЫМ СЧЁТЧИКОМ
START:  .REPT 100000
        NOP
        .ENDR
        HALT
        .END START

LZK-103. .ENDR БЕЗ .REPT
START:  .ENDR
        HALT
        .END START

LZK-104. ВЛОЖЕННЫЕ .REPT
START:  .REPT 2
        .REPT 3
        NOP
        .ENDR
        .ENDR
        HALT
        .END START

LZK-105. .IRP
START:  .IRP X,<1,2,3>
        .WORD \X
        .ENDR
        HALT
        .END START

LZK-106. .IRP ПУСТОЙ СПИСОК
START:  .IRP X,<>
        NOP
        .ENDR
        HALT
        .END START

LZK-107. .IRP ОДИН ЭЛЕМЕНТ
START:  .IRP X,<5>
        .WORD \X
        .ENDR
        HALT
        .END START

LZK-108. .IRPC
START:  .IRPC X,ABC
        .BYTE \X
        .ENDR
        HALT
        .END START

LZK-109. .IRPC ПУСТАЯ СТРОКА
START:  .IRPC X,""
        NOP
        .ENDR
        HALT
        .END START

LZK-110. .MEXIT
        .MACRO M
        NOP
        .MEXIT
        HALT
        .ENDM
START:  M
        .END START

LZK-111. .NARG
        .MACRO M A, B
        .WORD .NARG
        .ENDM
START:  M 1, 2
        HALT
        .END START

LZK-112. .NCHR
        .MACRO M A
        .WORD .NCHR A
        .ENDM
START:  M ABC
        HALT
        .END START

LZK-113. .NTYPE
        .MACRO M A
        .WORD .NTYPE A
        .ENDM
START:  M 5
        HALT
        .END START

LZK-114. КЛЮЧЕВОЙ АРГУМЕНТ МАКРОСА
        .MACRO M A=B
        .WORD \A
        .ENDM
START:  M A=5
        HALT
        .END START

LZK-115. КЛЮЧЕВОЙ АРГУМЕНТ ПО УМОЛЧАНИЮ
        .MACRO M A=B
        .WORD \A
        .ENDM
START:  M
        HALT
        .END START

LZK-116. АРГУМЕНТ С ЗАПЯТОЙ В <...>
        .MACRO M A
        .WORD \A
        .ENDM
START:  M <1,2>
        HALT
        .END START

LZK-117. АРГУМЕНТ С ПРОБЕЛАМИ
        .MACRO M A
        .WORD \A
        .ENDM
START:  M 1 + 2
        HALT
        .END START

LZK-118. ПУСТОЙ АРГУМЕНТ
        .MACRO M A, B
        .WORD \A, \B
        .ENDM
START:  M , 5
        HALT
        .END START

LZK-119. СТРОКОВЫЙ АРГУМЕНТ
        .MACRO M A
        .ASCIIZ \A
        .ENDM
START:  M "AB"
        HALT
        .END START

LZK-120. АРГУМЕНТ-ВЫРАЖЕНИЕ
        .MACRO M A
        .WORD \A
        .ENDM
START:  M 1+2
        HALT
        .END START

LZK-121. ВЛОЖЕННЫЕ МАКРОСЫ
        .MACRO INNER
        NOP
        .ENDM
        .MACRO OUTER
        INNER
        INNER
        .ENDM
START:  OUTER
        HALT
        .END START

LZK-122. МАКРОС, ОПРЕДЕЛЯЮЩИЙ МАКРОС
        .MACRO DEF
        .MACRO INNER
        NOP
        .ENDM
        .ENDM
START:  DEF
        INNER
        HALT
        .END START

LZK-123. РЕКУРСИЯ МАКРОСА
        .MACRO M
        M
        .ENDM
START:  M
        HALT
        .END START

LZK-124. МАКРОС С МЕТКОЙ
        .MACRO M
L1:     NOP
        .ENDM
START:  M
        HALT
        .END START

LZK-125. МАКРОС, ВЫЗЫВАЮЩИЙ МАКРОС
        .MACRO A
        NOP
        .ENDM
        .MACRO B
        A
        .ENDM
START:  B
        HALT
        .END START

LZK-126. ПЕРЕХОД BR
START:  BR L1
L1:     HALT
        .END START

LZK-127. ПЕРЕХОД BNE
START:  BNE L1
L1:     HALT
        .END START

LZK-128. ПЕРЕХОД BEQ
START:  BEQ L1
L1:     HALT
        .END START

LZK-129. ПЕРЕХОД BPL
START:  BPL L1
L1:     HALT
        .END START

LZK-130. ПЕРЕХОД BMI
START:  BMI L1
L1:     HALT
        .END START

LZK-131. ПЕРЕХОД BVC
START:  BVC L1
L1:     HALT
        .END START

LZK-132. ПЕРЕХОД BVS
START:  BVS L1
L1:     HALT
        .END START

LZK-133. ПЕРЕХОД BCC/BHIS
START:  BCC L1
        BHIS L1
L1:     HALT
        .END START

LZK-134. ПЕРЕХОД BCS/BLO
START:  BCS L1
        BLO L1
L1:     HALT
        .END START

LZK-135. ПЕРЕХОД BGE
START:  BGE L1
L1:     HALT
        .END START

LZK-136. ПЕРЕХОД BLT
START:  BLT L1
L1:     HALT
        .END START

LZK-137. ПЕРЕХОД BGT
START:  BGT L1
L1:     HALT
        .END START

LZK-138. ПЕРЕХОД BLE
START:  BLE L1
L1:     HALT
        .END START

LZK-139. ПЕРЕХОД BHI
START:  BHI L1
L1:     HALT
        .END START

LZK-140. ПЕРЕХОД BLOS
START:  BLOS L1
L1:     HALT
        .END START

LZK-141. ПЕРЕХОД НА ГРАНИЦЕ +127
START:  BR L1
        .BLKW 127
L1:     HALT
        .END START

LZK-142. ПЕРЕХОД ЗА ГРАНИЦУ +128
START:  BR L1
        .BLKW 128
L1:     HALT
        .END START

LZK-143. ПЕРЕХОД НА ГРАНИЦЕ −128
L1:     HALT
        .BLKW 127
START:  BR L1
        .END START

LZK-144. ПЕРЕХОД НЕЧЁТНЫЙ
START:  BR L1
        .BYTE 1
L1:     HALT
        .END START

LZK-145. JMP
START:  JMP L1
L1:     HALT
        .END START

LZK-146. JSR
START:  JSR R5, SUB1
        HALT
SUB1:   RTS R5
        .END START

LZK-147. RTS
SUB1:   RTS R5
        .END START

LZK-148. MARK
START:  MARK 0
        HALT
        .END START

LZK-149. SOB
START:  SOB R4, START
        HALT
        .END START

LZK-150. SOB С НУЛЕВЫМ СМЕЩЕНИЕМ
START:  SOB R4, START
        HALT
        .END START

LZK-151. JSR С РАЗНЫМИ РЕГИСТРАМИ
START:  JSR R0, SUB1
        JSR R1, SUB2
        JSR R2, SUB3
        JSR R3, SUB4
        JSR R4, SUB5
        JSR R5, SUB6
        JSR R6, SUB7
        JSR R7, SUB8
        HALT
SUB1:   RTS R0
SUB2:   RTS R1
SUB3:   RTS R2
SUB4:   RTS R3
SUB5:   RTS R4
SUB6:   RTS R5
SUB7:   RTS R6
SUB8:   RTS R7
        .END START

LZK-152. RTS С РАЗНЫМИ РЕГИСТРАМИ
SUB1:   RTS R0
SUB2:   RTS R1
SUB3:   RTS R2
SUB4:   RTS R3
SUB5:   RTS R4
SUB6:   RTS R5
SUB7:   RTS R6
SUB8:   RTS R7
        .END START

LZK-153. MARK С NN
START:  MARK 0
        MARK 4
        MARK 10
        MARK 177
        HALT
        .END START

LZK-154. SOB С РАЗНЫМИ РЕГИСТРАМИ
START:  SOB R0, L0
        SOB R1, L1
        SOB R2, L2
        SOB R3, L3
        SOB R4, L4
        SOB R5, L5
        SOB R6, L6
        SOB R7, L7
L0:     NOP
L1:     NOP
L2:     NOP
L3:     NOP
L4:     NOP
L5:     NOP
L6:     NOP
L7:     HALT
        .END START

LZK-155. SOB НА ГРАНИЦЕ ДИАПАЗОНА
START:  SOB R4, L1
        .BLKW 63
L1:     HALT
        .END START

LZK-156. SOB ЗА ГРАНИЦУ
START:  SOB R4, L1
        .BLKW 64
L1:     HALT
        .END START

LZK-157. ОДНООПЕРАНДНЫЕ: РЕЖИМЫ
START:  CLR R0
        CLR (R0)
        CLR (R0)+
        CLR @(R0)+
        CLR -(R0)
        CLR @-(R0)
        CLR 4(R0)
        CLR @4(R0)
        CLR #4
        CLR @#001000
        CLR L1
L1:     HALT
        .END START

LZK-158. ДВУХОПЕРАНДНЫЕ: РЕЖИМЫ
START:  MOV R0, R1
        MOV R0, (R1)
        MOV R0, (R1)+
        MOV R0, @(R1)+
        MOV R0, -(R1)
        MOV R0, @-(R1)
        MOV R0, 4(R1)
        MOV R0, @4(R1)
        MOV R0, #4
        MOV R0, @#001000
        MOV R0, L1
L1:     HALT
        .END START

LZK-159. БАЙТОВЫЕ: РЕЖИМЫ
START:  CLRB R0
        CLRB (R0)
        CLRB (R0)+
        CLRB @(R0)+
        CLRB -(R0)
        CLRB @-(R0)
        CLRB 4(R0)
        CLRB @4(R0)
        CLRB #4
        CLRB @#001000
        CLRB L1
L1:     HALT
        .END START

LZK-160. MOVB: РЕЖИМЫ
START:  MOVB R0, R1
        MOVB R0, (R1)
        MOVB R0, (R1)+
        MOVB R0, @(R1)+
        MOVB R0, -(R1)
        MOVB R0, @-(R1)
        MOVB R0, 4(R1)
        MOVB R0, @4(R1)
        MOVB R0, #4
        MOVB R0, @#001000
        MOVB R0, L1
L1:     HALT
        .END START

LZK-161. MUL: ЧЁТНЫЕ ПРИЁМНИКИ (ПОПРАВЛЕНО)
START:  MUL R0, R2      ; 070RSS: R=0, SS=R2
        MUL R2, R4      ; 070RSS: R=2, SS=R4
        MUL R4, R6      ; 070RSS: R=4, SS=R6
        MUL R6, R0      ; 070RSS: R=6, SS=R0
        HALT
        .END START
Ожидание: R — первый, чётный; SS — второй.

LZK-162. MUL: НЕЧЁТНЫЕ ПРИЁМНИКИ (ПОПРАВЛЕНО)
START:  MUL R1, R2      ; R=1 нечётный — ошибка
        MUL R3, R4      ; R=3 нечётный — ошибка
        MUL R5, R6      ; R=5 нечётный — ошибка
        MUL R7, R0      ; R=7 нечётный — ошибка
        HALT
        .END START
Ожидание: ошибка для каждого (R нечётен).

LZK-163. DIV: ЧЁТНЫЕ ПРИЁМНИКИ (ПОПРАВЛЕНО)
START:  DIV R0, R2
        DIV R2, R4
        DIV R4, R6
        DIV R6, R0
        HALT
        .END START
Ожидание: R — первый, чётный; SS — второй.

LZK-164. DIV: НЕЧЁТНЫЕ ПРИЁМНИКИ (ПОПРАВЛЕНО)
START:  DIV R1, R2
        DIV R3, R4
        DIV R5, R6
        DIV R7, R0
        HALT
        .END START
Ожидание: ошибка для каждого.

LZK-165. ASH: СЧЁТЧИКИ (ПОПРАВЛЕНО)
START:  ASH R0, R2      ; 072RSS: R=0, SS=R2
        ASH R1, R3      ; 072RSS: R=1, SS=R3
        ASH R2, R4
        ASH R3, R5
        ASH R4, R6
        ASH R5, R7
        ASH R6, R0
        ASH R7, R1
        HALT
        .END START
Ожидание: R — первый (счётчик), SS — второй (операнд).

LZK-166. ASHC: СЧЁТЧИКИ (ПОПРАВЛЕНО)
START:  ASHC R0, R2
        ASHC R1, R3
        ASHC R2, R4
        ASHC R3, R5
        ASHC R4, R6
        ASHC R5, R7
        ASHC R6, R0
        ASHC R7, R1
        HALT
        .END START
Ожидание: R — первый; SS — второй.

LZK-167. ASH: СЧЁТЧИК 0 (ПОПРАВЛЕНО)
; ASH #0, R2 — НЕДОПУСТИМО: #imm в позиции R (072RSS)
START:  ASH #0, R2
        HALT
        .END START
Ожидание: ОШИБКА (R не может быть #imm).

LZK-168. ASH: СЧЁТЧИК 32 (ПОПРАВЛЕНО)
; ASH #32, R2 — НЕДОПУСТИМО: #imm в позиции R (072RSS)
START:  ASH #32, R2
        HALT
        .END START
Ожидание: ОШИБКА (R не может быть #imm).

LZK-169. ASH: ОТРИЦАТЕЛЬНЫЙ СЧЁТЧИК (ПОПРАВЛЕНО)
; ASH #-1, R2 — НЕДОПУСТИМО: #imm в позиции R (072RSS)
START:  ASH #-1, R2
        HALT
        .END START
Ожидание: ОШИБКА (R не может быть #imm).

LZK-170. MUL/DIV С НЕПОСРЕДСТВЕННЫМ (ПОПРАВЛЕНО)
; MUL #2, R2 и DIV #2, R2 — НЕДОПУСТИМО: #imm в позиции R
START:  MUL #2, R2
        DIV #2, R2
        HALT
        .END START
Ожидание: ОШИБКА (R не может быть #imm).

LZK-171. XOR: РЕГИСТР ПЕРВЫМ
START:  XOR R0, R1
        XOR R1, R2
        XOR R2, R3
        XOR R3, R4
        XOR R4, R5
        XOR R5, R6
        XOR R6, R7
        XOR R7, R0
        HALT
        .END START
Ожидание: 074RDD — R первый, DD второй; допустимо.

LZK-172. XOR: #imm ПЕРВЫМ
START:  XOR #1, R0
        HALT
        .END START
Ожидание: ОШИБКА (R не может быть #imm).

LZK-173. MOV #X,#Y
START:  MOV #1, #2
        HALT
        .END START
Ожидание: ОШИБКА (#imm только для SS).

LZK-174. MOV #X,@#Y
START:  MOV #1, @#001000
        HALT
        .END START
Ожидание: допустимо (абсолютный приёмник).

LZK-175. MOV R0, @#001000
START:  MOV R0, @#001000
        HALT
        .END START
Ожидание: допустимо.

LZK-176. БАЙТОВАЯ С #imm В ПРИЁМНИКЕ
START:  CLRB #1
        MOVB #1, #2
        HALT
        .END START
Ожидание: ошибка для каждого.

LZK-177. СПЕЦКОМАНДЫ: ВСЕ ВАРИАНТЫ (ПОПРАВЛЕНО)
START:  ПУСК 0          ; 000010
        ПУСК 1          ; 000011
        ПУСК 2          ; 000012
        ПУСК 3          ; 000013
        ШАГ 0           ; 000014
        ШАГ 1           ; 000015
        ШАГ 2           ; 000016
        ШАГ 3           ; 000017
        ЧПТ 0           ; 000020
        ЧПТ 1           ; 000030
        ЧЧП             ; 000021
        ЧКСК 0          ; 000022
        ЧКСК 1          ; 000023
        ЧКСП 0          ; 000024
        ЧКСП 1          ; 000025
        ЧКСП 2          ; 000026
        ЧКСП 3          ; 000027
        ЗЧП             ; 000031
        ЗКСК 0          ; 000032
        ЗКСК 1          ; 000033
        ЗКСП 0          ; 000034
        ЗКСП 1          ; 000035
        ЗКСП 2          ; 000036
        ЗКСП 3          ; 000037
        HALT
        .END START
Ожидание: коды 000010–000037 по таблице.
Соглашение: "ПУСК N" (N=0..3) → 000010+N; "ШАГ N" → 000014+N;
"ЧПТ 0/1" → 000020/000030; "ЧКСК 0/1" → 000022/000023;
"ЧКСП N" → 000024+N; "ЗКСК 0/1" → 000032/000033;
"ЗКСП N" → 000034+N.

LZK-178. СПЕЦКОМАНДА: НЕВЕРНЫЙ ВАРИАНТ
START:  ПУСК 4
        ШАГ 4
        ЧКСП 4
        ЗКСП 4
        HALT
        .END START
Ожидание: ошибка для каждого (вне диапазона 0..3).

LZK-179. СПЕЦКОМАНДА С ОПЕРАНДОМ (ПОПРАВЛЕНО)
; Спецкоманды в таблице — без операндов (только коды)
START:  ЧПТ R0
        HALT
        .END START
Ожидание: ОШИБКА (операнд недопустим).
ПРИМЕЧАНИЕ: "ЧПТ 0/1" — соглашение (номер варианта), не операнд R0.

LZK-180. PSW-КОМАНДЫ
START:  CLN
        CLZ
        CLV
        CLC
        CCC
        SEN
        SEZ
        SEV
        SEC
        SCC
        NOP
        HALT
        .END START
Ожидание: коды 000241..000277.

LZK-181. PSW-КОМАНДЫ С ОПЕРАНДОМ
START:  CLC R0
        HALT
        .END START
Ожидание: ошибка.

LZK-182. HALT/WAIT/RESET/NOP
START:  HALT
        WAIT
        RESET
        NOP
        .END START
Ожидание: коды 000000, 000001, 000005, 000240.

LZK-183. HALT С ОПЕРАНДОМ
START:  HALT R0
        .END START
Ожидание: ошибка.

LZK-184. MFPS/MTPS
START:  MFPS R0
        MTPS R0
        HALT
        .END START
Ожидание: 1067DD, 1064SS.

LZK-185. MFPS С #imm
START:  MFPS #1
        HALT
        .END START
Ожидание: ошибка.

LZK-186. SXT/SWAB
START:  SXT R0
        SXT (R0)
        SWAB R1
        SWAB (R1)
        HALT
        .END START
Ожидание: 0067DD, 0003DD.

LZK-187. ADC/SBC ОДНООПЕРАНДНЫЕ
START:  ADC R0
        ADC (R0)
        SBC R1
        SBC (R1)
        HALT
        .END START
Ожидание: допустимо.

LZK-188. ADC/SBC С ДВУМЯ ОПЕРАНДАМИ
START:  ADC R0, R1
        SBC R0, R1
        HALT
        .END START
Ожидание: ошибка.

LZK-189. ROL/ROR/ASL/ASR
START:  ROL R0
        ROR R1
        ASL R2
        ASR R3
        ROL (R0)
        ROR (R1)
        ASL (R2)
        ASR (R3)
        HALT
        .END START
Ожидание: 0060DD..0063DD.

LZK-190. COM/INC/DEC/NEG
START:  COM R0
        INC R1
        DEC R2
        NEG R3
        COM (R0)
        INC (R1)
        DEC (R2)
        NEG (R3)
        HALT
        .END START
Ожидание: 0051DD..0054DD.

LZK-191. ADD/SUB
START:  ADD R0, R1
        SUB R0, R1
        ADD #1, R2
        SUB #1, R2
        ADD (R0), (R1)
        SUB (R0), (R1)
        HALT
        .END START
Ожидание: 06SSDD, 16SSDD.

LZK-192. BIT/BIC/BIS
START:  BIT R0, R1
        BIC R0, R1
        BIS R0, R1
        BIT #1, R2
        BIC #1, R2
        BIS #1, R2
        HALT
        .END START
Ожидание: X3SSDD, X4SSDD, X5SSDD.

LZK-193. CMP
START:  CMP R0, R1
        CMP #1, R2
        CMP (R0), (R1)
        HALT
        .END START
Ожидание: X2SSDD.

LZK-194. MOV
START:  MOV R0, R1
        MOV #1, R2
        MOV (R0), (R1)
        MOV @#001000, R0
        HALT
        .END START
Ожидание: X1SSDD.

LZK-195. ПЕРЕХОД ВПЕРЁД
START:  BR L1
        NOP
        NOP
L1:     HALT
        .END START

LZK-196. ПЕРЕХОД НАЗАД
L1:     NOP
        BR L1
        HALT
        .END START

LZK-197. ПЕРЕХОД НА СЕБЯ
L1:     BR L1
        HALT
        .END START

LZK-198. ПЕРЕХОД ЧЕРЕЗ .WORD
START:  BR L1
        .WORD 1
L1:     HALT
        .END START

LZK-199. ПЕРЕХОД ЧЕРЕЗ .BYTE
START:  BR L1
        .BYTE 1
L1:     HALT
        .END START

LZK-200. ПЕРЕХОД НА МЕТКУ В МАКРОСЕ
        .MACRO M
        BR L1
L1:     HALT
        .ENDM
START:  M
        .END START

LZK-201. ВЕКТОР СБРОСА ПО УМОЛЧАНИЮ
START:  HALT
        .END START

LZK-202. ВЕКТОР СБРОСА С ЯВНЫМ START_PC
        ORG 000000
        .WORD 002000
        .WORD 000340
        ORG 002000
START:  HALT
        .END START

LZK-203. ВЕКТОР СБРОСА: INITIAL_CCP=0
START:  HALT
        .END START

LZK-204. START_PC=000000
START:  HALT
        .END START

LZK-205. START_PC=037776
START:  HALT
        .END START

LZK-206. START_PC=040000 (ОЗУ)
START:  HALT
        .END START

LZK-207. START_PC=047776
START:  HALT
        .END START

LZK-208. START_PC ЗА ПРЕДЕЛАМИ
START:  HALT
        .END START

LZK-209. ML/ST: АДРЕС В БАНКЕ
        ORG 001000
START:  MOV #001234, R0
        HALT
        .END START

LZK-210. ML/ST: ВЕКТОР СБРОСА
START:  HALT
        .END START

LZK-211. ML/ST: ВЕРХНЯЯ ГРАНИЦА ПЗУ
        ORG 037776
START:  HALT
        .END START

LZK-212. ML/ST: ОЗУ
        ORG 040000
START:  MOV #001234, R0
        HALT
        .END START

LZK-213. ML/ST: НЕЧЁТНЫЕ АДРЕСА
        ORG 001001
START:  .BYTE 1
        .BYTE 2
        .END START

LZK-214. ЛИСТИНГ: ЗАГОЛОВОК
START:  NOP
        .END START

LZK-215. ЛИСТИНГ: СТРОКА КОДА
START:  MOV #1, R0
        HALT
        .END START

LZK-216. ЛИСТИНГ: ДОП. СЛОВА
START:  MOV #1, R0
        HALT
        .END START

LZK-217. ЛИСТИНГ: ДИРЕКТИВЫ
START:  .WORD 1
        .BYTE 2
        .ASCIIZ "A"
        .END START

LZK-218. ЛИСТИНГ: МАКРОСЫ
        .MACRO M
        NOP
        .ENDM
START:  M
        .END START

LZK-219. ЛИСТИНГ: .IF ЛОЖЬ
START:  .IF 0
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-220. ЛИСТИНГ: ОШИБКА РЯДОМ СО СТРОКОЙ
START:  .WORD 000008
        HALT
        .END START

LZK-221. ЛИСТИНГ: СТАБИЛЬНОСТЬ
START:  MOV #1, R0
        HALT
        .END START

LZK-222. ЛИСТИНГ: .LIST/.NLIST (DIR)
        .NLIST
START:  NOP
        .LIST
        HALT
        .END START

LZK-223. ЛИСТИНГ: .PAGE (DIR)
        .PAGE
START:  NOP
        .END START

LZK-224. ЛИСТИНГ: .TITLE/.SBTTL (DIR)
        .TITLE "LZK224"
        .SBTTL "SUB"
START:  NOP
        .END START

LZK-225. ЛИСТИНГ: ПУСТОЙ
        .END START

LZK-226. ДИАГНОСТИКА: НЕОПРЕДЕЛЁННЫЙ СИМВОЛ
START:  BR UNKNOWN
        HALT
        .END START

LZK-227. ДИАГНОСТИКА: ПОВТОРНОЕ ОПРЕДЕЛЕНИЕ
L1:     NOP
L1:     NOP
        HALT
        .END START

LZK-228. ДИАГНОСТИКА: НЕТ .END
START:  NOP
        HALT

LZK-229. ДИАГНОСТИКА: НЕВЕРНЫЙ ОПЕРАНД
START:  MOV R8, R1
        HALT
        .END START

LZK-230. ДИАГНОСТИКА: НЕВЕРНЫЙ РЕЖИМ
START:  MOV ()+, R1
        HALT
        .END START

LZK-231. ДИАГНОСТИКА: НЕСКОЛЬКО ОШИБОК В СТРОКЕ
START:  MOV #1, #2
        HALT
        .END START

LZK-232. ДИАГНОСТИКА: ПРОДОЛЖЕНИЕ ПОСЛЕ ОШИБКИ
START:  .WORD 000008
        NOP
        HALT
        .END START

LZK-233. ДИАГНОСТИКА: ПРЕДУПРЕЖДЕНИЕ
START:  .WORD 177777
        HALT
        .END START

LZK-234. ДИАГНОСТИКА: СЧЁТЧИКИ
START:  .WORD 000008
        .WORD 000009
        HALT
        .END START

LZK-235. ДИАГНОСТИКА: ПЕРЕПОЛНЕНИЕ СМЕЩЕНИЯ
START:  BR L1
        .BLKW 128
L1:     HALT
        .END START

LZK-236. ДИАГНОСТИКА: НЕЧЁТНОЕ СМЕЩЕНИЕ
START:  BR L1
        .BYTE 1
L1:     HALT
        .END START

LZK-237. ДИАГНОСТИКА: БЕЗ TRACEBACK
START:  .ASCIIZ "UNCLOSED
        HALT
        .END START

LZK-238. ДИАГНОСТИКА: СПЕЦКОД ВНЕ ДИАПАЗОНА
START:  ПУСК 9
        HALT
        .END START

LZK-239. ДИАГНОСТИКА: НЕЧЁТНЫЙ MUL
START:  MUL R1, R2
        HALT
        .END START

LZK-240. ДИАГНОСТИКА: XOR #imm
START:  XOR #1, R0
        HALT
        .END START

LZK-241. ДЕТЕРМИНИЗМ: ДВА ЗАПУСКА
START:  MOV #1, R0
        HALT
        .END START

LZK-242. ИЗОЛЯЦИЯ: СИМВОЛЫ НЕ УТЕКАЮТ
N       .EQU 5
        .WORD N
        .END START

LZK-243. ИЗОЛЯЦИЯ: МАКРОСЫ НЕ УТЕКАЮТ
        .MACRO M
        NOP
        .ENDM
START:  M
        .END START

LZK-244. ПРЕДЕЛ: ЧИСЛО СИМВОЛОВ
— генерация N символов (1K/10K/100K)

LZK-245. ПРЕДЕЛ: ЧИСЛО МАКРОСОВ
— генерация N макросов (100/1K/10K)

LZK-246. ПРЕДЕЛ: ВЛОЖЕННОСТЬ
— вложенность .IF/.MACRO/.REPT (10/50/100)

LZK-247. БОЛЬШОЙ ИСХОДНИК
— 10K/100K/1M строк NOP

LZK-248. БОЛЬШИЕ СТРОКИ
START:  .ASCIIZ "1K/10K/100K символов"
        .END START

LZK-249. БОЛЬШИЕ ТАБЛИЦЫ
START:  .BLKW 1000
        .BLKB 1000
        .END START

LZK-250. КОМАНДНАЯ СТРОКА: АРГУМЕНТЫ
Обвязка: запуск с аргументами (опции, START_PC, INITIAL_CCP, режимы).

LZK-251. .WORD БЕЗ ОПЕРАНДОВ
START:  .WORD
        HALT
        .END START

LZK-252. .BYTE БЕЗ ОПЕРАНДОВ
START:  .BYTE
        HALT
        .END START

LZK-253. .WORD ОГРОМНЫЙ СПИСОК
START:  .WORD 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16
        HALT
        .END START

LZK-254. .BYTE ОГРОМНЫЙ СПИСОК
START:  .BYTE 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16
        HALT
        .END START

LZK-255. .BYTE С ОТРИЦАТЕЛЬНЫМИ
START:  .BYTE -1, -2, -128
        HALT
        .END START

LZK-256. .BYTE С ВЫРАЖЕНИЯМИ
START:  .BYTE 1+2, 3*4, <1+2>*3
        HALT
        .END START

LZK-257. .ASCII БЕЗ ТЕРМИНАТОРА
START:  .ASCII "ABC"
        .WORD 0
        HALT
        .END START

LZK-258. .ASCIIZ С ТЕРМИНАТОРОМ
START:  .ASCIIZ "ABC"
        HALT
        .END START

LZK-259. .ASCIIZ СПЕЦСИМВОЛЫ
START:  .ASCIIZ "A;B!C"
        HALT
        .END START

LZK-260. .ASCIIZ НЕЗАКРЫТАЯ КАВЫЧКА
START:  .ASCIIZ "ABC
        HALT
        .END START

LZK-261. .ASCIIZ ВЛОЖЕННЫЕ КАВЫЧКИ
START:  .ASCIIZ "A""B"
        HALT
        .END START

LZK-262. .BLKW БОЛЬШАЯ ДЛИНА
START:  .BLKW 1000
        HALT
        .END START

LZK-263. .BLKB БОЛЬШАЯ ДЛИНА
START:  .BLKB 1000
        HALT
        .END START

LZK-264. .BLKW С ВЫРАЖЕНИЕМ
START:  .BLKW 2+2
        HALT
        .END START

LZK-265. .BLKB С ВЫРАЖЕНИЕМ
START:  .BLKB 2+2
        HALT
        .END START

LZK-266. .EVEN ПОСЛЕ НЕЧЁТНОГО
START:  .BYTE 1
        .EVEN
        .WORD 2
        HALT
        .END START

LZK-267. .ODD ПОСЛЕ ЧЁТНОГО
START:  .WORD 1
        .ODD
        .BYTE 2
        HALT
        .END START

LZK-268. .EVEN НА НЕЧЁТНОМ АДРЕСЕ
        ORG 001001
START:  .EVEN
        .WORD 1
        HALT
        .END START

LZK-269. .ODD НА ЧЁТНОМ АДРЕСЕ
        ORG 001000
START:  .ODD
        .BYTE 1
        HALT
        .END START

LZK-270. .EQU С ОТРИЦАТЕЛЬНЫМ
N       .EQU -1
START:  .WORD N
        HALT
        .END START

LZK-271. .EQU С ВЫРАЖЕНИЕМ
A       .EQU 2
B       .EQU A*3
START:  .WORD B
        HALT
        .END START

LZK-272. .EQU С МЕТКОЙ
L1:     NOP
ADDR    .EQU L1
START:  .WORD ADDR
        HALT
        .END START

LZK-273. .EQU С ТЕКУЩИМ СЧЁТЧИКОМ
HERE    .EQU .
START:  .WORD HERE
        HALT
        .END START

LZK-274. .SET ПЕРЕОПРЕДЕЛЕНИЕ
N       .SET 1
        .WORD N
N       .SET 2
        .WORD N
N       .SET 3
        .WORD N
        HALT
        .END START

LZK-275. .ASSIGN ПЕРЕОПРЕДЕЛЕНИЕ
N       .ASSIGN 1
        .WORD N
N       .ASSIGN 2
        .WORD N
        HALT
        .END START

LZK-276. .IF С ВЫРАЖЕНИЕМ
START:  .IF 1+1
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-277. .IF С МЕТКОЙ
L1:     NOP
START:  .IF L1
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-278. .IF С НЕОПРЕДЕЛЁННЫМ
START:  .IF UNKNOWN
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-279. .IFDEF С ПОСТРОЧНЫМ ОПРЕДЕЛЕНИЕМ
START:  .IFDEF UNKNOWN
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-280. .IFNDEF С ОПРЕДЕЛЁННЫМ
N       .EQU 1
START:  .IFNDEF N
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-281. .ELSE БЕЗ .IF
START:  .ELSE
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-282. .ENDC БЕЗ .IF
START:  .ENDC
        HALT
        .END START

LZK-283. ВЛОЖЕННЫЕ .IF С .ELSE
START:  .IF 1
        .IF 0
        .WORD 1
        .ELSE
        .WORD 2
        .ENDC
        .ENDC
        HALT
        .END START

LZK-284. .MACRO С 3 ПАРАМЕТРАМИ
        .MACRO M A, B, C
        .WORD \A, \B, \C
        .ENDM
START:  M 1, 2, 3
        HALT
        .END START

LZK-285. .MACRO С 10 ПАРАМЕТРАМИ
        .MACRO M A,B,C,D,E,F,G,H,I,J
        .WORD \A
        .ENDM
START:  M 1,2,3,4,5,6,7,8,9,10
        HALT
        .END START

LZK-286. .MACRO ВЫЗОВ С МЕНЬШИМ ЧИСЛОМ АРГУМЕНТОВ
        .MACRO M A, B
        .WORD \A, \B
        .ENDM
START:  M 1
        HALT
        .END START

LZK-287. .MACRO ВЫЗОВ С БОЛЬШИМ ЧИСЛОМ АРГУМЕНТОВ
        .MACRO M A
        .WORD \A
        .ENDM
START:  M 1, 2
        HALT
        .END START

LZK-288. .MACRO ВЛОЖЕННЫЕ ВЫЗОВЫ ГЛУБИНА 3
        .MACRO A
        NOP
        .ENDM
        .MACRO B
        A
        .ENDM
        .MACRO C
        B
        .ENDM
START:  C
        HALT
        .END START

LZK-289. .MACRO С .IF ВНУТРИ
        .MACRO M A
        .IF \A
        NOP
        .ENDC
        .ENDM
START:  M 1
        M 0
        HALT
        .END START

LZK-290. .MACRO С .REPT ВНУТРИ
        .MACRO M N
        .REPT \N
        NOP
        .ENDR
        .ENDM
START:  M 3
        HALT
        .END START

LZK-291. .MACRO С .IRP ВНУТРИ
        .MACRO M
        .IRP X,<1,2,3>
        .WORD \X
        .ENDR
        .ENDM
START:  M
        HALT
        .END START

LZK-292. .MACRO С КОНКАТЕНАЦИЕЙ
        .MACRO M A
        L\A:
        .ENDM
START:  M 1
        BR L1
        HALT
        .END START

LZK-293. .MACRO С \?
        .MACRO M
        .WORD \?
        .ENDM
START:  M
        HALT
        .END START

LZK-294. ЛОКАЛЬНЫЕ МЕТКИ В РАЗНЫХ МАКРОСАХ
        .MACRO M1
1$:     NOP
        BR 1$
        .ENDM
        .MACRO M2
1$:     NOP
        BR 1$
        .ENDM
START:  M1
        M2
        HALT
        .END START

LZK-295. ЛОКАЛЬНАЯ МЕТКА ВНЕ МАКРОСА
START:  NOP
1$:     NOP
        BR 1$
        HALT
        .END START

LZK-296. ПЕРЕХОД НА ЛОКАЛЬНУЮ МЕТКУ
START:  BR 1$
        NOP
1$:     HALT
        .END START

LZK-297. ПЕРЕХОД НА ЛОКАЛЬНУЮ МЕТКУ ИЗ ДРУГОГО БЛОКА
START:  BR 1$
        NOP
1$:     HALT
        NOP
1$:     HALT
        .END START

LZK-298. МЕТКА С ':' И БЕЗ
L1:     NOP
L2      NOP
        .END START

LZK-299. МЕТКА СО ЗНАКОМ ПОДЧЁРКИВАНИЯ
_L1:    NOP
L_2:    NOP
        .END START

LZK-300. МЕТКА С ТОЧКОЙ
L.1:    NOP
        .END START

LZK-301. МЕТКА С ЦИФРАМИ ПОСЛЕ ПЕРВОГО СИМВОЛА
L12345: NOP
        BR L12345
        .END START

LZK-302. МЕТКА СО СПЕЦСИМВОЛОМ
L@X:    NOP
        .END START

LZK-303. МЕТКА, СОВПАДАЮЩАЯ С МНЕМОНИКОЙ
MOV:    NOP
        BR MOV
        .END START

LZK-304. МЕТКА, СОВПАДАЮЩАЯ С РЕГИСТРОМ
R0:     NOP
        BR R0
        .END START

LZK-305. ДВЕ МЕТКИ ПОДРЯД
L1: L2: NOP
        BR L1
        .END START

LZK-306. МЕТКА БЕЗ ОПЕРАТОРА В КОНЦЕ
START:  NOP
        HALT
END_LABEL:
        .END START

LZK-307. МЕТКА ПЕРЕД .END
START:  NOP
LAST:   .END START

LZK-308. ПЕРЕХОД НА МЕТКУ ПЕРЕД .END
START:  BR LAST
        NOP
LAST:   .END START

LZK-309. .WORD С МЕТКОЙ ПЕРЕД .END
        .WORD LAST
        NOP
LAST:   .END START

LZK-310. ТЕКУЩИЙ СЧЁТЧИК В КОНЦЕ
START:  NOP
        .WORD .
        .END START

LZK-311. РАЗНОСТЬ АДРЕСОВ В КОНЦЕ
START:  NOP
        NOP
        .WORD .-START
        .END START

LZK-312. .WORD С ОТРИЦАТЕЛЬНОЙ РАЗНОСТЬЮ
START:  NOP
        .WORD START-.
        .END START

LZK-313. ВЫРАЖЕНИЕ С ДВУМЯ МЕТКАМИ
L1:     NOP
L2:     NOP
        .WORD L2-L1
        .END START

LZK-314. ВЫРАЖЕНИЕ СО СКРЕЩИВАНИЕМ СЕКЦИЙ (DIR)
        .PSECT S1, ABS
L1:     NOP
        .PSECT S2, ABS
L2:     NOP
        .WORD L2-L1
        .END START
ПРИМЕЧАНИЕ: .PSECT — директива ассемблера.

LZK-315. .EQU С ДВУМЯ МЕТКАМИ
L1:     NOP
L2:     NOP
D       .EQU L2-L1
        .WORD D
        .END START

LZK-316. .EQU С ТЕКУЩИМ СЧЁТЧИКОМ
HERE    .EQU .
        .WORD HERE
        .END START

LZK-317. .SET С ТЕКУЩИМ СЧЁТЧИКОМ
HERE    .SET .
        .WORD HERE
        .END START

LZK-318. .IF С ТЕКУЩИМ СЧЁТЧИКОМ
START:  .IF .
        .WORD 1
        .ENDC
        .END START

LZK-319. ВЫРАЖЕНИЕ С УНАРНЫМ ПЛЮСОМ
        .WORD +5
        .END START

LZK-320. ВЫРАЖЕНИЕ С ДВОЙНЫМ МИНУСОМ
        .WORD --5
        .END START

LZK-321. ВЫРАЖЕНИЕ С ПУСТЫМИ СКОБКАМИ
        .WORD ()
        .END START

LZK-322. ВЫРАЖЕНИЕ С НЕСБАЛАНСИРОВАННЫМИ СКОБКАМИ
        .WORD <1+2
        .END START

LZK-323. ВЫРАЖЕНИЕ С ЛИШНИМИ СКОБКАМИ
        .WORD 1+2>
        .END START

LZK-324. ВЫРАЖЕНИЕ С ДВОЙНОЙ ЗАПЯТОЙ
        .WORD 1,,2
        .END START

LZK-325. ВЫРАЖЕНИЕ С ЗАПЯТОЙ В КОНЦЕ
        .WORD 1,
        .END START

LZK-326. ВЫРАЖЕНИЕ С ПРОБЕЛОМ ВОКРУГ ОПЕРАТОРОВ
        .WORD 1 + 2 * 3
        .END START

LZK-327. ВЫРАЖЕНИЕ С ТАБУЛЯЦИЕЙ
        .WORD 1	+	2
        .END START

LZK-328. ВЫРАЖЕНИЕ С КОММЕНТАРИЕМ ВНУТРИ
        .WORD 1+2 ; комментарий
        .END START

LZK-329. ВЫРАЖЕНИЕ С ';' В СКОБКАХ
        .WORD <1;2>
        .END START

LZK-330. ВЫРАЖЕНИЕ С '!' КАК ОТРИЦАНИЕ
        .WORD !0
        .WORD !1
        .WORD !!1
        .END START

LZK-331. ВЫРАЖЕНИЕ С '&' И '|'
        .WORD 1&3|4
        .END START

LZK-332. ВЫРАЖЕНИЕ С '^' И '&'
        .WORD 3^1&2
        .END START

LZK-333. ВЫРАЖЕНИЕ С ДЕЛЕНИЕМ
        .WORD 10/2
        .WORD 7/2
        .END START

LZK-334. ВЫРАЖЕНИЕ С УМНОЖЕНИЕМ
        .WORD 3*4
        .WORD 2*2*2
        .END START

LZK-335. ВЫРАЖЕНИЕ С ОТРИЦАТЕЛЬНЫМ ДЕЛЕНИЕМ
        .WORD -10/2
        .END START

LZK-336. ВЫРАЖЕНИЕ С ПЕРЕПОЛНЕНИЕМ
        .WORD 177777+1
        .WORD 177777*2
        .END START

LZK-337. ВЫРАЖЕНИЕ С МАСКОЙ
        .WORD 177777&123456
        .END START

LZK-338. .WORD С СИМВОЛЬНОЙ КОНСТАНТОЙ
        .WORD 'A'
        .WORD 'Z'
        .END START

LZK-339. .BYTE С СИМВОЛЬНОЙ КОНСТАНТОЙ
        .BYTE 'A'
        .BYTE 'Z'
        .END START

LZK-340. .WORD СО СТРОКОЙ
        .WORD "AB"
        .END START

LZK-341. .BYTE СО СТРОКОЙ
        .BYTE "AB"
        .END START

LZK-342. .ASCII С ПУСТОЙ СТРОКОЙ
        .ASCII ""
        .WORD 0
        .END START

LZK-343. .ASCII С ДЛИННОЙ СТРОКОЙ
        .ASCII "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        .END START

LZK-344. .ASCIIZ С ДЛИННОЙ СТРОКОЙ
        .ASCIIZ "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        .END START

LZK-345. .ASCIIZ С НЕ-ASCII
        .ASCIIZ "АБВ"
        .END START

LZK-346. .ASCIIZ С УПРАВЛЯЮЩИМИ СИМВОЛАМИ
        .ASCIIZ "A\nB"
        .END START

LZK-347. .ASCIIZ С ТАБУЛЯЦИЕЙ
        .ASCIIZ "A	B"
        .END START

LZK-348. .ASCIIZ С НУЛЕВЫМ БАЙТОМ
        .ASCIIZ "A\0B"
        .END START

LZK-349. КОММЕНТАРИЙ ПОСЛЕ .END
START:  HALT
        .END START
; комментарий после .END

LZK-350. КОД ПОСЛЕ .END
START:  HALT
        .END START
        NOP
        HALT

LZK-351. ДВЕ ДИРЕКТИВЫ В СТРОКЕ
START:  .WORD 1
        .WORD 2
        .END START

LZK-352. ДИРЕКТИВА ПОСЛЕ МЕТКИ
L1:     .WORD 1
        .END START

LZK-353. ДИРЕКТИВА С КОММЕНТАРИЕМ
        .WORD 1 ; комментарий
        .END START

LZK-354. ДИРЕКТИВА С ПРОБЕЛАМИ
        .WORD    1,    2
        .END START

LZK-355. ДИРЕКТИВА С ТАБУЛЯЦИЕЙ
        .WORD	1,	2
        .END START

LZK-356. ДИРЕКТИВА В НИЖНЕМ РЕГИСТРЕ
        .word 1
        .end start

LZK-357. ДИРЕКТИВА СО СМЕШАННЫМ РЕГИСТРОМ
        .WoRd 1
        .EnD sTaRt

LZK-358. НЕИЗВЕСТНАЯ ДИРЕКТИВА
        .UNKNOWN 1
        .END START

LZK-359. ДИРЕКТИВА БЕЗ ИМЕНИ
        .
        .END START

LZK-360. ДИРЕКТИВА С ЛИШНИМИ АРГУМЕНТАМИ
START:  .WORD 1, 2, 3, 4, 5, 6, 7, 8
        .END START

LZK-361. .WORD С КОММЕНТАРИЕМ ВНУТРИ
        .WORD 1, ; комментарий
        2
        .END START

LZK-362. .WORD С ПЕРЕНОСОМ ЧЕРЕЗ <...>
        .WORD <1,
        2>
        .END START

LZK-363. .BYTE С КОММЕНТАРИЕМ
        .BYTE 1, 2 ; комментарий
        .END START

LZK-364. .ASCIIZ С КОММЕНТАРИЕМ
        .ASCIIZ "ABC" ; комментарий
        .END START

LZK-365. .BLKW С КОММЕНТАРИЕМ
        .BLKW 4 ; комментарий
        .END START

LZK-366. .ORG С КОММЕНТАРИЕМ
        .ORG 001000 ; комментарий
START:  NOP
        .END START

LZK-367. .EQU С КОММЕНТАРИЕМ
N       .EQU 5 ; комментарий
        .END START

LZK-368. .MACRO С КОММЕНТАРИЕМ
        .MACRO M ; комментарий
        NOP
        .ENDM
START:  M
        .END START

LZK-369. .ENDM С КОММЕНТАРИЕМ
        .MACRO M
        NOP
        .ENDM ; комментарий
START:  M
        .END START

LZK-370. .IF С КОММЕНТАРИЕМ
START:  .IF 1 ; комментарий
        .WORD 1
        .ENDC
        .END START

LZK-371. .ELSE С КОММЕНТАРИЕМ
START:  .IF 0
        .ELSE ; комментарий
        .WORD 1
        .ENDC
        .END START

LZK-372. .ENDC С КОММЕНТАРИЕМ
START:  .IF 1
        .WORD 1
        .ENDC ; комментарий
        .END START

LZK-373. .END С КОММЕНТАРИЕМ
START:  HALT
        .END START ; комментарий

LZK-374. .LIST С КОММЕНТАРИЕМ (DIR)
        .LIST ; комментарий
START:  NOP
        .END START

LZK-375. .NLIST С КОММЕНТАРИЕМ (DIR)
        .NLIST ; комментарий
START:  NOP
        .END START

LZK-376. .PAGE С КОММЕНТАРИЕМ (DIR)
        .PAGE ; комментарий
START:  NOP
        .END START

LZK-377. .TITLE С КОММЕНТАРИЕМ (DIR)
        .TITLE "T" ; комментарий
START:  NOP
        .END START

LZK-378. .SBTTL С КОММЕНТАРИЕМ (DIR)
        .SBTTL "S" ; комментарий
START:  NOP
        .END START

LZK-379. .IDENT С КОММЕНТАРИЕМ (DIR)
        .IDENT "I" ; комментарий
START:  NOP
        .END START

LZK-380. .RADIX (DIR)
        .RADIX 10
        .WORD 10
        .END START
ПРИМЕЧАНИЕ: .RADIX — директива ассемблера, не команда 1806ВМ2.

LZK-381. .RADIX С ВОЗВРАТОМ (DIR)
        .RADIX 10
        .WORD 10
        .RADIX 8
        .WORD 10
        .END START

LZK-382. .RADIX 16 (DIR)
        .RADIX 16
        .WORD 0A
        .END START

LZK-383. .PSECT (DIR)
        .PSECT CODE, ABS
START:  NOP
        .END START

LZK-384. .CSECT (DIR)
        .CSECT CODE
START:  NOP
        .END START

LZK-385. .DSECT (DIR)
        .DSECT DATA
START:  NOP
        .END START

LZK-386. .ENABL (DIR)
        .ENABL LC
START:  NOP
        .END START

LZK-387. .DSABL (DIR)
        .DSABL LC
START:  NOP
        .END START

LZK-388. .ERROR (DIR)
        .ERROR "сообщение"
        .END START

LZK-389. .WARN (DIR)
        .WARN "сообщение"
        .END START

LZK-390. .REM (DIR)
        .REM "комментарий"
START:  NOP
        .END START

LZK-391. .MEXIT ВНЕ МАКРОСА
START:  .MEXIT
        HALT
        .END START

LZK-392. .ENDM ВНЕ МАКРОСА
START:  .ENDM
        HALT
        .END START

LZK-393. .ENDR ВНЕ .REPT
START:  .ENDR
        HALT
        .END START

LZK-394. .ELSE ВНЕ .IF
START:  .ELSE
        HALT
        .END START

LZK-395. .ENDC ВНЕ .IF
START:  .ENDC
        HALT
        .END START

LZK-396. ВЛОЖЕННЫЕ .MACRO
        .MACRO OUTER
        .MACRO INNER
        NOP
        .ENDM
        INNER
        .ENDM
START:  OUTER
        HALT
        .END START

LZK-397. .MACRO ВНУТРИ .IF
        .IF 1
        .MACRO M
        NOP
        .ENDM
        .ENDC
START:  M
        HALT
        .END START

LZK-398. .IF ВНУТРИ .MACRO
        .MACRO M A
        .IF \A
        NOP
        .ENDC
        .ENDM
START:  M 1
        HALT
        .END START

LZK-399. .REPT ВНУТРИ .MACRO
        .MACRO M N
        .REPT \N
        NOP
        .ENDR
        .ENDM
START:  M 2
        HALT
        .END START

LZK-400. .MACRO С ЛОКАЛЬНОЙ МЕТКОЙ И .REPT
        .MACRO M
1$:     NOP
        .REPT 2
        BR 1$
        .ENDR
        .ENDM
START:  M
        M
        HALT
        .END START

LZK-401. КОММЕНТАРИЙ В НАЧАЛЕ ФАЙЛА
; комментарий
START:  HALT
        .END START

LZK-402. КОММЕНТАРИЙ В КОНЦЕ ФАЙЛА
START:  HALT
        .END START
; комментарий

LZK-403. ТОЛЬКО КОММЕНТАРИИ
; комментарий 1
; комментарий 2

LZK-404. КОММЕНТАРИЙ С ';' ВНУТРИ
; комментарий с ; внутри
START:  HALT
        .END START

LZK-405. КОММЕНТАРИЙ С КАВЫЧКАМИ
; комментарий с "кавычками"
START:  HALT
        .END START

LZK-406. КОММЕНТАРИЙ С УГЛОВЫМИ СКОБКАМИ
; комментарий с <скобками>
START:  HALT
        .END START

LZK-407. КОММЕНТАРИЙ С '!'
; комментарий с !
START:  HALT
        .END START

LZK-408. ПУСТАЯ СТРОКА С ПРОБЕЛАМИ
   
START:  HALT
        .END START

LZK-409. ПУСТАЯ СТРОКА С ТАБУЛЯЦИЕЙ
	
START:  HALT
        .END START

LZK-410. СТРОКА С ТОЛЬКО ПРОБЕЛОМ И КОММЕНТАРИЕМ
   ; комментарий
START:  HALT
        .END START

LZK-411. СТРОКА С ТОЛЬКО ТАБУЛЯЦИЕЙ И КОММЕНТАРИЕМ
	; комментарий
START:  HALT
        .END START

LZK-412. СТРОКА С МЕТКОЙ И КОММЕНТАРИЕМ
L1: ; комментарий
        NOP
        .END START

LZK-413. СТРОКА С МЕТКОЙ, ПРОБЕЛАМИ И КОММЕНТАРИЕМ
L1:    ; комментарий
        NOP
        .END START

LZK-414. ОТСУТСТВИЕ ПЕРЕВОДА СТРОКИ В КОНЦЕ
START:  HALT
        .END START

LZK-415. CRLF ПЕРЕВОДЫ СТРОК
START:  HALT
        .END START

LZK-416. CR ПЕРЕВОДЫ СТРОК
START:  HALT
        .END START

LZK-417. BOM В НАЧАЛЕ ФАЙЛА
START:  HALT
        .END START

LZK-418. НЕ-ASCII В КОММЕНТАРИИ
; комментарий с кириллицей
START:  HALT
        .END START

LZK-419. НЕ-ASCII В МЕТКЕ
МЕТКА:  NOP
        .END START

LZK-420. НЕ-ASCII В СТРОКЕ
START:  .ASCIIZ "Привет"
        HALT
        .END START

LZK-421. КИРИЛЛИЦА В ИМЕНИ МАКРОСА
        .MACRO МАКРОС
        NOP
        .ENDM
START:  МАКРОС
        HALT
        .END START

LZK-422. ТАБУЛЯЦИЯ МЕЖДУ МНЕМОНИКОЙ И ОПЕРАНДАМИ
START:	MOV	R0,	R1
        HALT
        .END START

LZK-423. НЕСКОЛЬКО ПРОБЕЛОВ МЕЖДУ ОПЕРАНДАМИ
START:  MOV    R0,    R1
        HALT
        .END START

LZK-424. ПРОБЕЛ ПЕРЕД ЗАПЯТОЙ
START:  MOV R0 , R1
        HALT
        .END START

LZK-425. ПРОБЕЛ ПОСЛЕ ЗАПЯТОЙ
START:  MOV R0, R1
        HALT
        .END START

LZK-426. ПРОБЕЛ ВОКРУГ СКОБОК
START:  MOV ( R0 ), R1
        HALT
        .END START

LZK-427. ПРОБЕЛ ВОКРУГ '+'
START:  MOV (R0) + , R1
        HALT
        .END START

LZK-428. ПРОБЕЛ ВОКРУГ '-'
START:  MOV - (R0), R1
        HALT
        .END START

LZK-429. ПРОБЕЛ ВОКРУГ '#'
START:  MOV # 5, R0
        HALT
        .END START

LZK-430. ПРОБЕЛ ВОКРУГ '@'
START:  MOV @ #001000, R0
        HALT
        .END START

LZK-431. ПРОБЕЛ ВОКРУГ '@#'
START:  MOV @# 001000, R0
        HALT
        .END START

LZK-432. ПРОБЕЛ ВОКРУГ ИНДЕКСА
START:  MOV 4 (R0), R1
        HALT
        .END START

LZK-433. ПРОБЕЛ ВОКРУГ РЕГИСТРА
START:  MOV R0 , R1
        HALT
        .END START

LZK-434. ЗАПЯТАЯ БЕЗ ПРОБЕЛА
START:  MOV R0,R1
        HALT
        .END START

LZK-435. ЗАПЯТАЯ С ПРОБЕЛОМ
START:  MOV R0, R1
        HALT
        .END START

LZK-436. НЕСКОЛЬКО ЗАПЯТЫХ
START:  MOV R0, , R1
        HALT
        .END START

LZK-437. ЗАПЯТАЯ В КОНЦЕ ОПЕРАНДОВ
START:  MOV R0, R1,
        HALT
        .END START

LZK-438. ЗАПЯТАЯ В НАЧАЛЕ ОПЕРАНДОВ
START:  MOV , R0, R1
        HALT
        .END START

LZK-439. ОТСУТСТВИЕ ЗАПЯТОЙ МЕЖДУ ОПЕРАНДАМИ
START:  MOV R0 R1
        HALT
        .END START

LZK-440. ОПЕРАНД С ПРОБЕЛОМ ВНУТРИ
START:  MOV 1 + 2, R0
        HALT
        .END START

LZK-441. ОПЕРАНД С УГЛОВЫМИ СКОБКАМИ
START:  MOV <1+2>, R0
        HALT
        .END START

LZK-442. ОПЕРАНД С КОММЕНТАРИЕМ ВНУТРИ
START:  MOV R0, ; комментарий
        R1
        HALT
        .END START

LZK-443. ОПЕРАНД С ПЕРЕНОСОМ ЧЕРЕЗ <...>
START:  MOV <1,
        2>, R0
        HALT
        .END START

LZK-444. МЕТКА С ПРОБЕЛОМ ПЕРЕД ':'
L1 :    NOP
        .END START

LZK-445. МЕТКА С ПРОБЕЛОМ ПОСЛЕ ':'
L1:     NOP
        .END START

LZK-446. МЕТКА БЕЗ ':' С ПРОБЕЛОМ
L1      NOP
        .END START

LZK-447. МЕТКА С ТАБУЛЯЦИЕЙ ПОСЛЕ ':'
L1:	NOP
        .END START

LZK-448. НЕСКОЛЬКО МЕТОК С ПРОБЕЛАМИ
L1: L2:  NOP
        BR L1
        .END START

LZK-449. МЕТКА С КОММЕНТАРИЕМ ПОСЛЕ ':'
L1: ; комментарий
        NOP
        .END START

LZK-450. МЕТКА С ';' ВНУТРИ ИМЕНИ
L;1:    NOP
        .END START

LZK-451. ПЕРЕХОД НА МЕТКУ, ОПРЕДЕЛЁННУЮ ПОСЛЕ .END
START:  BR L1
        .END START
L1:     HALT

LZK-452. МЕТКА, ОПРЕДЕЛЁННАЯ ДО .END, ИСПОЛЬЗУЕТСЯ ПОСЛЕ
L1:     NOP
        .END START
        .WORD L1

LZK-453. .END БЕЗ АРГУМЕНТА
START:  HALT
        .END

LZK-454. .END С НЕОПРЕДЕЛЁННОЙ МЕТКОЙ
START:  HALT
        .END UNKNOWN

LZK-455. .END С МЕТКОЙ, ОПРЕДЕЛЁННОЙ РАНЕЕ
START:  HALT
        .END START

LZK-456. ДВА .END
START:  HALT
        .END START
        .END START

LZK-457. .END В НАЧАЛЕ ФАЙЛА
        .END START
START:  HALT

LZK-458. ПУСТОЙ ФАЙЛ
(пустой)

LZK-459. ФАЙЛ ТОЛЬКО С .END
        .END START

LZK-460. ФАЙЛ ТОЛЬКО С КОММЕНТАРИЯМИ
; только комментарии

LZK-461. .WORD С МЕТКОЙ ПОСЛЕ .END
START:  .WORD L1
        .END START
L1:     NOP

LZK-462. ПЕРЕХОД НА МЕТКУ В ДРУГОМ МАКРОСЕ
        .MACRO M1
L1:     NOP
        .ENDM
        .MACRO M2
        BR L1
        .ENDM
START:  M1
        M2
        HALT
        .END START

LZK-463. ЛОКАЛЬНАЯ МЕТКА ИЗ ДРУГОГО МАКРОСА
        .MACRO M1
1$:     NOP
        .ENDM
        .MACRO M2
        BR 1$
        .ENDM
START:  M1
        M2
        HALT
        .END START

LZK-464. ПЕРЕХОД НА ЛОКАЛЬНУЮ МЕТКУ ВНЕ МАКРОСА
START:  BR 1$
        NOP
1$:     HALT
        .END START

LZK-465. ЛОКАЛЬНАЯ МЕТКА ПОСЛЕ .END
START:  BR 1$
        .END START
1$:     HALT

LZK-466. НЕСКОЛЬКО ЛОКАЛЬНЫХ МЕТОК В МАКРОСЕ
        .MACRO M
1$:     NOP
2$:     NOP
3$:     NOP
        BR 1$
        BR 2$
        BR 3$
        .ENDM
START:  M
        HALT
        .END START

LZK-467. ЛОКАЛЬНЫЕ МЕТКИ ВО ВЛОЖЕННЫХ МАКРОСАХ
        .MACRO INNER
1$:     NOP
        .ENDM
        .MACRO OUTER
        INNER
1$:     NOP
        .ENDM
START:  OUTER
        HALT
        .END START

LZK-468. ПЕРЕХОД НА ЛОКАЛЬНУЮ МЕТКУ ПОСЛЕ .REPT
        .MACRO M
        .REPT 2
1$:     NOP
        .ENDR
        BR 1$
        .ENDM
START:  M
        HALT
        .END START

LZK-469. МЕТКА ВНУТРИ .IF (ИСТИНА)
START:  .IF 1
L1:     NOP
        .ENDC
        BR L1
        HALT
        .END START

LZK-470. МЕТКА ВНУТРИ .IF (ЛОЖЬ)
START:  .IF 0
L1:     NOP
        .ENDC
        BR L1
        HALT
        .END START

LZK-471. МЕТКА ВНУТРИ .MACRO (НЕ ВЫЗВАН)
        .MACRO M
L1:     NOP
        .ENDM
START:  BR L1
        HALT
        .END START

LZK-472. МЕТКА ВНУТРИ .REPT (НУЛЕВОЙ СЧЁТЧИК)
START:  .REPT 0
L1:     NOP
        .ENDR
        BR L1
        HALT
        .END START

LZK-473. .WORD С МЕТКОЙ ВНУТРИ .IF (ЛОЖЬ)
START:  .IF 0
        .WORD L1
        .ENDC
L1:     NOP
        HALT
        .END START

LZK-474. ПОВТОРНОЕ ОПРЕДЕЛЕНИЕ ПОСЛЕ .IF (ЛОЖЬ)
START:  .IF 0
L1:     NOP
        .ENDC
L1:     NOP
        HALT
        .END START

LZK-475. ПОВТОРНОЕ ОПРЕДЕЛЕНИЕ ПОСЛЕ .IF (ИСТИНА)
START:  .IF 1
L1:     NOP
        .ENDC
L1:     NOP
        HALT
        .END START

LZK-476. .EQU ВНУТРИ .IF (ЛОЖЬ)
START:  .IF 0
N       .EQU 5
        .ENDC
        .WORD N
        HALT
        .END START

LZK-477. .EQU ВНУТРИ .IF (ИСТИНА)
START:  .IF 1
N       .EQU 5
        .ENDC
        .WORD N
        HALT
        .END START

LZK-478. .MACRO ВНУТРИ .IF (ЛОЖЬ)
START:  .IF 0
        .MACRO M
        NOP
        .ENDM
        .ENDC
        M
        HALT
        .END START

LZK-479. .MACRO ВНУТРИ .IF (ИСТИНА)
START:  .IF 1
        .MACRO M
        NOP
        .ENDM
        .ENDC
        M
        HALT
        .END START

LZK-480. .REPT ВНУТРИ .IF (ЛОЖЬ)
START:  .IF 0
        .REPT 3
        NOP
        .ENDR
        .ENDC
        HALT
        .END START

LZK-481. .REPT ВНУТРИ .IF (ИСТИНА)
START:  .IF 1
        .REPT 3
        NOP
        .ENDR
        .ENDC
        HALT
        .END START

LZK-482. .IF ВНУТРИ .REPT
START:  .REPT 3
        .IF 1
        NOP
        .ENDC
        .ENDR
        HALT
        .END START

LZK-483. .IF С ПЕРЕМЕННЫМ УСЛОВИЕМ
N       .SET 0
START:  .IF N
        .WORD 1
        .ELSE
        .WORD 2
        .ENDC
N       .SET 1
        .IF N
        .WORD 3
        .ENDC
        HALT
        .END START

LZK-484. .IF С РАЗНЫМИ ОПЕРАТОРАМИ
START:  .IF 1&1
        .WORD 1
        .ENDC
        .IF 1|0
        .WORD 2
        .ENDC
        .IF 1^1
        .WORD 3
        .ENDC
        HALT
        .END START

LZK-485. .IF С ОТРИЦАТЕЛЬНЫМ УСЛОВИЕМ
START:  .IF -1
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-486. .IF С НУЛЕВЫМ УСЛОВИЕМ
START:  .IF 0
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-487. .IFDEF С ЛОКАЛЬНОЙ МЕТКОЙ
START:  .IFDEF 1$
        .WORD 1
        .ENDC
1$:     NOP
        HALT
        .END START

LZK-488. .IFNDEF С ЛОКАЛЬНОЙ МЕТКОЙ
START:  .IFNDEF 1$
        .WORD 1
        .ENDC
1$:     NOP
        HALT
        .END START

LZK-489. .IFDEF С МАКРОСОМ
        .MACRO M
        NOP
        .ENDM
START:  .IFDEF M
        .WORD 1
        .ENDC
        M
        HALT
        .END START

LZK-490. .IFNDEF С МАКРОСОМ
        .MACRO M
        NOP
        .ENDM
START:  .IFNDEF M
        .WORD 1
        .ENDC
        M
        HALT
        .END START

LZK-491. .IFDEF С ДИРЕКТИВОЙ
START:  .IFDEF .WORD
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-492. .IFNDEF С ДИРЕКТИВОЙ
START:  .IFNDEF .WORD
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-493. .IFDEF С ЧИСЛОМ
START:  .IFDEF 5
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-494. .IFNDEF С ЧИСЛОМ
START:  .IFNDEF 5
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-495. .IFDEF С РЕГИСТРОМ
START:  .IFDEF R0
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-496. .IFNDEF С РЕГИСТРОМ
START:  .IFNDEF R0
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-497. ВЛОЖЕННЫЕ .IF С ОШИБКОЙ ВНУТРИ
START:  .IF 1
        .IF 1
        .WORD 000008
        .ENDC
        .ENDC
        HALT
        .END START

LZK-498. ВЛОЖЕННЫЕ .IF С ОШИБКОЙ В ЛОЖНОЙ ВЕТВИ
START:  .IF 1
        .IF 0
        .WORD 000008
        .ENDC
        .ENDC
        HALT
        .END START

LZK-499. .IF С ОШИБКОЙ В УСЛОВИИ
START:  .IF 1/0
        .WORD 1
        .ENDC
        HALT
        .END START

LZK-500. .IF С НЕОПРЕДЕЛЁННЫМ В УСЛОВИИ
START:  .IF UNKNOWN
        .WORD 1
        .ENDC
        HALT
        .END START