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