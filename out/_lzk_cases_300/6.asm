M191. Арифметика слева направо
; m191.asm
START:  .WORD 2+3*4
        HALT
        .END START
Должна: 20 (oct), не 14.

M192. Скобки <...>
; m192.asm
START:  .WORD <2+3>*4
        HALT
        .END START
Должна: 20.

M193. Побитовое И
; m193.asm
START:  .WORD 1&3
        HALT
        .END START
Должна: 1.

M194. Побитовое ИЛИ
; m194.asm
START:  .WORD 1|2
        HALT
        .END START
Должна: 3.

M195. Исключающее ИЛИ
; m195.asm
START:  .WORD 3^1
        HALT
        .END START
Должна: 2.

M196. Сдвиг влево
; m196.asm
START:  .WORD 1<<3
        HALT
        .END START
Должна: 8.

M197. Сдвиг вправо
; m197.asm
START:  .WORD 8>>1
        HALT
        .END START
Должна: 4.

M198. Деление
; m198.asm
START:  .WORD 10/2
        HALT
        .END START
Должна: 4 (oct).

M199. Деление на 0
; m199.asm
START:  .WORD 1/0
        HALT
        .END START
Должна: ошибка.

M200. Унарный минус
; m200.asm
START:  .WORD -5
        HALT
        .END START
Должна: 177773.

M201. Восьмеричный литерал
; m201.asm
START:  .WORD 10
        HALT
        .END START
Должна: 8 dec.

M202. Ведущие нули
; m202.asm
START:  .WORD 000010
        HALT
        .END START
Должна: 8 dec.

M203. 8 в восьмеричном
; m203.asm
START:  .WORD 000008
        HALT
        .END START
Должна: [E] invalid octal digit.

M204. 9 в восьмеричном
; m204.asm
START:  .WORD 000009
        HALT
        .END START
Должна: [E] invalid octal digit.

M205. Десятичный с точкой
; m205.asm
START:  .WORD 10.
        HALT
        .END START
Должна: 12 (oct).

M206. ^D
; m206.asm
START:  .WORD ^D10
        HALT
        .END START
Должна: 12 (oct).

M207. ^X
; m207.asm
START:  .WORD ^X0A
        HALT
        .END START
Должна: 12 (oct).

M208. ^O
; m208.asm
START:  .WORD ^O12
        HALT
        .END START
Должна: 12 (oct).

M209. Символьная константа
; m209.asm
START:  .WORD 'A'
        HALT
        .END START
Должна: 101 (oct).

M210. Строка в .WORD
; m210.asm
START:  .WORD "AB"
        HALT
        .END START
Должна: 102101 или ошибка.

M211. Разность адресов
; m211.asm
L1:     NOP
L2:     NOP
        .WORD L2-L1
        .END START
Должна: 1.

M212. Текущий счётчик
; m212.asm
START:  .WORD .
        HALT
        .END START
Должна: адрес .WORD.

M213. Неопределённый символ
; m213.asm
START:  .WORD UNKNOWN
        HALT
        .END START
Должна: U.

M214. Повторное определение
; m214.asm
L1:     NOP
L1:     NOP
        HALT
        .END START
Должна: M.

M215. Переполнение
; m215.asm
START:  .WORD 177777+1
        HALT
        .END START
Должна: ошибка/усечение.

M216. Пустое выражение
; m216.asm
START:  .WORD
        HALT
        .END START
Должна: 0/ошибка.

M217. Лишние операторы
; m217.asm
START:  .WORD 1 2
        HALT
        .END START
Должна: ошибка.

M218. Незакрытая скобка
; m218.asm
START:  .WORD <1+2
        HALT
        .END START
Должна: ошибка.

M219. Пустые скобки
; m219.asm
START:  .WORD ()
        HALT
        .END START
Должна: ошибка.

M220. Двойная запятая
; m220.asm
START:  .WORD 1,,2
        HALT
        .END START
Должна: ошибка.
