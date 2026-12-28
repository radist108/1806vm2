import importlib, sys
if r'C:\1806VM2' not in sys.path:
    sys.path.insert(0, r'C:\1806VM2')
_m = importlib.import_module('macros.macro_engine_1806')
globals().update({k: v for k, v in _m.__dict__.items() if not k.startswith('__')})
