import ctypes
import json
import os
import sys
from pathlib import Path

if sys.platform.startswith("linux"):
    try:
        import PyQt5

        ctypes.CDLL(str(Path(PyQt5.__file__).parent / "Qt5" / "lib" / "libxcb-util.so.1"), mode=ctypes.RTLD_GLOBAL)
    except (ImportError, OSError):
        pass

if sys.platform.startswith("win"):
    try:
        cfg_path = Path(__file__).resolve().parent.parent / "data" / "system_config.json"
        if cfg_path.exists():
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            if cfg.get("gpu") in ("software", "desconocida") or cfg.get("optimizacion") == "enabled":
                os.environ.setdefault("QT_OPENGL", "software")
                os.environ.setdefault("QT_QUICK_BACKEND", "software")
    except (OSError, ValueError):
        pass
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Sistema.ASIC")
    except (AttributeError, OSError):
        pass
