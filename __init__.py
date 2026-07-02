"""camera_selector - Random camera training-set selector."""

import lichtfeld as lf
from .panels.main_panel import CameraSelectorPanel

_classes = [CameraSelectorPanel]


def on_load():
    for cls in _classes:
        lf.register_class(cls)
    lf.log.info("camera_selector plugin loaded")


def on_unload():
    for cls in reversed(_classes):
        lf.unregister_class(cls)
    lf.log.info("camera_selector plugin unloaded")