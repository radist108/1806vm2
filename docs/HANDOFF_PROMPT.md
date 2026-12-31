1806VM2 MACRO-11 Handoff
Dir: C:\1806VM2 (main@2da7691)
Corpus: 4537 PASS, 0 FAIL
Note: 

2da7691 docs: complete 1806VM2 CPU instruction baseline and verification gaps
246dd2e docs: add baseline list of observed 1806VM2 tokens
ea666b9 docs: add keyboard grammar audit and CPU instruction baseline
7077673 docs(roadmap): check ^A-^R; test(e2e): add DL11 IRQ priority and RTI test
228e588 test(e2e): fix octal R0 assertion and load ISR words into memory
62945c7 test(e2e): fix octal R0 assertion and bootstrap vector contract
b1fd08f test(e2e): add cold bootstrap vector and EMT/RTI context tests; sync docs
dbcba76 test(e2e): preserve boot_disk_image PC and verify R0, MMIO, max_steps
cd9fb92 test(e2e): add assemble-to-boot-and-halt test for 1806VM2
f172d44 feat(asm): support ^R radix prefix and update caret contract test
9e565da docs: update macro loop contracts and caret escape status
62fae1a fix(tests): add missing .ENDM in IRPC_EXIT loop contract