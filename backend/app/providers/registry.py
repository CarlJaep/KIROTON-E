"""Per-module Mock/Real selection (FITMIRROR_BODY / _GARMENT / _RECOMMEND).
If 'real' is requested but the module cannot be imported, that module falls back
to the mock (logged) so the rest of the API keeps working. /api/health reports
the effective mode."""
import importlib
import logging
import sys

from .. import config
from . import mocks

log = logging.getLogger("fitmirror")

# (module path, function) of the real implementations (design.md)
_REAL = {
    "body": ("integration.body_adapter", "generate_body_model"),
    "garment": ("integration.garment_adapter", "generate_garment_model"),
    "recommend": ("ai.recommendation", "recommend_clothes"),
}
_MOCK = {
    "body": mocks.generate_body_model,
    "garment": mocks.generate_garment_model,
    "recommend": mocks.recommend_clothes,
}

if str(config.ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(config.ROOT_DIR))


def _build():
    fns, modes = {}, {}
    for name, wanted in config.MODE.items():
        fn, mode = _MOCK[name], "mock"
        if wanted == "real":
            mod, attr = _REAL[name]
            try:
                fn, mode = getattr(importlib.import_module(mod), attr), "real"
            except Exception as e:
                log.warning("%s: real module '%s' unavailable (%s). Falling back to mock.", name, mod, type(e).__name__)
        fns[name], modes[name] = fn, mode
    return fns, modes


FUNCS, MODES = _build()
