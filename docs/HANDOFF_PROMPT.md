1806VM2 MACRO-11 Handoff
Dir: C:\1806VM2 (main@a9c0437)
Corpus: 4537 PASS, 0 FAIL
Note: 4537 PASS, 0 FAIL

a9c0437 feat(pipeline,tests): exclude mnemonics/directives from relocs and test macro concat/autolabel
a9b62e8 feat(listing,pipeline,tests): emit PROGRAM SECTIONS in dec listing, filter reg relocs, add parity tests
89b34a5 feat(pipeline): parse .PSECT attributes and populate globals/relocations
17c7e9a feat(pipeline): support .ASECT and emit psects/globals/relocations payload metadata
f18eabf feat(cond): support .IFT/.IFF/.IFTF and MACRO-11 predicates in sym_cond_1806
69a203d feat(macros): support quote concatenation and backslash auto-labels in MacroPreprocessor
7421258 chore(macros): remove legacy .bak_* artifacts
e012ae9 feat(macros): add .IRPC, .MEXIT alias, and basic .NARG/.NCHR in MacroPreprocessor
53ede71 docs(1806): sync ISA_STATUS and PROJECT_CONTEXT with ebeeb20 (9.933s)
ebeeb20 fix(listing): keep int addr in _decode_row_addr/_meta_addr_to_oct, add public_symbols
50bda80 docs(1806): add PROJECT_CONTEXT and sync ISA_STATUS with 16890b4
16890b4 fix(listing): guard reloc_markers, preserve stack options, sync ISA_STATUS