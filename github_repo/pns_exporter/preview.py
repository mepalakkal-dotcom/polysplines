"""
GPU viewport overlay — draws PnS patch boundary wireframe in the 3D viewport.
"""

import bpy
import gpu
from gpu_extras.batch import batch_for_shader

from .mesh_utils import extract_control_net, validate_mesh, MeshValidationError

_draw_handle = None
_patch_lines = []   # list of (colour, [line segment pairs])
_patch_dots  = []   # list of (x, y, z)
_status_msg  = ""

_COLOURS = [
    (0.20, 0.80, 1.00, 0.90),
    (1.00, 0.60, 0.10, 0.90),
    (0.40, 1.00, 0.40, 0.90),
    (1.00, 0.30, 0.50, 0.90),
    (0.80, 0.50, 1.00, 0.90),
]


def _grid_to_lines(bb_coefs):
    rows = len(bb_coefs)
    if rows == 0:
        return
    cols = len(bb_coefs[0])
    for row in bb_coefs:
        for j in range(cols - 1):
            yield tuple(row[j]), tuple(row[j + 1])
    for j in range(cols):
        for i in range(rows - 1):
            yield tuple(bb_coefs[i][j]), tuple(bb_coefs[i + 1][j])


def _draw():
    if not _patch_lines and not _patch_dots:
        return

    gpu.state.blend_set('ALPHA')
    gpu.state.depth_test_set('NONE')
    gpu.state.line_width_set(1.5)

    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    shader.bind()

    for idx, (colour, segs) in enumerate(_patch_lines):
        if not segs:
            continue
        coords  = [pt for pair in segs for pt in pair]
        indices = [(i * 2, i * 2 + 1) for i in range(len(segs))]
        batch   = batch_for_shader(shader, 'LINES', {"pos": coords}, indices=indices)
        shader.uniform_float("color", colour)
        batch.draw(shader)

    if _patch_dots:
        gpu.state.point_size_set(3.0)
        batch = batch_for_shader(shader, 'POINTS', {"pos": _patch_dots})
        shader.uniform_float("color", (1.0, 1.0, 1.0, 0.6))
        batch.draw(shader)

    gpu.state.blend_set('NONE')
    gpu.state.line_width_set(1.0)


def is_active():
    return _draw_handle is not None


def get_status():
    return _status_msg


def enable():
    global _draw_handle
    if _draw_handle is None:
        _draw_handle = bpy.types.SpaceView3D.draw_handler_add(
            _draw, (), 'WINDOW', 'POST_VIEW'
        )


def disable():
    global _draw_handle, _patch_lines, _patch_dots, _status_msg
    if _draw_handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_draw_handle, 'WINDOW')
        _draw_handle = None
    _patch_lines = []
    _patch_dots  = []
    _status_msg  = ""


def refresh(obj, degree_raise=True):
    global _patch_lines, _patch_dots, _status_msg

    try:
        import polyhedral_net_splines as pns
    except ImportError:
        _status_msg = "Library not installed."
        return False, _status_msg

    try:
        validate_mesh(obj)
    except MeshValidationError as e:
        _status_msg = str(e)
        return False, _status_msg

    try:
        verts, faces = extract_control_net(obj)
        cm       = pns.Pns_control_mesh.from_data(verts, faces)
        builders = pns.get_patch_builders(cm)

        groups = {}
        dots   = []
        for builder in builders:
            for patch in builder.build_patches(cm):
                if degree_raise:
                    patch.degRaise()
                group = getattr(patch, "group", "default")
                if group not in groups:
                    groups[group] = []
                for seg in _grid_to_lines(patch.bb_coefs):
                    groups[group].append(seg)
                for row in patch.bb_coefs:
                    for pt in row:
                        dots.append(tuple(pt))

        _patch_lines = [
            (_COLOURS[i % len(_COLOURS)], segs)
            for i, (_, segs) in enumerate(groups.items())
        ]
        _patch_dots = dots
        total_segs  = sum(len(s) for _, s in _patch_lines)
        _status_msg = "{} segments  |  {} control pts".format(total_segs, len(dots))

    except Exception as e:
        _status_msg = "Error: {}".format(e)
        return False, _status_msg

    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.tag_redraw()

    return True, _status_msg


class PNS_OT_PreviewToggle(bpy.types.Operator):
    """Toggle the patch boundary overlay in the viewport"""
    bl_idname = "pns.preview_toggle"
    bl_label  = "Toggle Preview"

    def execute(self, context):
        if is_active():
            disable()
            self.report({'INFO'}, "Patch preview off.")
        else:
            enable()
            obj = context.active_object
            if obj and obj.type == 'MESH':
                ok, msg = refresh(obj, context.scene.pns_settings.degree_raise)
                if not ok:
                    self.report({'WARNING'}, msg)
        for area in context.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()
        return {'FINISHED'}


class PNS_OT_PreviewRefresh(bpy.types.Operator):
    """Recompute the patch preview from the current mesh"""
    bl_idname = "pns.preview_refresh"
    bl_label  = "Refresh"

    def execute(self, context):
        obj = context.active_object
        if obj is None or obj.type != 'MESH':
            self.report({'ERROR'}, "Select a mesh object first.")
            return {'CANCELLED'}
        ok, msg = refresh(obj, context.scene.pns_settings.degree_raise)
        self.report({'INFO'} if ok else {'ERROR'}, msg)
        return {'FINISHED'}


_classes = [PNS_OT_PreviewToggle, PNS_OT_PreviewRefresh]


def register():
    for cls in _classes:
        bpy.utils.register_class(cls)


def unregister():
    disable()
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
