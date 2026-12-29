"""Operators for creating, managing, baking, and presetting Cinematic Snowfall."""

from __future__ import annotations

import bpy

from .constants import (
    FLAKE_COLLECTION_NAME,
    PRESETS,
    RIG_MODIFIER_NAME,
    RIG_OBJECT_NAME,
)
from .geonodes import (
    apply_settings_to_modifier,
    build_snowfall_node_group,
    find_rig_modifier,
    find_rig_object,
)
from .materials import update_all_flake_materials
from .textures import rebuild_flake_collection


def _ensure_rig_object(context: bpy.types.Context) -> tuple[bpy.types.Object, bpy.types.NodesModifier]:
    """Create or retrieve the Snowfall_Rig object and its Geometry Nodes modifier."""
    rig = find_rig_object()
    if rig is None:
        mesh = bpy.data.meshes.new(f"{RIG_OBJECT_NAME}_Mesh")
        rig = bpy.data.objects.new(RIG_OBJECT_NAME, mesh)
        rig["is_snowfall_rig"] = True
        context.scene.collection.objects.link(rig)

    mod = find_rig_modifier(rig)
    if mod is None:
        mod = rig.modifiers.new(name=RIG_MODIFIER_NAME, type="NODES")
    return rig, mod


class SNOWFALL_OT_create_rig(bpy.types.Operator):
    """Create or rebuild the Cinematic Snowfall Geometry Nodes rig"""

    bl_idname = "snowfall.create_rig"
    bl_label = "Create Snowfall"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context):
        s = context.scene.snowfall_settings

        coll, tex_count = rebuild_flake_collection(
            context,
            texture_source=s.texture_source,
            custom_folder=s.custom_texture_path,
            brightness=s.brightness,
            translucency=s.translucency,
            glint_strength=s.glint_strength,
            tint=tuple(s.snow_tint),
        )
        s.loaded_texture_count = tex_count

        if tex_count == 0:
            self.report({"WARNING"}, "No snowflake textures found! Check bundled assets or custom path.")
            return {"CANCELLED"}

        ng = build_snowfall_node_group(collection=coll)
        rig, mod = _ensure_rig_object(context)
        mod.node_group = ng
        apply_settings_to_modifier(mod, s, flake_collection=coll)

        # Select the rig for easy inspection
        for o in context.selected_objects:
            o.select_set(False)
        rig.select_set(True)
        context.view_layer.objects.active = rig

        self.report({"INFO"}, f"Cinematic Snowfall ready ({tex_count} crystal textures).")
        return {"FINISHED"}


class SNOWFALL_OT_remove_rig(bpy.types.Operator):
    """Remove the Cinematic Snowfall rig and helper flake collection"""

    bl_idname = "snowfall.remove_rig"
    bl_label = "Remove Snowfall"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context):
        rig = find_rig_object()
        if rig is not None:
            data = rig.data
            bpy.data.objects.remove(rig, do_unlink=True)
            if data and data.users == 0:
                bpy.data.meshes.remove(data)

        coll = bpy.data.collections.get(FLAKE_COLLECTION_NAME)
        if coll is not None:
            for obj in list(coll.objects):
                bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.collections.remove(coll)

        self.report({"INFO"}, "Removed Cinematic Snowfall rig.")
        return {"FINISHED"}


class SNOWFALL_OT_select_rig(bpy.types.Operator):
    """Select the Snowfall rig object in the scene"""

    bl_idname = "snowfall.select_rig"
    bl_label = "Select Rig"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context):
        rig = find_rig_object()
        if rig is None:
            self.report({"WARNING"}, "No Snowfall rig found in the scene.")
            return {"CANCELLED"}
        for o in context.selected_objects:
            o.select_set(False)
        rig.select_set(True)
        context.view_layer.objects.active = rig
        return {"FINISHED"}


class SNOWFALL_OT_reload_textures(bpy.types.Operator):
    """Reload snowflake crystal images from the selected source"""

    bl_idname = "snowfall.reload_textures"
    bl_label = "Reload Textures"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context):
        s = context.scene.snowfall_settings
        coll, tex_count = rebuild_flake_collection(
            context,
            texture_source=s.texture_source,
            custom_folder=s.custom_texture_path,
            brightness=s.brightness,
            translucency=s.translucency,
            glint_strength=s.glint_strength,
            tint=tuple(s.snow_tint),
        )
        s.loaded_texture_count = tex_count

        rig = find_rig_object()
        mod = find_rig_modifier(rig)
        if mod is not None:
            apply_settings_to_modifier(mod, s, flake_collection=coll)

        if tex_count == 0:
            self.report({"WARNING"}, "No valid images found at the selected path.")
            return {"CANCELLED"}
        self.report({"INFO"}, f"Loaded {tex_count} snowflake crystal texture(s).")
        return {"FINISHED"}


class SNOWFALL_OT_apply_preset(bpy.types.Operator):
    """Apply the selected weather preset to the active snowfall settings"""

    bl_idname = "snowfall.apply_preset"
    bl_label = "Apply Preset"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context):
        s = context.scene.snowfall_settings
        data = PRESETS.get(s.preset)
        if not data:
            return {"CANCELLED"}

        for key, value in data.items():
            if key == "label":
                continue
            if hasattr(s, key):
                setattr(s, key, value)

        update_all_flake_materials(
            brightness=s.brightness,
            translucency=s.translucency,
            glint_strength=s.glint_strength,
            tint=tuple(s.snow_tint),
        )
        rig = find_rig_object()
        mod = find_rig_modifier(rig)
        if mod is not None:
            coll = bpy.data.collections.get(FLAKE_COLLECTION_NAME)
            apply_settings_to_modifier(mod, s, flake_collection=coll)

        self.report({"INFO"}, f"Applied preset: {data['label']}")
        return {"FINISHED"}


class SNOWFALL_OT_bake_sim(bpy.types.Operator):
    """Bake the Geometry Nodes Simulation Zone cache"""

    bl_idname = "snowfall.bake_sim"
    bl_label = "Bake Simulation"
    bl_options = {"REGISTER"}

    def execute(self, context: bpy.types.Context):
        rig = find_rig_object()
        mod = find_rig_modifier(rig)
        if rig is None or mod is None:
            self.report({"WARNING"}, "Create the Snowfall rig first.")
            return {"CANCELLED"}
        if context.scene.snowfall_settings.physics_mode != "SIMULATION":
            self.report({"WARNING"}, "Switch Physics Mode to Simulation Zone to bake.")
            return {"CANCELLED"}

        if not hasattr(bpy.ops.object, "geometry_node_bake_single"):
            self.report({"WARNING"}, "Use the modifier's Bake panel in this Blender build.")
            return {"CANCELLED"}

        try:
            with context.temp_override(object=rig, active_object=rig, selected_objects=[rig]):
                bpy.ops.object.geometry_node_bake_single(
                    session_uid=rig.session_uid,
                    modifier_name=mod.name,
                    bake_id=mod.bakes[0].bake_id if len(mod.bakes) > 0 else 0,
                )
            self.report({"INFO"}, "Snowfall simulation baked.")
        except Exception as exc:
            self.report({"WARNING"}, f"Bake skipped: {exc}")
            return {"CANCELLED"}
        return {"FINISHED"}


class SNOWFALL_OT_delete_bake(bpy.types.Operator):
    """Clear the baked Geometry Nodes Simulation Zone cache"""

    bl_idname = "snowfall.delete_bake"
    bl_label = "Clear Bake"
    bl_options = {"REGISTER"}

    def execute(self, context: bpy.types.Context):
        rig = find_rig_object()
        mod = find_rig_modifier(rig)
        if rig is None or mod is None or len(mod.bakes) == 0:
            self.report({"INFO"}, "No simulation bake to clear.")
            return {"CANCELLED"}

        try:
            with context.temp_override(object=rig, active_object=rig, selected_objects=[rig]):
                bpy.ops.object.geometry_node_bake_delete_single(
                    session_uid=rig.session_uid,
                    modifier_name=mod.name,
                    bake_id=mod.bakes[0].bake_id,
                )
            self.report({"INFO"}, "Simulation bake cleared.")
        except Exception as exc:
            self.report({"WARNING"}, f"Could not clear bake: {exc}")
            return {"CANCELLED"}
        return {"FINISHED"}


CLASSES = (
    SNOWFALL_OT_create_rig,
    SNOWFALL_OT_remove_rig,
    SNOWFALL_OT_select_rig,
    SNOWFALL_OT_reload_textures,
    SNOWFALL_OT_apply_preset,
    SNOWFALL_OT_bake_sim,
    SNOWFALL_OT_delete_bake,
)
