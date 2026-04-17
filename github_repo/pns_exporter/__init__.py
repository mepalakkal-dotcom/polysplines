bl_info = {
    "name":        "PnS NURBS Exporter",
    "author":      "SurfLab / University of Florida",
    "version":     (1, 0, 0),
    "blender":     (4, 0, 0),
    "location":    "File > Export > PnS NURBS  |  Sidebar (N) > PnS Export",
    "description": "Export any mesh as a NURBS surface (STEP / IGES) for CAD software",
    "category":    "Import-Export",
}

import os, sys

_lib = os.path.join(os.path.dirname(__file__), "lib")
if _lib not in sys.path:
    sys.path.insert(0, _lib)

# Windows requires this so the .pyd can find its DLL dependencies
if os.path.isdir(_lib) and hasattr(os, "add_dll_directory"):
    os.add_dll_directory(_lib)

if "bpy" in dir():
    import importlib
    from . import mesh_utils, operators, preview, ui
    for m in (mesh_utils, operators, preview, ui):
        importlib.reload(m)
else:
    from . import mesh_utils, operators, preview, ui

import bpy


def register():
    ui.register()
    operators.register()
    preview.register()


def unregister():
    preview.unregister()
    operators.unregister()
    ui.unregister()


if __name__ == "__main__":
    register()
