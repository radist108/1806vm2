M271. Метка вперёд в переходе
; m271.asm
START:  BR L1
L1:     HALT
        .END START
Должна: разрешить L1 во 2-м проходе.

M272. Метка вперёд в .WORD
; m272.asm
START:  .WORD L1
L1:     NOP
        HALT
        .END START
Должна: разрешить L1.

M273. Метка вперёд в выражении
; m273.asm
START:  .WORD L1-START
L1:     NOP
        HALT
        .END START
Должна: разрешить разность.

M274. Стабилизация размеров
; m274.asm
START:  BR L1
        .WORD L1
L1:     NOP
        HALT
        .END START
Должна: стабилизировать за 2 прохода.

M275. Повторное определение
; m275.asm
L1:     NOP
L1:     NOP
        HALT
        .END START
Должна: ошибка M.

M276. Неопределённый в конце
; m276.asm
START:  BR UNKNOWN
        HALT
        .END START
Должна: ошибка U.

M277. ORG и метка после
; m277.asm
        ORG 001000
L1:     NOP
        HALT
        .END START
Должна: L1=001000.

M278. ORG и метка до
; m278.asm
L1:     NOP
        ORG 001000
        HALT
        .END START
Должна: L1=000000/001000.

M279. Несколько ORG
; m279.asm
        ORG 001000
L1:     NOP
        ORG 002000
L2:     NOP
        .END START
Должна: L1=001000, L2=002000.

M280. Выравнивание меток
; m280.asm
        .BYTE 1
L1:     .WORD 2
        .END START
Должна: L1 чётный.

M281. Байтовая метка
; m281.asm
L1:     .BYTE 1
        .END START
Должна: L1 любой.

M282. .EVEN и метка
; m282.asm
        .BYTE 1
        .EVEN
L1:     .WORD 2
        .END START
Должна: L1 чётный.

M283. .ODD и метка
; m283.asm
        .EVEN
        .ODD
L1:     .BYTE 2
        .END START
Должна: L1 нечётный.

M284. Локальная метка
; m284.asm
START:  NOP
1$:     NOP
        BR 1$
        HALT
        .END START
Должна: переход на 1$.

M285. Повтор локальной
; m285.asm
START:  NOP
1$:     NOP
        BR 1$
1$:     NOP
        BR 1$
        HALT
        .END START
Должна: область действия.

M286. Локальная в макросе
; m286.asm
        .MACRO M
1$:     NOP
        BR 1$
        .ENDM
START:  M
        HALT
        .END START
Должна: уникальная 1$.

M287. Два макроса с 1$
; m287.asm
        .MACRO M1
1$:     NOP
        .ENDM
        .MACRO M2
1$:     NOP
        .ENDM
START:  M1
        M2
        HALT
        .END START
Должна: уникальные 1$.

M288. Локальная в .REPT
; m288.asm
START:  .REPT 2
1$:     NOP
        .ENDR
        HALT
        .END START
Должна: уникальные 1$.

M289. Локальная после .END
; m289.asm
START:  BR 1$
        .END START
1$:     HALT
Должна: ошибка U/игнор.

M290. Метка после .END
; m290.asm
START:  BR L1
        .END START
L1:     HALT
Должна: ошибка U/игнор.

M291. .WORD с меткой после .END
; m291.asm
START:  .WORD L1
        .END START
L1:     NOP
Должна: ошибка U/игнор.

M292. .END без аргумента
; m292.asm
START:  HALT
        .END
Должна: допустимо/ошибка по спецификации.

M293. .END с неопределённой
; m293.asm
START:  HALT
        .END UNKNOWN
Должна: ошибка U.

M294. .END с меткой
; m294.asm
START:  HALT
        .END START
Должна: стартовый адрес START.

M295. Код после .END
; m295.asm
START:  HALT
        .END START
        NOP
        HALT
Должна: код после .END не собирается.

M296. Комментарий после .END
; m296.asm
START:  HALT
        .END START
; комментарий
Должна: комментарий игнорируется.

M297. .REM
; m297.asm
        .REM "комментарий"
START:  HALT
        .END START
Должна: строка не собирается.

M298. .TITLE/.SBTTL
; m298.asm
        .TITLE "T"
        .SBTTL "S"
START:  HALT
        .END START
Должна: заголовки в листинге.

M299. .IDENT
; m299.asm
        .IDENT "ID"
START:  HALT
        .END START
Должна: идентификация.

M300. Пустой листинг
; m300.asm
        .END START
Должна: только вектор сброса.
