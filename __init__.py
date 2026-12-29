"""Cinematic Snowfall — Blender 5.0+ Geometry Nodes Extension."""

from __future__ import annotations

import bpy

from . import operators, properties, ui


CLASSES = (
    properties.SnowfallSettings,
    *operators.CLASSES,
    *ui.CLASSES,
)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.snowfall_settings = bpy.props.PointerProperty(type=properties.SnowfallSettings)


def unregister() -> None:
    if hasattr(bpy.types.Scene, "snowfall_settings"):
        del bpy.types.Scene.snowfall_settings
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
