; m001.asm
START:  CLR R0
        HALT
        .END START
Должна: очистить R0; код 005000; 5 тактов.

M002. COM R0
; m002.asm
START:  COM R0
        HALT
        .END START
Должна: инвертировать все биты R0; код 005100.

M003. INC R0
; m003.asm
START:  INC R0
        HALT
        .END START
Должна: увеличить R0 на 1; код 005200.

M004. DEC R0
; m004.asm
START:  DEC R0
        HALT
        .END START
Должна: уменьшить R0 на 1; код 005300.

M005. NEG R0
; m005.asm
START:  NEG R0
        HALT
        .END START
Должна: изменить знак R0; код 005400.

M006. ADC R0
; m006.asm
START:  ADC R0
        HALT
        .END START
Должна: добавить перенос C к R0; код 005500.

M007. SBC R0
; m007.asm
START:  SBC R0
        HALT
        .END START
Должна: вычесть перенос C из R0; код 005600.

M008. TST R0
; m008.asm
START:  TST R0
        HALT
        .END START
Должна: проверить R0, установить N/Z; код 005700.

M009. ROR R0
; m009.asm
START:  ROR R0
        HALT
        .END START
Должна: циклический сдвиг вправо через C; код 006000.

M010. ROL R0
; m010.asm
START:  ROL R0
        HALT
        .END START
Должна: циклический сдвиг влево через C; код 006100.

M011. ASR R0
; m011.asm
START:  ASR R0
        HALT
        .END START
Должна: арифметический сдвиг вправо; код 006200.

M012. ASL R0
; m012.asm
START:  ASL R0
        HALT
        .END START
Должна: арифметический сдвиг влево; код 006300.

M013. SXT R0
; m013.asm
START:  SXT R0
        HALT
        .END START
Должна: расширить знак N в R0; код 006700.

M014. SWAB R0
; m014.asm
START:  SWAB R0
        HALT
        .END START
Должна: переставить байты R0; код 000300.

M015. MFPS R0
; m015.asm
START:  MFPS R0
        HALT
        .END START
Должна: прочитать ССП в R0; код 106700.

M016. MTPS R0
; m016.asm
START:  MTPS R0
        HALT
        .END START
Должна: записать ССП из R0; код 106400.

M017. CLRB R0
; m017.asm
START:  CLRB R0
        HALT
        .END START
Должна: очистить младший байт R0; код 105000; X=1.

M018. COMB R0
; m018.asm
START:  COMB R0
        HALT
        .END START
Должна: инвертировать младший байт R0; код 105100.

M019. INCB R0
; m019.asm
START:  INCB R0
        HALT
        .END START
Должна: увеличить младший байт R0; код 105200.

M020. DECB R0
; m020.asm
START:  DECB R0
        HALT
        .END START
Должна: уменьшить младший байт R0; код 105300.

M021. NEGB R0
; m021.asm
START:  NEGB R0
        HALT
        .END START
Должна: изменить знак младшего байта R0; код 105400.

M022. ADCB R0
; m022.asm
START:  ADCB R0
        HALT
        .END START
Должна: добавить перенос к байту R0; код 105500.

M023. SBCB R0
; m023.asm
START:  SBCB R0
        HALT
        .END START
Должна: вычесть перенос из байта R0; код 105600.

M024. TSTB R0
; m024.asm
START:  TSTB R0
        HALT
        .END START
Должна: проверить байт R0; код 105700.

M025. RORB R0
; m025.asm
START:  RORB R0
        HALT
        .END START
Должна: циклический сдвиг байта вправо; код 106000.

M026. ROLB R0
; m026.asm
START:  ROLB R0
        HALT
        .END START
Должна: циклический сдвиг байта влево; код 106100.

M027. ASRB R0
; m027.asm
START:  ASRB R0
        HALT
        .END START
Должна: арифметический сдвиг байта вправо; код 106200.

M028. ASLB R0
; m028.asm
START:  ASLB R0
        HALT
        .END START
Должна: арифметический сдвиг байта влево; код 106300.

M029. MOV R0, R1
; m029.asm
START:  MOV R0, R1
        HALT
        .END START
Должна: переслать слово R0 в R1; код 010001.

M030. CMP R0, R1
; m030.asm
START:  CMP R0, R1
        HALT
        .END START
Должна: сравнить R0 и R1; код 020001.

M031. BIT R0, R1
; m031.asm
START:  BIT R0, R1
        HALT
        .END START
Должна: проверить биты R0 & R1; код 030001.

M032. BIC R0, R1
; m032.asm
START:  BIC R0, R1
        HALT
        .END START
Должна: очистить биты R0 в R1; код 040001.

M033. BIS R0, R1
; m033.asm
START:  BIS R0, R1
        HALT
        .END START
Должна: установить биты R0 в R1; код 050001.

M034. ADD R0, R1
; m034.asm
START:  ADD R0, R1
        HALT
        .END START
Должна: сложить R0 и R1; код 060001.

M035. SUB R0, R1
; m035.asm
START:  SUB R0, R1
        HALT
        .END START
Должна: вычесть R0 из R1; код 160001.

M036. XOR R0, R1
; m036.asm
START:  XOR R0, R1
        HALT
        .END START
Должна: исключающее ИЛИ R0 и R1; код 074001 (R=0, DD=1).

M037. MOVB R0, R1
; m037.asm
START:  MOVB R0, R1
        HALT
        .END START
Должна: переслать байт R0 в R1; код 110001.

M038. CMPB R0, R1
; m038.asm
START:  CMPB R0, R1
        HALT
        .END START
Должна: сравнить байты R0 и R1; код 120001.

M039. BITB R0, R1
; m039.asm
START:  BITB R0, R1
        HALT
        .END START
Должна: проверить биты байтов; код 130001.

M040. BICB R0, R1
; m040.asm
START:  BICB R0, R1
        HALT
        .END START
Должна: очистить биты байтов; код 140001.

M041. BISB R0, R1
; m041.asm
START:  BISB R0, R1
        HALT
        .END START
Должна: установить биты байтов; код 150001.

M042. BR L1
; m042.asm
START:  BR L1
L1:     HALT
        .END START
Должна: безусловный переход; код 000400 + смещение.

M043. BNE L1
; m043.asm
START:  BNE L1
L1:     HALT
        .END START
Должна: переход, если не равно; код 001000 + смещение.

M044. BEQ L1
; m044.asm
START:  BEQ L1
L1:     HALT
        .END START
Должна: переход, если равно; код 001400 + смещение.

M045. BPL L1
; m045.asm
START:  BPL L1
L1:     HALT
        .END START
Должна: переход, если плюс; код 100000 + смещение.

M046. BMI L1
; m046.asm
START:  BMI L1
L1:     HALT
        .END START
Должна: переход, если минус; код 100400 + смещение.

M047. BVC L1
; m047.asm
START:  BVC L1
L1:     HALT
        .END START
Должна: переход, если нет переполнения; код 102000 + смещение.

M048. BVS L1
; m048.asm
START:  BVS L1
L1:     HALT
        .END START
Должна: переход, если переполнение; код 102400 + смещение.

M049. BCC L1
; m049.asm
START:  BCC L1
L1:     HALT
        .END START
Должна: переход, если нет переноса; код 103000 + смещение.

M050. BCS L1
; m050.asm
START:  BCS L1
L1:     HALT
        .END START
Должна: переход, если перенос; код 103400 + смещение.

M051. BGE L1
; m051.asm
START:  BGE L1
L1:     HALT
        .END START
Должна: переход, если больше или равно; код 002000 + смещение.

M052. BLT L1
; m052.asm
START:  BLT L1
L1:     HALT
        .END START
Должна: переход, если меньше; код 002400 + смещение.

M053. BGT L1
; m053.asm
START:  BGT L1
L1:     HALT
        .END START
Должна: переход, если больше; код 003000 + смещение.

M054. BLE L1
; m054.asm
START:  BLE L1
L1:     HALT
        .END START
Должна: переход, если меньше или равно; код 003400 + смещение.

M055. BHI L1
; m055.asm
START:  BHI L1
L1:     HALT
        .END START
Должна: переход, если больше; код 101000 + смещение.

M056. BLOS L1
; m056.asm
START:  BLOS L1
L1:     HALT
        .END START
Должна: переход, если меньше или равно; код 101400 + смещение.

M057. JMP L1
; m057.asm
START:  JMP L1
L1:     HALT
        .END START
Должна: безусловный переход; код 0001DD.

M058. JSR R5, SUB1
; m058.asm
START:  JSR R5, SUB1
        HALT
SUB1:   RTS R5
        .END START
Должна: вызов подпрограммы; код 004RDD; возврат RTS R5.

M059. RTS R5
; m059.asm
SUB1:   RTS R5
        .END START
Должна: возврат из подпрограммы; код 000205.

M060. MARK 0
; m060.asm
START:  MARK 0
        HALT
        .END START
Должна: восстановить УС; код 006400.

M061. SOB R4, START
; m061.asm
START:  SOB R4, START
        HALT
        .END START
Должна: вычесть 1 из R4 и перейти; код 0774NN.

M062. HALT
; m062.asm
START:  HALT
        .END START
Должна: остановить процессор; код 000000.

M063. WAIT
; m063.asm
START:  WAIT
        .END START
Должна: ожидание; код 000001.

M064. RESET
; m064.asm
START:  RESET
        .END START
Должна: сброс внешних устройств; код 000005.

M065. NOP
; m065.asm
START:  NOP
        .END START
Должна: нет операции; код 000240.

M066. CLC
; m066.asm
START:  CLC
        .END START
Должна: очистить C; код 000241.

M067. CLV
; m067.asm
START:  CLV
        .END START
Должна: очистить V; код 000242.

M068. CLZ
; m068.asm
START:  CLZ
        .END START
Должна: очистить Z; код 000244.

M069. CLN
; m069.asm
START:  CLN
        .END START
Должна: очистить N; код 000250.

M070. CCC
; m070.asm
START:  CCC
        .END START
Должна: очистить N,Z,V,C; код 000257.

M071. SEC
; m071.asm
START:  SEC
        .END START
Должна: установить C; код 000261.

M072. SEV
; m072.asm
START:  SEV
        .END START
Должна: установить V; код 000262.

M073. SEZ
; m073.asm
START:  SEZ
        .END START
Должна: установить Z; код 000264.

M074. SEN
; m074.asm
START:  SEN
        .END START
Должна: установить N; код 000270.

M075. SCC
; m075.asm
START:  SCC
        .END START
Должна: установить N,Z,V,C; код 000277.

M076. MUL R0, R2
; m076.asm
START:  MUL R0, R2
        HALT
        .END START
Должна: умножить R2 на R0, результат в R0:R1; код 070RSS (R=0, SS=R2).

M077. DIV R0, R2
; m077.asm
START:  DIV R0, R2
        HALT
        .END START
Должна: разделить R0:R1 на R2; код 071RSS (R=0, SS=R2).

M078. ASH R0, R2
; m078.asm
START:  ASH R0, R2
        HALT
        .END START
Должна: сдвинуть R2 на R0 разрядов; код 072RSS (R=0, SS=R2).

M079. ASHC R0, R2
; m079.asm
START:  ASHC R0, R2
        HALT
        .END START
Должна: сдвинуть двойное слово R2:R3 на R0; код 073RSS (R=0, SS=R2).

M080. ПУСК
; m080.asm
START:  ПУСК
        HALT
        .END START
Должна: спецкоманда ПУСК; код 000010 (вариант 0).

M081. ШАГ
; m081.asm
START:  ШАГ
        HALT
        .END START
Должна: спецкоманда ШАГ; код 000014 (вариант 0).

M082. ЧПТ
; m082.asm
START:  ЧПТ
        HALT
        .END START
Должна: спецкоманда ЧПТ; код 000020 (вариант 0).

M083. ЧЧП
; m083.asm
START:  ЧЧП
        HALT
        .END START
Должна: спецкоманда ЧЧП; код 000021.

M084. ЧКСК
; m084.asm
START:  ЧКСК
        HALT
        .END START
Должна: спецкоманда ЧКСК; код 000022 (вариант 0).

M085. ЧКСП
; m085.asm
START:  ЧКСП
        HALT
        .END START
Должна: спецкоманда ЧКСП; код 000024 (вариант 0).

M086. ЗЧП
; m086.asm
START:  ЗЧП
        HALT
        .END START
Должна: спецкоманда ЗЧП; код 000031.

M087. ЗКСК
; m087.asm
START:  ЗКСК
        HALT
        .END START
Должна: спецкоманда ЗКСК; код 000032 (вариант 0).

M088. ЗКСП
; m088.asm
START:  ЗКСП
        HALT
        .END START
Должна: спецкоманда ЗКСП; код 000034 (вариант 0).
