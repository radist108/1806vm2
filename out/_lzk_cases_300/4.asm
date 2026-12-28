M121. ORG вперёд
; m121.asm
        ORG 001000
START:  NOP
        HALT
        .END START
Должна: код по адресу 001000.

M122. ORG назад
; m122.asm
        ORG 002000
START:  NOP
        ORG 001000
        NOP
        HALT
        .END START
Должна: переход адреса назад.

M123. .WORD
; m123.asm
START:  .WORD 1, 2, 3
        HALT
        .END START
Должна: разместить три слова.

M124. .BYTE
; m124.asm
START:  .BYTE 1, 2, 3
        HALT
        .END START
Должна: разместить три байта.

M125. .ASCIIZ
; m125.asm
START:  .ASCIIZ "ABC"
        HALT
        .END START
Должна: строка + нулевой терминатор.

M126. .ASCII
; m126.asm
START:  .ASCII "ABC"
        HALT
        .END START
Должна: строка без терминатора.

M127. .BLKW
; m127.asm
START:  .BLKW 4
        HALT
        .END START
Должна: 4 слова нулей.

M128. .BLKB
; m128.asm
START:  .BLKB 4
        HALT
        .END START
Должна: 4 байта нулей.

M129. .EVEN
; m129.asm
START:  .BYTE 1
        .EVEN
        .WORD 2
        HALT
        .END START
Должна: выравнивание по чётному адресу.

M130. .ODD
; m130.asm
START:  .EVEN
        .ODD
        .BYTE 1
        HALT
        .END START
Должна: выравнивание по нечётному адресу.

M131. .EQU
; m131.asm
N       .EQU 5
START:  .WORD N
        HALT
        .END START
Должна: N=5; .WORD 5.

M132. .SET
; m132.asm
N       .SET 5
START:  .WORD N
N       .SET 6
        .WORD N
        HALT
        .END START
Должна: переопределение 5 → 6.

M133. .ASSIGN
; m133.asm
N       .ASSIGN 5
START:  .WORD N
N       .ASSIGN 6
        .WORD N
        HALT
        .END START
Должна: переопределение 5 → 6.

M134. .IF истина
; m134.asm
START:  .IF 1
        .WORD 1
        .ENDC
        HALT
        .END START
Должна: .WORD 1.

M135. .IF ложь
; m135.asm
START:  .IF 0
        .WORD 1
        .ENDC
        HALT
        .END START
Должна: .WORD 1 подавлено.

M136. .IFDEF
; m136.asm
N       .EQU 1
START:  .IFDEF N
        .WORD 1
        .ENDC
        HALT
        .END START
Должна: .WORD 1.

M137. .IFNDEF
; m137.asm
START:  .IFNDEF N
        .WORD 1
        .ENDC
        HALT
        .END START
Должна: .WORD 1.

M138. .ELSE
; m138.asm
START:  .IF 0
        .WORD 1
        .ELSE
        .WORD 2
        .ENDC
        HALT
        .END START
Должна: .WORD 2.

M139. .MACRO
; m139.asm
        .MACRO NOP2
        NOP
        NOP
        .ENDM
START:  NOP2
        HALT
        .END START
Должна: два NOP.

M140. .ENDM
; m140.asm
        .MACRO M
        NOP
        .ENDM
START:  M
        HALT
        .END START
Должна: завершение макроса.

M141. .REPT
; m141.asm
START:  .REPT 3
        NOP
        .ENDR
        HALT
        .END START
Должна: три NOP.

M142. .ENDR
; m142.asm
START:  .REPT 2
        NOP
        .ENDR
        HALT
        .END START
Должна: завершение .REPT.

M143. .IRP
; m143.asm
START:  .IRP X,<1,2,3>
        .WORD \X
        .ENDR
        HALT
        .END START
Должна: .WORD 1,2,3.

M144. .IRPC
; m144.asm
START:  .IRPC X,ABC
        .BYTE \X
        .ENDR
        HALT
        .END START
Должна: байты A,B,C.

M145. .END
; m145.asm
START:  HALT
        .END START
Должна: конец исходника; стартовый адрес START.

M146. .TITLE
; m146.asm
        .TITLE "TEST"
START:  NOP
        HALT
        .END START
Должна: заголовок листинга (DIR).

M147. .SBTTL
; m147.asm
        .SBTTL "SUB"
START:  NOP
        HALT
        .END START
Должна: подзаголовок (DIR).

M148. .IDENT
; m148.asm
        .IDENT "ID"
START:  NOP
        HALT
        .END START
Должна: идентификация (DIR).

M149. .LIST
; m149.asm
        .LIST
START:  NOP
        HALT
        .END START
Должна: включить листинг (DIR).

M150. .NLIST
; m150.asm
        .NLIST
START:  NOP
        HALT
        .END START
Должна: выключить листинг (DIR).

M151. .PAGE
; m151.asm
        .PAGE
START:  NOP
        HALT
        .END START
Должна: разбиение листинга (DIR).

M152. .REM
; m152.asm
        .REM "комментарий"
START:  NOP
        HALT
        .END START
Должна: комментарий-строка (DIR).

M153. .ERROR
; m153.asm
        .ERROR "msg"
        .END START
Должна: принудительная ошибка (DIR).

M154. .WARN
; m154.asm
        .WARN "msg"
        .END START
Должна: принудительное предупреждение (DIR).

M155. .RADIX
; m155.asm
        .RADIX 10
        .WORD 10
        .END START
Должна: смена системы счисления (DIR).

M156. .PSECT
; m156.asm
        .PSECT CODE, ABS
START:  NOP
        HALT
        .END START
Должна: секция (DIR).

M157. .CSECT
; m157.asm
        .CSECT CODE
START:  NOP
        HALT
        .END START
Должна: секция (DIR).

M158. .DSECT
; m158.asm
        .DSECT DATA
START:  NOP
        HALT
        .END START
Должна: секция (DIR).

M159. .ENABL
; m159.asm
        .ENABL LC
START:  NOP
        HALT
        .END START
Должна: включение режима (DIR).

M160. .DSABL
; m160.asm
        .DSABL LC
START:  NOP
        HALT
        .END START
Должна: выключение режима (DIR).
