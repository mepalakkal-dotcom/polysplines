"""
Sidebar panel and scene settings for the PnS NURBS Exporter.
"""

import bpy
from bpy.props import BoolProperty, EnumProperty

from .mesh_utils import mesh_stats, has_subd_modifier
from . import preview


class PNS_Settings(bpy.types.PropertyGroup):
    export_format: EnumProperty(
        name="Format",
        items=[
            ("STEP", "STEP", "Best for most CAD software"),
            ("IGES", "IGES", "Alternative CAD format"),
            ("BV",   "BV",   "SurfLab BView only"),
        ],
        default="STEP",
    )
    degree_raise: BoolProperty(
        name="Raise to Degree 3",
        description="Smoother result — recommended",
        default=True,
    )
    apply_modifiers: BoolProperty(
        name="Apply Modifiers",
        default=True,
    )


# ── Main panel ────────────────────────────────────────────────────────────────

class PNS_PT_Main(bpy.types.Panel):
    bl_label       = "PnS NURBS Export"
    bl_idname      = "PNS_PT_main"
    bl_space_type  = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category    = "PnS Export"

    def draw(self, context):
        layout = self.layout

        # Library status
        try:
            import polyhedral_net_splines  # noqa: F401
            lib_ok = True
        except ImportError:
            lib_ok = False

        row = layout.row()
        row.alert = not lib_ok
        row.label(
            text="Library: Ready" if lib_ok else "Library: MISSING — see instructions",
            icon="CHECKMARK" if lib_ok else "ERROR",
        )

        layout.separator()

        col = layout.column(align=True)
        col.scale_y = 1.5
        col.operator("export_mesh.pns_nurbs", text="Export Active Object", icon="EXPORT")


# ── Mesh info sub-panel ───────────────────────────────────────────────────────

class PNS_PT_MeshInfo(bpy.types.Panel):
    bl_label       = "Mesh Info"
    bl_idname      = "PNS_PT_mesh_info"
    bl_parent_id   = "PNS_PT_main"
    bl_space_type  = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_options     = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and obj.type == 'MESH'

    def draw(self, context):
        layout = self.layout
        stats  = mesh_stats(context.active_object)

        col = layout.column(align=True)
        col.label(text="Vertices : {}".format(stats["n_verts"]))
        col.label(text="Faces    : {}  (tri:{} quad:{} ngon:{})".format(
            stats["n_faces"], stats["n_tris"], stats["n_quads"], stats["n_ngons"]))

        row = layout.row()
        row.alert = not stats["is_manifold"]
        row.label(
            text="Manifold: Yes" if stats["is_manifold"] else "Manifold: No — fix before export",
            icon="CHECKMARK" if stats["is_manifold"] else "ERROR",
        )

        if stats["has_subd"]:
            box = layout.box()
            box.label(text="SubD modifier found (level {})".format(stats["subd_levels"]), icon="INFO")
            box.label(text="Cage will be used as the control net.")


# ── Settings sub-panel ────────────────────────────────────────────────────────

class PNS_PT_Settings(bpy.types.Panel):
    bl_label       = "Settings"
    bl_idname      = "PNS_PT_settings"
    bl_parent_id   = "PNS_PT_main"
    bl_space_type  = 'VIEW_3D'
    bl_region_type = 'UI'

    def draw(self, context):
        layout   = self.layout
        settings = context.scene.pns_settings
        layout.use_property_split = True
        layout.prop(settings, "export_format")
        layout.prop(settings, "degree_raise")
        layout.prop(settings, "apply_modifiers")


# ── Preview sub-panel ─────────────────────────────────────────────────────────

class PNS_PT_Preview(bpy.types.Panel):
    bl_label       = "Patch Preview"
    bl_idname      = "PNS_PT_preview"
    bl_parent_id   = "PNS_PT_main"
    bl_space_type  = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_options     = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout  = self.layout
        active  = preview.is_active()

        row = layout.row(align=True)
        row.scale_y = 1.2
        row.operator(
            "pns.preview_toggle",
            text="Hide Preview" if active else "Show Patch Preview",
            icon="HIDE_OFF" if active else "HIDE_ON",
        )

        if active:
            layout.operator("pns.preview_refresh", text="Refresh", icon="FILE_REFRESH")
            status = preview.get_status()
            if status:
                layout.label(text=status)


# ── Preferences ───────────────────────────────────────────────────────────────

class PNS_AddonPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    def draw(self, context):
        layout = self.layout

        try:
            import polyhedral_net_splines  # noqa: F401
            layout.label(text="Library is installed and working.", icon="CHECKMARK")
        except ImportError:
            row = layout.row()
            row.alert = True
            row.label(text="Library is NOT installed.", icon="ERROR")
            layout.label(text="Make sure you installed pns_exporter_windows.zip (from GitHub Actions).")

        layout.operator("pns.check_library", text="Verify Library", icon="VIEWZOOM")


# ── Registration ──────────────────────────────────────────────────────────────

_classes = [
    PNS_Settings,
    PNS_PT_Main,
    PNS_PT_MeshInfo,
    PNS_PT_Settings,
    PNS_PT_Preview,
    PNS_AddonPreferences,
]


def register():
    for cls in _classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.pns_settings = bpy.props.PointerProperty(type=PNS_Settings)


def unregister():
    del bpy.types.Scene.pns_settings
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
