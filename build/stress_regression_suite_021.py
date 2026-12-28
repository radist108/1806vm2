from __future__ import annotations

import random
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Tuple

ROOT = Path(r"C:\1806VM2")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import pipeline_1806 as pipe  # noqa: E402

LEAK_TOKENS = ("__MF_", "__L_")


@dataclass
class TestCase:
    case_id: str
    category: str
    expect_ok: bool
    source: str
    check: Optional[Callable[[bool, str, object], Optional[str]]] = None


def _has_leak(msg: str, meta: object) -> bool:
    blob = f"{msg}\n{meta!r}".upper()
    return any(tok in blob for tok in LEAK_TOKENS)


def _assert_clean_fail(ok: bool, msg: str, meta: object) -> Optional[str]:
    if ok:
        return f"expected FAIL, got OK: {msg!r}"
    if not msg.startswith("ASSEMBLE: FAIL"):
        return f"expected ASSEMBLE: FAIL prefix, got: {msg!r}"
    if _has_leak(msg, meta):
        return f"internal marker leak in fail output: msg={msg!r} meta={meta!r}"
    return None


def _assert_clean_ok(ok: bool, msg: str, meta: object) -> Optional[str]:
    if not ok:
        return f"expected OK, got FAIL: {msg!r}"
    if not msg.startswith("ASSEMBLE: OK"):
        return f"expected ASSEMBLE: OK prefix, got: {msg!r}"
    if _has_leak(msg, meta):
        return f"internal marker leak in ok output: msg={msg!r} meta={meta!r}"
    return None


def _build_corpus() -> List[TestCase]:
    cases: List[TestCase] = []

    # 1. Macros & escaping
    cases.append(TestCase(
        "STR-MAC-01", "macro", True,
        "ORG 1000\n.MACRO CLR_PAIR A, B\nCLR \A\nCLR \B\n.ENDM\n"
        "START: CLR_PAIR R0, R1\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-MAC-02", "macro", True,
        "ORG 1000\n.MACRO LOOP_DEC REG, CNT\nMOV #\CNT,\REG\n1$: DEC \REG\nBNE 1$\n.ENDM\n"
        "START: LOOP_DEC R0, 3\nLOOP_DEC R1, 5\nLOOP_DEC R2, 2\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-MAC-03", "macro", True,
        "ORG 1000\n.MACRO L1 X\n1$: DEC \X\nBNE 1$\n.ENDM\n"
        ".MACRO L2 A, B\nL1 \A\nL1 \B\n.ENDM\n"
        ".MACRO L3 P, Q\nL2 \P, \Q\n.ENDM\n"
        "START: MOV #2,R0\nMOV #3,R1\nL3 R0, R1\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-MAC-04", "macro", True,
        "ORG 1000\n.macro tiny_inc reg\n; comment without escape\ninc \\reg\n.endm\nSTART: tiny_inc r0\nTINY_INC R1\nHalt\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-MAC-05", "macro", True,
        "ORG 1000\n.MACRO NOP_MAC\n.ENDM\n"
        "START: NOP_MAC\nNOP_MAC\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-MAC-06", "macro", True,
        "ORG 1000\n.MACRO PUSH_VAL V\nMOV \V,-(SP)\n.ENDM\n"
        ".MACRO POP_VAL D\nMOV (SP)+,\D\n.ENDM\n"
        "START: MOV #100,R0\nPUSH_VAL R0\nPOP_VAL R1\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-MAC-07", "macro", True,
        "ORG 1000\n.MACRO IDX_COPY SRC, DST, OFF\nMOV \OFF(\SRC),\OFF(\DST)\n.ENDM\n"
        "START: IDX_COPY R0, R1, 4\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-MAC-08", "macro", True,
        "ORG 1000\n.MACRO SWAP A, B, TMP\nMOV \A,\TMP\nMOV \B,\A\nMOV \TMP,\B\n.ENDM\n"
        "START: MOV #1,R0\nMOV #2,R1\nSWAP R0, R1, R2\nSWAP R1, R2, R0\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-MAC-09", "macro", True,
        "ORG 1000\n.MACRO PREFIX_SHADOW A, ADDR\nMOV \ADDR,\A\n.ENDM\n"
        "START: MOV #BUF,R1\nPREFIX_SHADOW R0, R1\nHALT\nBUF: .WORD 77\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-MAC-10", "macro", True,
        "ORG 1000\n.MACRO INDIRECT_CALL PTR\nJSR PC,@\PTR\n.ENDM\n"
        "START: MOV #SUBA,R3\nINDIRECT_CALL R3\nHALT\nSUBA: INC R0\nRTS PC\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-MAC-11", "macro", True,
        "ORG 1000\n.MACRO BIT_SET REG, MASK\nBIS #\MASK,\REG\n.ENDM\n"
        ".MACRO BIT_CLR REG, MASK\nBIC #\MASK,\REG\n.ENDM\n"
        "START: CLR R0\nBIT_SET R0, 7\nBIT_CLR R0, 2\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-MAC-12", "macro", True,
        "ORG 1000\n.MACRO SAVE_REGS\nMOV R0,-(SP)\nMOV R1,-(SP)\nMOV R2,-(SP)\n.ENDM\n"
        ".MACRO REST_REGS\nMOV (SP)+,R2\nMOV (SP)+,R1\nMOV (SP)+,R0\n.ENDM\n"
        "START: SAVE_REGS\nNOP\nREST_REGS\nHALT\n.END START\n",
        _assert_clean_ok,
    ))

    # 2. .REPT & block balance
    cases.append(TestCase(
        "STR-REPT-01", "rept", True,
        "ORG 1000\nSTART:\n.REPT 8\nNOP\n.ENDR\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-REPT-02", "rept", True,
        "ORG 1000\nSTART:\n.REPT 0\nMOV #777,R0\n.ENDR\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-REPT-03", "rept", True,
        "ORG 1000\nSTART: MOV #0,R0\n.REPT 3\nINC R0\n.REPT 2\nASL R0\n.ENDR\n.ENDR\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-REPT-04", "rept", False,
        "ORG 1000\nSTART: .ENDR\nHALT\n.END START\n",
        _assert_clean_fail,
    ))
    cases.append(TestCase(
        "STR-REPT-05", "rept", False,
        "ORG 1000\nSTART: .ENDM\nHALT\n.END START\n",
        _assert_clean_fail,
    ))
    cases.append(TestCase(
        "STR-REPT-06", "rept", False,
        "ORG 1000\n.MACRO M1\nNOP\n.REPT 2\nINC R0\n.ENDM\n.ENDR\nSTART: HALT\n.END START\n",
        _assert_clean_fail,
    ))
    cases.append(TestCase(
        "STR-REPT-07", "rept", False,
        "ORG 1000\n.REPT 4\nNOP\nSTART: HALT\n.END START\n",
        _assert_clean_fail,
    ))
    cases.append(TestCase(
        "STR-REPT-08", "rept", False,
        "ORG 1000\n.MACRO UNTERM\nINC R0\nSTART: HALT\n.END START\n",
        _assert_clean_fail,
    ))
    cases.append(TestCase(
        "STR-REPT-09", "rept", True,
        "ORG 1000\nSTART: CLR R0\n.REPT 2\n.REPT 2\n.REPT 2\nINC R0\n.ENDR\n.ENDR\n.ENDR\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-REPT-10", "rept", True,
        "ORG 1000\nSTART: MOV #0,R0\n.REPT 4\n; comment inside rept\nADD #1,R0\n.ENDR\nHALT\n.END START\n",
        _assert_clean_ok,
    ))

    # 3. ORG & layout
    cases.append(TestCase(
        "STR-ORG-01", "org", True,
        "ORG 2000\nSTART: MOV #5,R0\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ORG-02", "org", True,
        "ORG 1000\nSTART: BR NEXT\nORG 1200\nNEXT: HALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ORG-03", "org", False,
        "ORG 777777\nSTART: HALT\n.END START\n",
        _assert_clean_fail,
    ))
    cases.append(TestCase(
        "STR-ORG-04", "org", False,
        "ORG -10\nSTART: HALT\n.END START\n",
        _assert_clean_fail,
    ))
    cases.append(TestCase(
        "STR-ORG-05", "org", True,
        "ORG 1000 ; trailing comment\nSTART: NOP\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ORG-06", "org", True,
        "ORG 1000\nSTART: JMP S1\nORG 1400\nS1: JMP S2\nORG 2000\nS2: HALT\n.END START\n",
        _assert_clean_ok,
    ))

    # 4. PDP-11 / 1806VM2 programs
    cases.append(TestCase(
        "STR-ALG-01", "algo", True,
        "ORG 1000\nSTART: MOV #BUF,R1\nMOV #4,R2\n"
        "LOOP: CLR (R1)+\nDEC R2\nBNE LOOP\nHALT\nBUF: .BLKW 4\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-02", "algo", True,
        "ORG 1000\nSTART: MOV #TAB,R0\nMOV (R0)+,R1\nMOV (R0),R2\nADD R1,R2\nHALT\n"
        "TAB: .WORD 10, 20, 30, 40\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-03", "algo", True,
        "ORG 1000\nSTART: MOV #177777,R0\nBIC #17,R0\nBIS #5,R0\nXOR R0,R1\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-04", "algo", True,
        "ORG 1000\nSTART: JSR PC,SUB1\nHALT\n"
        "SUB1: INC R0\nTST R0\nBEQ DONE\nRTS PC\nDONE: CLR R0\nRTS PC\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-05", "algo", True,
        "ORG 1000\nSTART: MOV #MSG,R0\nMOVB (R0),R1\nHALT\n"
        "MSG: .BYTE 101\n.BYTE 102\n.BYTE 103\n.BYTE 0\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-06", "algo", True,
        "ORG 1000\nSTART: MOV #SRC,R0\nMOV #DST,R1\nMOV #4,R2\n"
        "CPY: MOV (R0)+,(R1)+\nDEC R2\nBNE CPY\nHALT\n"
        "SRC: .WORD 1, 2, 3, 4\nDST: .BLKW 4\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-07", "algo", True,
        "ORG 1000\nSTART: CLR R0\nMOV #5,R1\n"
        "SUM: ADD R1,R0\nDEC R1\nBGT SUM\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-08", "algo", True,
        "ORG 1000\nSTART: MOV #100,R0\nCMP R0,#50\nBLT SMALL\nMOV #1,R2\nBR DONE\n"
        "SMALL: CLR R2\nDONE: HALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-09", "algo", True,
        "ORG 1000\nSTART: MOV #1,R0\nMOV #6,R1\n"
        "SHL: ASL R0\nDEC R1\nBNE SHL\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-10", "algo", True,
        "ORG 1000\nSTART: JSR PC,OUTER\nHALT\n"
        "OUTER: INC R0\nJSR PC,INNER\nRTS PC\nINNER: ADD #2,R0\nRTS PC\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-11", "algo", True,
        "ORG 1000\nSTART: MOV #VECTBL,R0\nMOV (R0)+,R1\nMOV (R0),R2\nHALT\n"
        "VECTBL: .WORD H1, H2\nH1: INC R0\nRTS PC\nH2: DEC R0\nRTS PC\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-12", "algo", True,
        "ORG 1000\nSTART: MOV #DATA,R0\nCLR R1\nMOV #4,R2\n"
        "XL: MOV (R0)+,R3\nXOR R3,R1\nDEC R2\nBNE XL\nHALT\n"
        "DATA: .WORD 12, 34, 56, 78\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-13", "algo", True,
        "ORG 1000\nSTART: MOV #10,R0\nMOV #3,R1\n"
        "SUBL: SUB R1,R0\nBEQ ZERO\nBGT SUBL\nZERO: HALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-14", "algo", True,
        "ORG 1000\nSTART: MOV #7,R0\nSWAB R0\nROL R0\nROR R0\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-15", "algo", True,
        "ORG 1000\nSTART: MOV #MASK,R0\nCOM R0\nNEG R0\nADC R0\nHALT\n"
        "MASK: .WORD 17\n.END START\n",
        _assert_clean_ok,
    ))

    # 5. Negative & sanitization
    cases.append(TestCase("STR-NEG-01", "negative", False, "", _assert_clean_fail))
    cases.append(TestCase("STR-NEG-02", "negative", False, "   \n  ; only comments\n   \n", _assert_clean_fail))
    cases.append(TestCase("STR-NEG-03", "negative", False, "ORG 1000\nSTART: BOGUS_OP R0,R1\nHALT\n.END START\n", _assert_clean_fail))
    cases.append(TestCase("STR-NEG-04", "negative", False, "ORG 1000\nSTART: BR UNDEF_LABEL_XYZ\nHALT\n.END START\n", _assert_clean_fail))
    cases.append(TestCase(
        "STR-NEG-05", "negative", False,
        "ORG 1000\n.MACRO DUP_NAME\nNOP\n.ENDM\n.MACRO DUP_NAME\nINC R0\n.ENDM\nSTART: HALT\n.END START\n",
        _assert_clean_fail,
    ))
    cases.append(TestCase("STR-NEG-06", "negative", False, "ORG 1000\nSTART: MOV #1\nHALT\n.END START\n", _assert_clean_fail))
    cases.append(TestCase("STR-NEG-07", "negative", False, "ORG 1000\nSTART: HALT\nSTART: NOP\n.END START\n", _assert_clean_fail))
    cases.append(TestCase(
        "STR-SAN-01", "sanitize", True,
        "ORG 1000\n.MACRO MARKED P\n1$: DEC \P\nBNE 1$\n.ENDM\n"
        "START: MOV #2,R0\nMARKED R0\nHALT\n.END START\n",
        lambda ok, msg, meta: (
            _assert_clean_ok(ok, msg, meta)
            or (None if "__MF_" not in msg.upper() and "__L_" not in msg.upper() else f"leaked in msg: {msg}")
        ),
    ))
    cases.append(TestCase(
        "STR-SAN-02", "sanitize", True,
        "ORG 1000\n.MACRO NEST_SAN X\n1$: TST \X\nBNE 1$\n.ENDM\n"
        ".MACRO OUTER_SAN Y\nNEST_SAN \Y\n.ENDM\n"
        "START: CLR R0\nOUTER_SAN R0\nHALT\n.END START\n",
        lambda ok, msg, meta: (
            _assert_clean_ok(ok, msg, meta)
            or (
                None
                if isinstance(meta, dict)
                and not any(
                    tok in str(k).upper()
                    for k in (meta.get("symbols") or {})
                    for tok in LEAK_TOKENS
                )
                else f"leaked in meta.symbols: {meta!r}"
            )
        ),
    ))


    # =========================================================================
    # 6. ACCUMULATED CORPUS V2 (+24 programs: macros, REPT, 1806VM2, neg/san)
    # =========================================================================
    cases.append(TestCase(
        "STR-MAC-13", "macro", True,
        "ORG 1000\n.MACRO SET_R R_0, V_1\nMOV #\V_1,\R_0\n.ENDM\n"
        "START: SET_R R0, 12\nSET_R R1, 34\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-MAC-14", "macro", True,
        "ORG 1000\n.MACRO IN_REPT_MAC X\nINC \X\n.ENDM\n"
        "START: CLR R0\n.REPT 4\nIN_REPT_MAC R0\n.ENDR\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-MAC-15", "macro", True,
        "ORG 1000\n.MACRO ADDR_MODES SRC, DST\nMOV \SRC,\DST\n.ENDM\n"
        "START: MOV #BUF,R0\nADDR_MODES (R0)+,R1\nADDR_MODES @R0,R2\nHALT\nBUF: .WORD 1,2,3\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-MAC-16", "macro", True,
        "ORG 1000\n.MACRO CYR_CMT REG\n; ??????????? ? \\ ? ????????\nDEC \REG\n.ENDM\n"
        "START: MOV #3,R0\nCYR_CMT R0\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-MAC-17", "macro", True,
        "ORG 1000\n.MACRO ZERO_BOTH A, B\nCLR \A\nCLR \B\n.ENDM\n"
        ".MACRO ONE_STEP P\nZERO_BOTH \P, R3\n.ENDM\n"
        "START: ONE_STEP R0\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-MAC-18", "macro", True,
        "ORG 1000\n.MACRO ADD_IMM R, K\nADD #\K,\R\n.ENDM\n"
        "START: MOV #10,R0\nADD_IMM R0, 5\nADD_IMM R0, 15\nHALT\n.END START\n",
        _assert_clean_ok,
    ))

    cases.append(TestCase(
        "STR-REPT-11", "rept", True,
        "ORG 1000\nSTART: MOV #BUF,R0\n.REPT 5\nCLR (R0)+\n.ENDR\nHALT\nBUF: .BLKW 5\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-REPT-12", "rept", True,
        "ORG 1000\nSTART: CLR R0\n.REPT 1\nINC R0\n.ENDR\n.REPT 0\nDEC R0\n.ENDR\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-REPT-13", "rept", True,
        "ORG 1000\n.MACRO B_NOP\nNOP\n.ENDM\n.MACRO A_NOP\nNOP\n.ENDM\nSTART:\n.REPT 3\nB_NOP\n.ENDR\nA_NOP\nHALT\n.END START\n",
        _assert_clean_ok,
    ))

    cases.append(TestCase(
        "STR-ORG-07", "org", True,
        "ORG 1000\nSTART: MOV #1,R0\n.EVEN\nDATA: .WORD 55\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ORG-08", "org", True,
        "ORG 1000\nSTART: BR P2\nORG 1100\nP1: NOP\nORG 1200\nP2: HALT\n.END START\n",
        _assert_clean_ok,
    ))

    cases.append(TestCase(
        "STR-ALG-16", "algo", True,
        "ORG 1000\nSTART: MOV #ARR,R0\nMOV #5,R1\nMOV (R0)+,R2\n"
        "LP: CMP (R0),R2\nBLE SKIP\nMOV (R0),R2\nSKIP: ADD #2,R0\nDEC R1\nBNE LP\nHALT\n"
        "ARR: .WORD 4, 9, 2, 15, 7\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-17", "algo", True,
        "ORG 1000\nSTART: MOV #ARR,R0\nMOV #5,R1\nMOV (R0)+,R2\n"
        "LP: CMP (R0),R2\nBGE SKIP\nMOV (R0),R2\nSKIP: ADD #2,R0\nDEC R1\nBNE LP\nHALT\n"
        "ARR: .WORD 4, 9, 2, 15, 7\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-18", "algo", True,
        "ORG 1000\nSTART: MOV #177,R0\nCLR R1\nMOV #10,R2\n"
        "LP: ASR R0\nADC R1\nDEC R2\nBNE LP\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-19", "algo", True,
        "ORG 1000\nSTART: MOV #TBL,R0\nMOV #4,R1\nMOV #20,R2\n"
        "SRCH: CMP (R0)+,R2\nBEQ FOUND\nDEC R1\nBNE SRCH\nMOV #-1,R3\nBR DONE\n"
        "FOUND: MOV R0,R3\nDONE: HALT\nTBL: .WORD 5, 10, 20, 30\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-20", "algo", True,
        "ORG 1000\nSTART: MOV #RING,R0\nMOV #3,R1\n"
        "PUT: MOV R1,(R0)+\nCMP R0,#RINGEND\nBLO OK\nMOV #RING,R0\nOK: DEC R1\nBNE PUT\nHALT\n"
        "RING: .BLKW 4\nRINGEND:\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-21", "algo", True,
        "ORG 1000\nSTART: MOV #10,R0\nJSR PC,FRAME\nHALT\n"
        "FRAME: MOV R0,-(SP)\nMOV R1,-(SP)\nMOV R2,-(SP)\nINC R0\n"
        "MOV (SP)+,R2\nMOV (SP)+,R1\nMOV (SP)+,R0\nRTS PC\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-22", "algo", True,
        "ORG 1000\nSTART: MOV #IDX,R0\nASL R0\nMOV JTAB(R0),PC\n"
        "JTAB: .WORD H0, H1, H2\nH0: CLR R1\nHALT\nH1: MOV #1,R1\nHALT\nH2: MOV #2,R1\nHALT\n"
        "IDX: .WORD 1\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-23", "algo", True,
        "ORG 1000\nSTART: CLR R0\nMOV #1,R1\n"
        "LP: ADD R1,R0\nADD #2,R1\nCMP R1,#11\nBLT LP\nHALT\n.END START\n",
        _assert_clean_ok,
    ))
    cases.append(TestCase(
        "STR-ALG-24", "algo", True,
        "ORG 1000\nSTART: MOV #SRC,R0\nMOV #SRC+2,R1\nMOV #3,R2\n"
        "LP: MOV (R0)+,(R1)+\nDEC R2\nBNE LP\nHALT\nSRC: .WORD 1, 2, 3, 4, 5, 6\n.END START\n",
        _assert_clean_ok,
    ))

    cases.append(TestCase(
        "STR-NEG-08", "negative", False,
        "ORG 1000\nSTART: .REPT 2\n.ENDM\n.ENDR\nHALT\n.END START\n",
        _assert_clean_fail,
    ))
    cases.append(TestCase(
        "STR-NEG-09", "negative", False,
        "ORG 1000\nDUP: NOP\nORG 1200\nDUP: HALT\n.END DUP\n",
        _assert_clean_fail,
    ))
    cases.append(TestCase(
        "STR-NEG-10", "negative", False,
        "ORG 1000\nSTART: HALT R0\n.END START\n",
        _assert_clean_fail,
    ))
    cases.append(TestCase(
        "STR-SAN-03", "sanitize", True,
        "ORG 1000\n.MACRO S_CHAIN A\n1$: DEC \A\nBNE 1$\n.ENDM\n"
        ".MACRO S_TOP B\nS_CHAIN \B\n.ENDM\n"
        "START: MOV #2,R0\n.REPT 2\nS_TOP R0\n.ENDR\nHALT\n.END START\n",
        lambda ok, msg, meta: (
            _assert_clean_ok(ok, msg, meta)
            or (
                None
                if isinstance(meta, dict)
                and not any(
                    tok in str(k).upper()
                    for k in (meta.get("symbols") or {})
                    for tok in LEAK_TOKENS
                )
                else f"leaked in meta.symbols: {meta!r}"
            )
        ),
    ))

    return cases


def _run_determinism_and_fuzz() -> Tuple[int, List[str]]:
    failures: List[str] = []
    runs = 0

    samples = [
        (
            "DET-01",
            "ORG 1000\n.MACRO STEP R\n1$: DEC \R\nBNE 1$\n.ENDM\n"
            "START: MOV #3,R0\n.REPT 2\nSTEP R0\n.ENDR\nHALT\n.END START\n",
        ),
        (
            "DET-02",
            "ORG 1000\n.MACRO L1 X\n1$: DEC \X\nBNE 1$\n.ENDM\n"
            ".MACRO L2 A, B\nL1 \A\nL1 \B\n.ENDM\n"
            "START: MOV #2,R0\nMOV #2,R1\nL2 R0, R1\nHALT\n.END START\n",
        ),
        (
            "DET-03",
            "ORG 1000\nSTART: MOV #TBL,R0\nMOV (R0)+,R1\nADD (R0),R1\nHALT\n"
            "TBL: .WORD 5, 7\n.END START\n",
        ),
    ]
    for tag, prog in samples:
        base_ok, base_msg, base_meta = pipe.assemble_v2(prog)
        base_words = base_meta.get("words") if isinstance(base_meta, dict) else None
        for i in range(4):
            runs += 1
            ok, msg, meta = pipe.assemble_v2(prog)
            words = meta.get("words") if isinstance(meta, dict) else None
            if (ok, msg, words) != (base_ok, base_msg, base_words):
                failures.append(f"{tag} run {i + 2} differed")

    rng = random.Random(20261228)
    pool = [
        "; comment",
        "",
        "NOP",
        "INC R0",
        "DEC R1",
        ".REPT 0",
        ".REPT 1",
        ".REPT 2",
        ".ENDR",
        ".ENDM",
        ".MACRO M_TMP",
    ]
    for idx in range(400):
        runs += 1
        body = "\n".join(rng.choice(pool) for _ in range(rng.randint(1, 12)))
        prog = f"ORG 1000\n{body}\nSTART: HALT\n.END START\n"
        ok, msg, meta = pipe.assemble_v2(prog)
        if _has_leak(msg, meta):
            failures.append(f"FUZZ-LEAK-{idx}: ok={ok} msg={msg!r}")

    return runs, failures




def _expand_to_1000_unique_cases(base_cases: List[TestCase]) -> List[TestCase]:
    """????????? ??? ??????? ????? ? ???????? ?????? ?? ????? 1000 ?????????? ????????."""
    cases = list(base_cases)
    seen = {tc.source for tc in cases}

    regs = ("R0", "R1", "R2", "R3", "R4", "R5", "SP")
    ops_unary = ("CLR", "INC", "DEC", "TST", "COM", "NEG", "ASL", "ASR", "ROL", "ROR", "SWAB")
    ops_bin_imm = ("MOV", "ADD", "SUB", "CMP", "BIS", "BIC")
    orgs = (1000, 1100, 1200, 1400, 2000, 2400, 3000, 4000)


    def _oct_pos(n: int, mod: int = 0o77) -> int:
        v = (n % mod) + 1
        return int(oct(v)[2:])

    idx = 0
    while len(cases) < 1000:
        idx += 1
        mode = idx % 8
        org = orgs[idx % len(orgs)]
        r_a = regs[idx % len(regs)]
        r_b = regs[(idx * 3 + 1) % len(regs)]
        val = _oct_pos(idx * 7, 0o76)

        if mode == 0:
            # ?????????? ??????? ???????? ? ??????????????/??????????
            op = ops_unary[idx % len(ops_unary)]
            prog = (
                f"ORG {org}\n"
                f"START: MOV #BUF_{idx},R0\n"
                f"{op} {r_a}\n"
                f"MOV (R0)+,{r_b}\n"
                f"HALT\nBUF_{idx}: .WORD {val}, {val + 1}\n.END START\n"
            )
            cat, exp_ok = "gen-unary", True
        elif mode == 1:
            # ???????? ???????? ? ??????????? ? ????????? ??????
            op = ops_bin_imm[idx % len(ops_bin_imm)]
            prog = (
                f"ORG {org}\n"
                f"START: MOV #{val},{r_a}\n"
                f"{op} #{(idx % 5) + 1},{r_a}\n"
                f"CMP {r_a},#{val}\n"
                f"BEQ EQ_{idx}\nINC {r_b}\nEQ_{idx}: HALT\n.END START\n"
            )
            cat, exp_ok = "gen-bin", True
        elif mode == 2:
            # ?????? ? ???????????, ????????? ?????? ? ????????????
            prog = (
                f"ORG {org}\n"
                f".MACRO M_{idx} P, K\n; gen \\K\nMOV #\\K,\\P\n1$: DEC \\P\nBNE 1$\n.ENDM\n"
                f"START: M_{idx} {r_a}, {(idx % 4) + 1}\nHALT\n.END START\n"
            )
            cat, exp_ok = "gen-macro", True
        elif mode == 3:
            # ????????? ?????? ???????? (2 ??????)
            prog = (
                f"ORG {org}\n"
                f".MACRO LEAF_{idx} X\nINC \\X\n.ENDM\n"
                f".MACRO WRAP_{idx} Y\nLEAF_{idx} \\Y\nDEC \\Y\n.ENDM\n"
                f"START: CLR {r_a}\nWRAP_{idx} {r_a}\nHALT\n.END START\n"
            )
            cat, exp_ok = "gen-nested-macro", True
        elif mode == 4:
            # .REPT ? ?????????? ????????? ? ?????????????
            cnt = idx % 6
            prog = (
                f"ORG {org}\n"
                f"START: CLR {r_a}\n.REPT {cnt}\nINC {r_a}\n.ENDR\n"
                f".EVEN\nHALT\n.END START\n"
            )
            cat, exp_ok = "gen-rept", True
        elif mode == 5:
            # ??????? .WORD / .BYTE / .BLKW ? ????????? ?????????
            b0 = _oct_pos(idx * 3, 0o70)
            b1 = _oct_pos(idx * 5, 0o70)
            prog = (
                f"ORG {org}\n"
                f"START: MOV #TBL_{idx},R1\nMOV (R1)+,{r_a}\nMOVB B_{idx},{r_b}\nHALT\n"
                f"TBL_{idx}: .WORD {val}\nB_{idx}: .BYTE {b0}\n.BYTE {b1}\n.BLKW 1\n.END START\n"
            )
            cat, exp_ok = "gen-data", True
        elif mode == 6:
            # ???????????? JSR/RTS ? ????
            prog = (
                f"ORG {org}\n"
                f"START: MOV #{val},{r_a}\nJSR PC,SUB_{idx}\nHALT\n"
                f"SUB_{idx}: MOV {r_a},-(SP)\nCOM {r_a}\nMOV (SP)+,{r_a}\nRTS PC\n.END START\n"
            )
            cat, exp_ok = "gen-sub", True
        else:
            # ????????????????? ?????????? ????? (?????? ??????, ?????, ?????????)
            neg_kind = idx % 5
            if neg_kind == 0:
                prog = f"ORG {org}\nSTART: .REPT 2\nNOP\nHALT\n.END START\n"
            elif neg_kind == 1:
                prog = f"ORG {org}\nSTART: .ENDR\nHALT\n.END START\n"
            elif neg_kind == 2:
                prog = f"ORG {org}\nSTART: BAD_OP_{idx} R0\nHALT\n.END START\n"
            elif neg_kind == 3:
                prog = f"ORG {org}\nSTART: BR MISSING_{idx}\nHALT\n.END START\n"
            else:
                prog = f"ORG {org}\nSTART: XOR #1,{r_a}\nHALT\n.END START\n"
            cat, exp_ok = "gen-neg", False

        if prog in seen:
            continue
        seen.add(prog)
        checker = _assert_clean_ok if exp_ok else _assert_clean_fail
        cases.append(TestCase(f"CASE-{len(cases) + 1:04d}", cat, exp_ok, prog, checker))

    assert len(cases) == 1000, f"expected 1000 cases, got {len(cases)}"
    assert len({c.source for c in cases}) == 1000, "duplicate sources detected"
    return cases


def main() -> int:
    cases = _expand_to_1000_unique_cases(_build_corpus())
    passed = 0
    failed = 0

    for tc in cases:
        try:
            ok, msg, meta = pipe.assemble_v2(tc.source)
            err = tc.check(ok, msg, meta) if tc.check else None
            if err is None and bool(ok) == tc.expect_ok:
                passed += 1
            else:
                failed += 1
                print(f"FAIL {tc.case_id} [{tc.category}] exp={tc.expect_ok} act={ok} err={err or msg!r}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"EXC  {tc.case_id} [{tc.category}] {type(exc).__name__}: {exc}")

    det_runs, det_failures = _run_determinism_and_fuzz()
    for df in det_failures:
        failed += 1
        print(f"FAIL {df}")

    total = len(cases) + det_runs
    ok_total = passed + (det_runs - len(det_failures))
    print(
        f"STRESS_SUITE_021 pass={ok_total}/{total} "
        f"(cases={passed}/{len(cases)}, fuzz_det={det_runs - len(det_failures)}/{det_runs}) fail={failed}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
