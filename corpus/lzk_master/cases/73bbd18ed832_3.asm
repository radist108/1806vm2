M111. Переход +127 слов
; m111.asm
START:  BR L1
        .BLKW 127
L1:     HALT
        .END START
Должна: смещение +127 допустимо.

M112. Переход +128 слов
; m112.asm
START:  BR L1
        .BLKW 128
L1:     HALT
        .END START
Должна: ошибка выхода за диапазон.

M113. Переход −128 слов
; m113.asm
L1:     HALT
        .BLKW 127
START:  BR L1
        .END START
Должна: смещение −128 допустимо.

M114. Переход нечётный
; m114.asm
START:  BR L1
        .BYTE 1
L1:     HALT
        .END START
Должна: ошибка нечётного смещения.

M115. Переход на себя
; m115.asm
L1:     BR L1
        .END START
Должна: смещение −1 слово.

M116. Переход через .WORD
; m116.asm
START:  BR L1
        .WORD 1
L1:     HALT
        .END START
Должна: смещение +2 слова.

M117. Переход через .BYTE
; m117.asm
START:  BR L1
        .BYTE 1
L1:     HALT
        .END START
Должна: ошибка нечётного смещения.

M118. SOB +63
; m118.asm
START:  SOB R4, L1
        .BLKW 63
L1:     HALT
        .END START
Должна: смещение 63 допустимо.

M119. SOB +64
; m119.asm
START:  SOB R4, L1
        .BLKW 64
L1:     HALT
        .END START
Должна: ошибка выхода за диапазон.

M120. SOB 0
; m120.asm
START:  SOB R4, START
        HALT
        .END START
Должна: смещение 0.
