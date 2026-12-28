M161. Макрос без параметров
; m161.asm
        .MACRO M
        NOP
        .ENDM
START:  M
        HALT
        .END START
Должна: развернуть NOP.

M162. Макрос с 1 параметром
; m162.asm
        .MACRO M X
        MOV #\X, R0
        .ENDM
START:  M 5
        HALT
        .END START
Должна: MOV #5, R0.

M163. Макрос с 2 параметрами
; m163.asm
        .MACRO M A, B
        .WORD \A, \B
        .ENDM
START:  M 1, 2
        HALT
        .END START
Должна: .WORD 1,2.

M164. Ключевой аргумент
; m164.asm
        .MACRO M A=B
        .WORD \A
        .ENDM
START:  M A=5
        HALT
        .END START
Должна: .WORD 5.

M165. Аргумент по умолчанию
; m165.asm
        .MACRO M A=B
        .WORD \A
        .ENDM
START:  M
        HALT
        .END START
Должна: .WORD B.

M166. \N
; m166.asm
        .MACRO M
        .WORD \N
        .ENDM
START:  M 5
        HALT
        .END START
Должна: .WORD 5.

M167. \N1, \N2
; m167.asm
        .MACRO M
        .WORD \N1, \N2
        .ENDM
START:  M 1, 2
        HALT
        .END START
Должна: .WORD 1,2.

M168. \NAME
; m168.asm
        .MACRO M X
        .WORD \X
        .ENDM
START:  M 5
        HALT
        .END START
Должна: .WORD 5.

M169. \?
; m169.asm
        .MACRO M
        .WORD \?
        .ENDM
START:  M
        HALT
        .END START
Должна: уникальный номер.

M170. Конкатенация
; m170.asm
        .MACRO M X
        L\X:
        .ENDM
START:  M 1
        BR L1
        HALT
        .END START
Должна: метка L1.

M171. Аргумент <...>
; m171.asm
        .MACRO M A
        .WORD \A
        .ENDM
START:  M <1,2>
        HALT
        .END START
Должна: один аргумент 1,2.

M172. Пустой аргумент
; m172.asm
        .MACRO M A, B
        .WORD \A, \B
        .ENDM
START:  M , 5
        HALT
        .END START
Должна: A=0, B=5.

M173. Строковый аргумент
; m173.asm
        .MACRO M A
        .ASCIIZ \A
        .ENDM
START:  M "AB"
        HALT
        .END START
Должна: .ASCIIZ "AB".

M174. Локальная метка в макросе
; m174.asm
        .MACRO M
1$:     NOP
        BR 1$
        .ENDM
START:  M
        HALT
        .END START
Должна: уникальная 1$; переход корректен.

M175. Два вызова макроса с локальной
; m175.asm
        .MACRO M
1$:     NOP
        .ENDM
START:  M
        M
        HALT
        .END START
Должна: две уникальные 1$.

M176. Вложенные макросы
; m176.asm
        .MACRO A
        NOP
        .ENDM
        .MACRO B
        A
        .ENDM
START:  B
        HALT
        .END START
Должна: NOP.

M177. Макрос, определяющий макрос
; m177.asm
        .MACRO DEF
        .MACRO INNER
        NOP
        .ENDM
        .ENDM
START:  DEF
        INNER
        HALT
        .END START
Должна: NOP.

M178. .REPT внутри макроса
; m178.asm
        .MACRO M N
        .REPT \N
        NOP
        .ENDR
        .ENDM
START:  M 3
        HALT
        .END START
Должна: 3 NOP.

M179. .IF внутри макроса
; m179.asm
        .MACRO M A
        .IF \A
        NOP
        .ENDC
        .ENDM
START:  M 1
        HALT
        .END START
Должна: NOP.

M180. .IRP внутри макроса
; m180.asm
        .MACRO M
        .IRP X,<1,2,3>
        .WORD \X
        .ENDR
        .ENDM
START:  M
        HALT
        .END START
Должна: .WORD 1,2,3.

M181. .MEXIT
; m181.asm
        .MACRO M
        NOP
        .MEXIT
        HALT
        .ENDM
START:  M
        HALT
        .END START
Должна: NOP; HALT после .MEXIT не генерируется.

M182. .NARG
; m182.asm
        .MACRO M A, B
        .WORD .NARG
        .ENDM
START:  M 1, 2
        HALT
        .END START
Должна: .WORD 2.

M183. .NCHR
; m183.asm
        .MACRO M A
        .WORD .NCHR A
        .ENDM
START:  M ABC
        HALT
        .END START
Должна: .WORD 3.

M184. .NTYPE
; m184.asm
        .MACRO M A
        .WORD .NTYPE A
        .ENDM
START:  M 5
        HALT
        .END START
Должна: тип аргумента.

M185. Рекурсия макроса
; m185.asm
        .MACRO M
        M
        .ENDM
START:  M
        HALT
        .END START
Должна: ошибка/предел.

M186. Нет .ENDM
; m186.asm
        .MACRO M
        NOP
START:  M
        HALT
        .END START
Должна: ошибка.

M187. Неопределённый макрос
; m187.asm
START:  UNKNOWN
        HALT
        .END START
Должна: ошибка.

M188. Лишний аргумент
; m188.asm
        .MACRO M A
        .WORD \A
        .ENDM
START:  M 1, 2
        HALT
        .END START
Должна: ошибка/лишний аргумент.

M189. Недостающий аргумент
; m189.asm
        .MACRO M A, B
        .WORD \A, \B
        .ENDM
START:  M 1
        HALT
        .END START
Должна: B=0.

M190. Пустое тело макроса
; m190.asm
        .MACRO EMPTY
        .ENDM
START:  EMPTY
        HALT
        .END START
Должна: ничего не генерируется.
