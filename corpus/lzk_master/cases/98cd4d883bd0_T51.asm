; T51.asm
START:  ПУСК 9          ; вариант вне диапазона 0..3
        CLRB #1
        MUL R0, R1      ; R=0 чётен; SS=R1; допустимо
        .END START