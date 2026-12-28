.MACRO M A
        .ASCIIZ \A
        .ENDM
START:  M "AB"
        HALT
        .END START