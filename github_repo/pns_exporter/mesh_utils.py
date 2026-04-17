"""
Utilities for extracting mesh data from Blender and feeding it to the PnS library.
"""

import bpy
import bmesh


class MeshValidationError(Exception):
    pass


def validate_mesh(obj):
    if obj.type != 'MESH':
        raise MeshValidationError(
            "Select a mesh object first (not a camera, light, etc.)"
        )

    mesh = obj.data

    if len(mesh.polygons) == 0:
        raise MeshValidationError(
            "The mesh has no faces. Add some geometry before exporting."
        )

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.edges.ensure_lookup_table()

    wire_edges    = [e for e in bm.edges if e.is_wire]
    non_manifold  = [e for e in bm.edges if not e.is_manifold and not e.is_boundary]
    bm.free()

    if wire_edges:
        raise MeshValidationError(
            "{} loose edge(s) found. Fix with: Mesh > Clean Up > Delete Loose".format(len(wire_edges))
        )

    if non_manifold:
        raise MeshValidationError(
            "{} non-manifold edge(s) found. Select them with: Select > Select All by Trait > Non Manifold".format(len(non_manifold))
        )


def get_subd_modifiers(obj):
    return [m for m in obj.modifiers if m.type == 'SUBSURF']


def has_subd_modifier(obj):
    return bool(get_subd_modifiers(obj))


def extract_control_net(obj, apply_modifiers=True):
    """
    Returns (verts, faces) as plain Python lists ready for Pns_control_mesh.from_data().
    Subdivision Surface modifiers are always excluded so the cage is used.
    """
    # Temporarily hide SubD modifiers
    saved = {}
    for m in get_subd_modifiers(obj):
        saved[m.name] = m.show_viewport
        m.show_viewport = False

    if apply_modifiers:
        depsgraph = bpy.context.evaluated_depsgraph_get()
        eval_obj  = obj.evaluated_get(depsgraph)
        mesh      = eval_obj.to_mesh()
    else:
        mesh = obj.data

    matrix = obj.matrix_world
    verts  = [tuple(matrix @ v.co) for v in mesh.vertices]
    faces  = [list(p.vertices) for p in mesh.polygons]

    if apply_modifiers:
        eval_obj.to_mesh_clear()

    # Restore SubD modifiers
    for m in obj.modifiers:
        if m.name in saved:
            m.show_viewport = saved[m.name]

    return verts, faces


def mesh_stats(obj):
    mesh = obj.data
    bm   = bmesh.new()
    bm.from_mesh(mesh)
    bm.edges.ensure_lookup_table()
    is_manifold = all(e.is_manifold or e.is_boundary for e in bm.edges)
    bm.free()

    subd_mods = get_subd_modifiers(obj)
    return {
        "n_verts":     len(mesh.vertices),
        "n_faces":     len(mesh.polygons),
        "n_tris":      sum(1 for p in mesh.polygons if len(p.vertices) == 3),
        "n_quads":     sum(1 for p in mesh.polygons if len(p.vertices) == 4),
        "n_ngons":     sum(1 for p in mesh.polygons if len(p.vertices) > 4),
        "has_subd":    bool(subd_mods),
        "subd_levels": subd_mods[0].levels if subd_mods else 0,
        "is_manifold": is_manifold,
    }
