"""N-panel UI for Cinematic Snowfall (3D Viewport > Snowfall tab)."""

from __future__ import annotations

import bpy
from .geonodes import find_rig_object


class SNOWFALL_PT_main(bpy.types.Panel):
    bl_label = "Cinematic Snowfall"
    bl_idname = "SNOWFALL_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Snowfall"

    def draw(self, context: bpy.types.Context) -> None:
        layout = self.layout
        s = context.scene.snowfall_settings
        rig = find_rig_object()

        # Rig Setup Header
        box = layout.box()
        if rig is None:
            col = box.column(align=True)
            col.scale_y = 1.4
            col.operator("snowfall.create_rig", text="Create Snowfall Rig", icon="FREEZE")
            col.label(text="Tracks active camera automatically", icon="INFO")
        else:
            row = box.row(align=True)
            row.label(text=f"Active: {rig.name}", icon="FREEZE")
            row.operator("snowfall.select_rig", text="", icon="RESTRICT_SELECT_OFF")
            row.operator("snowfall.create_rig", text="", icon="FILE_REFRESH")
            row.operator("snowfall.remove_rig", text="", icon="TRASH")

        # Weather Presets
        preset_row = layout.row(align=True)
        preset_row.prop(s, "preset", text="")
        preset_row.operator("snowfall.apply_preset", text="Apply", icon="PRESET")

        # Hybrid Physics Mode
        mode_box = layout.box()
        mode_box.label(text="Physics Backend", icon="PHYSICS")
        mode_box.prop(s, "physics_mode", text="")
        if s.physics_mode == "SIMULATION":
            brow = mode_box.row(align=True)
            brow.operator("snowfall.bake_sim", text="Bake Sim", icon="REC")
            brow.operator("snowfall.delete_bake", text="Clear Bake", icon="X")

        # Core Density & Flake Size
        core = layout.box()
        col = core.column(align=True)
        col.prop(s, "count")
        col.prop(s, "seed")
        col.separator(factor=0.5)
        col.prop(s, "flake_size")
        col.prop(s, "size_variation")

        # Collapsible: Physics & Wind
        p_box = layout.box()
        p_hdr = p_box.row()
        p_hdr.prop(
            s,
            "ui_show_physics",
            text="Physics & Wind",
            icon="TRIA_DOWN" if s.ui_show_physics else "TRIA_RIGHT",
            emboss=False,
        )
        if s.ui_show_physics:
            col = p_box.column(align=True)
            col.prop(s, "fall_speed")
            col.prop(s, "speed_variation")
            col.separator(factor=0.5)
            col.prop(s, "wind_speed")
            col.prop(s, "wind_angle")
            col.prop(s, "gust_strength")
            col.prop(s, "gust_frequency")
            col.separator(factor=0.5)
            col.prop(s, "turbulence_strength")
            col.prop(s, "turbulence_scale")
            col.prop(s, "turbulence_speed")
            col.separator(factor=0.5)
            if s.physics_mode == "PROCEDURAL":
                col.prop(s, "flutter_strength")
            else:
                col.prop(s, "drag")
            col.prop(s, "tumble_speed")

        # Collapsible: Camera Volume & Fade
        v_box = layout.box()
        v_hdr = v_box.row()
        v_hdr.prop(
            s,
            "ui_show_volume",
            text="Camera Volume & Fade",
            icon="TRIA_DOWN" if s.ui_show_volume else "TRIA_RIGHT",
            emboss=False,
        )
        if s.ui_show_volume:
            col = v_box.column(align=True)
            col.prop(s, "volume_width")
            col.prop(s, "volume_depth")
            col.prop(s, "volume_height")
            col.prop(s, "camera_forward_offset")
            col.separator(factor=0.5)
            col.prop(s, "near_fade")
            col.prop(s, "far_fade_start")
            col.prop(s, "far_fade_end")

        # Collapsible: Shading & Lookdev
        sh_box = layout.box()
        sh_hdr = sh_box.row()
        sh_hdr.prop(
            s,
            "ui_show_shading",
            text="Shading (Cycles & EEVEE)",
            icon="TRIA_DOWN" if s.ui_show_shading else "TRIA_RIGHT",
            emboss=False,
        )
        if s.ui_show_shading:
            col = sh_box.column(align=True)
            col.prop(s, "snow_tint")
            col.prop(s, "brightness")
            col.prop(s, "translucency")
            col.prop(s, "glint_strength")

        # Collapsible: Snowflake Textures
        t_box = layout.box()
        t_hdr = t_box.row()
        t_hdr.prop(
            s,
            "ui_show_textures",
            text=f"Textures ({s.loaded_texture_count})",
            icon="TRIA_DOWN" if s.ui_show_textures else "TRIA_RIGHT",
            emboss=False,
        )
        if s.ui_show_textures:
            col = t_box.column(align=True)
            col.prop(s, "texture_source", text="")
            if s.texture_source == "CUSTOM":
                col.prop(s, "custom_texture_path", text="")
            col.operator("snowfall.reload_textures", text="Reload Textures", icon="IMAGE_DATA")


CLASSES = (SNOWFALL_PT_main,)
