"""
Export operators for the PnS NURBS Exporter add-on.
"""

import os
import sys
import traceback
import tempfile

import bpy
from bpy_extras.io_utils import ExportHelper
from bpy.props import StringProperty, BoolProperty, EnumProperty

from .mesh_utils import validate_mesh, extract_control_net, MeshValidationError, has_subd_modifier


def _import_pns():
    lib_dir = os.path.join(os.path.dirname(__file__), "lib")
    if lib_dir not in sys.path:
        sys.path.insert(0, lib_dir)
    try:
        import polyhedral_net_splines as pns
        return pns
    except ImportError as exc:
        raise ImportError(
            "The PnS library is missing.\n\n"
            "Make sure you installed the correct add-on zip "
            "(pns_exporter_windows.zip downloaded from GitHub Actions).\n\n"
            "Error: {}".format(exc)
        )


def _run_export(pns, control_mesh, consumer, degree_raise):
    consumer.start()
    n = 0
    for builder in pns.get_patch_builders(control_mesh):
        for patch in builder.build_patches(control_mesh):
            if degree_raise:
                patch.degRaise()
            consumer.consume(patch)
            n += 1
    consumer.stop()
    return n


class PNS_OT_Export(bpy.types.Operator, ExportHelper):
    """Export active mesh as a NURBS surface via Polyhedral Net Splines"""
    bl_idname  = "export_mesh.pns_nurbs"
    bl_label   = "Export PnS NURBS"
    bl_options = {'REGISTER', 'UNDO'}

    filename_ext: StringProperty(default=".step", options={'HIDDEN'})
    filter_glob:  StringProperty(default="*.step;*.igs;*.bv", options={'HIDDEN'})

    export_format: EnumProperty(
        name="Format",
        items=[
            ("STEP", "STEP (.step)", "Best for most CAD software (Fusion 360, SolidWorks, FreeCAD)"),
            ("IGES", "IGES (.igs)",  "Use if STEP does not work in your CAD app"),
            ("BV",   "BV   (.bv)",   "SurfLab BView viewer only"),
        ],
        default="STEP",
    )

    degree_raise: BoolProperty(
        name="Raise to Degree 3",
        description="Makes the surface smoother. Recommended to keep ON.",
        default=True,
    )

    apply_modifiers: BoolProperty(
        name="Apply Modifiers",
        description="Bake Mirror, Bevel, etc. into the mesh. Subdivision Surface is always excluded.",
        default=True,
    )

    def invoke(self, context, event):
        settings = context.scene.pns_settings
        self.export_format = settings.export_format
        self.degree_raise  = settings.degree_raise
        obj  = context.active_object
        stem = bpy.path.clean_name(obj.name) if obj else "export"
        ext  = {"STEP": ".step", "IGES": ".igs", "BV": ".bv"}[self.export_format]
        self.filepath = os.path.join(
            os.path.dirname(bpy.data.filepath) or tempfile.gettempdir(),
            stem + ext
        )
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.prop(self, "export_format")
        layout.prop(self, "degree_raise")
        layout.prop(self, "apply_modifiers")

    def execute(self, context):
        obj = context.active_object

        if obj is None or obj.type != 'MESH':
            self.report({'ERROR'}, "Select a mesh object before exporting.")
            return {'CANCELLED'}

        try:
            validate_mesh(obj)
        except MeshValidationError as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}

        try:
            pns = _import_pns()
        except ImportError as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}

        if has_subd_modifier(obj):
            self.report({'INFO'},
                "Subdivision Surface modifier detected. "
                "Exporting the cage mesh as the control net.")

        ext_map  = {"STEP": ".step", "IGES": ".igs", "BV": ".bv"}
        filepath = bpy.path.ensure_ext(self.filepath, ext_map[self.export_format])

        try:
            verts, faces = extract_control_net(obj, self.apply_modifiers)
            cm = pns.Pns_control_mesh.from_data(verts, faces)

            if self.export_format == "STEP":
                consumer = pns.STEPWriter(filepath)
            elif self.export_format == "IGES":
                consumer = pns.IGSWriter(filepath)
            else:
                consumer = pns.BVWriter(filepath)

            n = _run_export(pns, cm, consumer, self.degree_raise)
        except Exception:
            self.report({'ERROR'}, "Export failed:\n" + traceback.format_exc())
            return {'CANCELLED'}

        self.report({'INFO'}, "Exported {} patch(es) to {}".format(n, os.path.basename(filepath)))
        return {'FINISHED'}


class PNS_OT_CheckLibrary(bpy.types.Operator):
    """Check that the PnS library is installed and working"""
    bl_idname = "pns.check_library"
    bl_label  = "Verify Library"

    def execute(self, context):
        try:
            pns = _import_pns()
            verts = [(0,0,0),(1,0,0),(1,1,0),(0,1,0),
                     (0,0,1),(1,0,1),(1,1,1),(0,1,1)]
            faces = [[0,1,2,3],[4,5,6,7],[0,1,5,4],
                     [1,2,6,5],[2,3,7,6],[3,0,4,7]]
            cm = pns.Pns_control_mesh.from_data(verts, faces)
            n  = sum(len(b.build_patches(cm)) for b in pns.get_patch_builders(cm))
            self.report({'INFO'}, "Library OK — test cube produced {} patches.".format(n))
        except ImportError as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}
        except Exception as e:
            self.report({'ERROR'}, "Library loaded but error during test: {}".format(e))
            return {'CANCELLED'}
        return {'FINISHED'}


def menu_func_export(self, context):
    self.layout.operator(PNS_OT_Export.bl_idname, text="PnS NURBS (.step / .igs / .bv)")


_classes = [PNS_OT_Export, PNS_OT_CheckLibrary]


def register():
    for cls in _classes:
        bpy.utils.register_class(cls)
    bpy.types.TOPBAR_MT_file_export.append(menu_func_export)


def unregister():
    bpy.types.TOPBAR_MT_file_export.remove(menu_func_export)
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
