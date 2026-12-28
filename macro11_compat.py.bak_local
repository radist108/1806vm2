
def _protect_angles(text: str):
    slots = []
    def _repl(m):
        slots.append(m.group(0))
        return f"__ANG_{len(slots)-1}__"
    masked = re.sub(r"<[^<>\r\n]+>", _repl, text)
    return masked, slots

def _restore_angles(text: str, slots):
    for i, val in enumerate(slots):
        text = text.replace(f"__ANG_{i}__", val)
    return text
# __ANGLE_PROTECT_HOOK__
import importlib, sys
if r'C:\1806VM2' not in sys.path:
    sys.path.insert(0, r'C:\1806VM2')
_m = importlib.import_module('macros.macro11_compat')
globals().update({k: v for k, v in _m.__dict__.items() if not k.startswith('__')})
