"""Snowflake image loading and instanced card collection management."""

from __future__ import annotations

import os
import bpy
from .constants import (
    BUNDLED_TEX_DIR,
    FLAKE_COLLECTION_NAME,
    SUPPORTED_IMAGE_EXTS,
)
from .materials import get_or_create_flake_material


def discover_image_paths(texture_source: str, custom_folder: str = "") -> list[str]:
    """Return sorted list of snowflake image paths for the selected source."""
    if texture_source == "CUSTOM" and custom_folder:
        folder = bpy.path.abspath(custom_folder)
        if os.path.isfile(folder):
            ext = os.path.splitext(folder)[1].lower()
            if ext in SUPPORTED_IMAGE_EXTS:
                return [folder]
        elif os.path.isdir(folder):
            paths = [
                os.path.join(folder, f)
                for f in sorted(os.listdir(folder))
                if os.path.splitext(f)[1].lower() in SUPPORTED_IMAGE_EXTS
            ]
            if paths:
                return paths

    # Default / fallback: bundled crystal pack
    if os.path.isdir(BUNDLED_TEX_DIR):
        return [
            os.path.join(BUNDLED_TEX_DIR, f)
            for f in sorted(os.listdir(BUNDLED_TEX_DIR))
            if os.path.splitext(f)[1].lower() in SUPPORTED_IMAGE_EXTS
        ]
    return []


def _get_or_create_flake_collection(context: bpy.types.Context) -> bpy.types.Collection:
    coll = bpy.data.collections.get(FLAKE_COLLECTION_NAME)
    if coll is None:
        coll = bpy.data.collections.new(FLAKE_COLLECTION_NAME)
        context.scene.collection.children.link(coll)

    # Keep the source flake cards hidden from direct viewport/render display;
    # Geometry Nodes still instances them cleanly via Collection Info.
    coll.hide_viewport = True
    coll.hide_render = True
    coll.hide_select = True
    return coll


def _create_unit_quad_mesh(name: str) -> bpy.types.Mesh:
    mesh = bpy.data.meshes.get(name)
    if mesh is not None:
        return mesh

    mesh = bpy.data.meshes.new(name)
    verts = [
        (-0.5, -0.5, 0.0),
        (0.5, -0.5, 0.0),
        (0.5, 0.5, 0.0),
        (-0.5, 0.5, 0.0),
    ]
    faces = [(0, 1, 2, 3)]
    mesh.from_pydata(verts, [], faces)

    uv_layer = mesh.uv_layers.new(name="UVMap")
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop_idx, uv in enumerate(uvs):
        uv_layer.data[loop_idx].uv = uv

    mesh.update()
    return mesh


def _load_image(path: str) -> bpy.types.Image | None:
    abs_path = os.path.abspath(path)
    if not os.path.isfile(abs_path):
        return None
    try:
        img = bpy.data.images.load(abs_path, check_existing=True)
        img.colorspace_settings.name = "sRGB"
        img.alpha_mode = "STRAIGHT"
        return img
    except RuntimeError:
        return None


def rebuild_flake_collection(
    context: bpy.types.Context,
    *,
    texture_source: str = "BUNDLED",
    custom_folder: str = "",
    brightness: float = 1.35,
    translucency: float = 0.6,
    glint_strength: float = 0.55,
    tint: tuple[float, float, float] = (0.93, 0.96, 1.0),
) -> tuple[bpy.types.Collection, int]:
    """Create/refresh the hidden Snowfall_Flakes collection with textured quads."""
    coll = _get_or_create_flake_collection(context)

    # Clear previous card objects cleanly
    for obj in list(coll.objects):
        coll.objects.unlink(obj)
        if obj.users == 0:
            bpy.data.objects.remove(obj)

    paths = discover_image_paths(texture_source, custom_folder)
    created = 0
    for idx, path in enumerate(paths):
        img = _load_image(path)
        if img is None:
            continue
        mat = get_or_create_flake_material(
            img,
            brightness=brightness,
            translucency=translucency,
            glint_strength=glint_strength,
            tint=tint,
        )
        mesh_name = f"SnowFlake_Quad_{idx + 1:02d}"
        mesh = _create_unit_quad_mesh(mesh_name)
        obj_name = f"SnowFlake_{idx + 1:02d}"
        obj = bpy.data.objects.get(obj_name)
        if obj is None:
            obj = bpy.data.objects.new(obj_name, mesh)
        else:
            obj.data = mesh

        obj.data.materials.clear()
        obj.data.materials.append(mat)
        coll.objects.link(obj)
        created += 1

    return coll, created
