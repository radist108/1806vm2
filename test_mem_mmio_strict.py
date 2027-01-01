import asyncio
import emu.emu_1806 as e


def run_case(
    img_id: str,
    prog: dict,
    *,
    mmio_ports=(),
    mmio_not_ready=(),
    strict: bool = True,
    io_out_oct: str = "177566",
    mem_limit_oct: str | None = None,
    mmio_window_oct: str | None = None,
    mmio_active_ports_oct: str | None = None,
    mmio_not_ready_oct: str | None = None,
):
    tools = e.Tools()
    tools.valves.strict_mem_mmio = strict
    if mem_limit_oct is not None:
        tools.valves.mem_limit_oct = mem_limit_oct
    if mmio_window_oct is not None:
        tools.valves.mmio_window_oct = mmio_window_oct
    if mmio_active_ports_oct is not None:
        tools.valves.mmio_active_ports_oct = mmio_active_ports_oct
    if mmio_not_ready_oct is not None:
        tools.valves.mmio_not_ready_oct = mmio_not_ready_oct

    e._IMAGES[img_id] = {
        "origin": 0o1000,
        "symbols": {},
        "program": prog,
        "init_mem": {},
        "mmio_ports": list(mmio_ports),
        "mmio_not_ready": list(mmio_not_ready),
    }
    return asyncio.run(tools.run_1806(img_id, max_steps=10, io_out_oct=io_out_oct))


def main():
    prog_uart = {
        0o1000: (0o012737, "MOV", ["#2", "177566"]),
        0o1004: (0o000000, "HALT", []),
    }
    prog_unused = {
        0o1000: (0o012737, "MOV", ["#2", "177564"]),
        0o1004: (0o000000, "HALT", []),
    }

    # 1. MMIO_NOT_READY в strict-режиме прерывает запись в UART
    out_nr = run_case(
        "mmio_nr_strict",
        prog_uart,
        mmio_ports=[0o177566],
        mmio_not_ready=[0o177566],
        strict=True,
    )
    assert "EXIT: MMIO_NOT_READY_177566" in out_nr, out_nr
    assert "UART_WRITTEN=NO" in out_nr, out_nr

    # 2. MMIO_UNUSED_PORT в окне MMIO для адреса вне active_mmio
    out_unused = run_case(
        "mmio_unused_win",
        prog_unused,
        mmio_ports=[],
        strict=True,
        mmio_window_oct="177560-177577",
        mmio_active_ports_oct="",
    )
    assert "MMIO_UNUSED_PORT_177564" in out_unused, out_unused

    # 3. INVALID_MEM_ACCESS при заниженном mem_limit_oct в strict-режиме
    out_mem = run_case(
        "mem_limit_strict",
        prog_uart,
        mmio_ports=[0o177566],
        strict=True,
        mem_limit_oct="002000",
    )
    assert "EXIT: INVALID_MEM_ACCESS_177566" in out_mem, out_mem

    # 4. Non-strict режим фиксирует предупреждение, но не прерывает выполнение
    out_non_strict = run_case(
        "mmio_nr_nonstrict",
        prog_uart,
        mmio_ports=[0o177566],
        mmio_not_ready=[0o177566],
        strict=False,
    )
    assert "EXIT: HALT" in out_non_strict, out_non_strict
    assert "MMIO_NOT_READY_177566" in out_non_strict, out_non_strict

    print("MEM/MMIO STRICT NEGATIVE CHECKS OK")


if __name__ == "__main__":
    main()
