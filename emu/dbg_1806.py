import asyncio, importlib.util, tempfile, os
db = os.path.join(tempfile.gettempdir(), "dbg_1806.sqlite3")
if os.path.exists(db): os.remove(db)

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.Tools()

asm = load("m", r"C:\1806VM2\macroasm_1806.py")
emu = load("e", r"C:\1806VM2\emu_1806.py")
asm.valves.cache_db_path = emu.valves.cache_db_path = db

async def main():
    src = "START: MOV #1000, R3\nMOV #101, (R3)+\nHALT\n"
    a = await asm.assemble_1806(src, origin_oct="001000")
    print(a)
    img_id = [l.split("image_id=")[1].split()[0] for l in a.splitlines() if "image_id=" in l][0]
    r = await emu.run_1806(img_id, max_steps=20, watch_start_oct="001000", watch_words=4)
    print(r)

asyncio.run(main())
