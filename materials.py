"""Realistic Cycles + EEVEE snowflake shader builder."""

from __future__ import annotations

import bpy
from .constants import FLAKE_MATERIAL_PREFIX


def _set_blend_method(mat: bpy.types.Material) -> None:
    """Configure alpha blending cleanly for EEVEE 5.x (while Cycles ignores it)."""
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    if hasattr(mat, "use_backface_culling"):
        mat.use_backface_culling = False


def get_or_create_flake_material(
    image: bpy.types.Image,
    *,
    brightness: float = 1.35,
    translucency: float = 0.6,
    glint_strength: float = 0.55,
    tint: tuple[float, float, float] = (0.93, 0.96, 1.0),
) -> bpy.types.Material:
    """Build or update a physically-plausible snowflake crystal material."""
    mat_name = f"{FLAKE_MATERIAL_PREFIX}{image.name}"
    mat = bpy.data.materials.get(mat_name)
    if mat is None:
        mat = bpy.data.materials.new(name=mat_name)

    mat.use_nodes = True
    _set_blend_method(mat)

    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    # Output
    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (950, 0)

    # Texture coordinates & flake image
    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-780, 120)

    tex = nodes.new("ShaderNodeTexImage")
    tex.name = "Snowflake_Image"
    tex.location = (-500, 160)
    tex.image = image
    tex.extension = "CLIP"
    tex.interpolation = "Linear"
    links.new(tex_coord.outputs["UV"], tex.inputs["Vector"])

    # Per-instance camera distance fade attribute from Geometry Nodes
    attr_fade = nodes.new("ShaderNodeAttribute")
    attr_fade.location = (-500, -140)
    attr_fade.attribute_type = "INSTANCER"
    attr_fade.attribute_name = "snow_fade"

    # Clamp fallback in case shader is viewed standalone on a card
    fade_fallback = nodes.new("ShaderNodeMath")
    fade_fallback.name = "Fade_Multiply"
    fade_fallback.operation = "MULTIPLY"
    fade_fallback.use_clamp = True
    fade_fallback.location = (-220, -120)
    links.new(tex.outputs["Alpha"], fade_fallback.inputs[0])
    links.new(attr_fade.outputs["Fac"], fade_fallback.inputs[1])

    # Soft brightness / tint control
    tint_mix = nodes.new("ShaderNodeMix")
    tint_mix.name = "Snow_Tint"
    tint_mix.data_type = "RGBA"
    tint_mix.blend_type = "MULTIPLY"
    tint_mix.inputs["Factor"].default_value = 1.0
    tint_mix.inputs["B"].default_value = (
        tint[0] * brightness,
        tint[1] * brightness,
        tint[2] * brightness,
        1.0,
    )
    tint_mix.location = (-180, 220)
    links.new(tex.outputs["Color"], tint_mix.inputs["A"])

    # Principled BSDF for crisp front lighting + micro-glint specular/coat
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.name = "Snow_Principled"
    bsdf.location = (120, 260)
    bsdf.inputs["Roughness"].default_value = 0.22
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.75
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = min(1.0, glint_strength)
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.08
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = 1.31  # Ice IOR
    links.new(tint_mix.outputs["Result"], bsdf.inputs["Base Color"])

    # View-angle crystalline glint emission (subtle cinematic sparkle on tumbling flakes)
    geom = nodes.new("ShaderNodeNewGeometry")
    geom.location = (-500, 440)

    layer_weight = nodes.new("ShaderNodeLayerWeight")
    layer_weight.location = (-260, 460)
    layer_weight.inputs["Blend"].default_value = 0.25

    attr_glint = nodes.new("ShaderNodeAttribute")
    attr_glint.location = (-500, 560)
    attr_glint.attribute_type = "INSTANCER"
    attr_glint.attribute_name = "snow_glint"

    glint_mul = nodes.new("ShaderNodeMath")
    glint_mul.name = "Glint_Strength"
    glint_mul.operation = "MULTIPLY"
    glint_mul.location = (-40, 480)
    glint_mul.inputs[1].default_value = glint_strength
    links.new(attr_glint.outputs["Fac"], glint_mul.inputs[0])

    glint_pow = nodes.new("ShaderNodeMath")
    glint_pow.operation = "POWER"
    glint_pow.location = (-60, 340)
    glint_pow.inputs[1].default_value = 3.0
    links.new(layer_weight.outputs["Facing"], glint_pow.inputs[0])

    glint_emit = nodes.new("ShaderNodeMath")
    glint_emit.operation = "MULTIPLY"
    glint_emit.location = (120, 460)
    links.new(glint_mul.outputs["Value"], glint_emit.inputs[0])
    links.new(glint_pow.outputs["Value"], glint_emit.inputs[1])

    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (
            tint[0],
            tint[1],
            tint[2],
            1.0,
        )
    if "Emission Strength" in bsdf.inputs:
        links.new(glint_emit.outputs["Value"], bsdf.inputs["Emission Strength"])

    # Translucent BSDF for gorgeous backlighting (streetlamps, sun, moon)
    translucent = nodes.new("ShaderNodeBsdfTranslucent")
    translucent.name = "Snow_Translucent"
    translucent.location = (120, -40)
    links.new(tint_mix.outputs["Result"], translucent.inputs["Color"])

    mix_ice = nodes.new("ShaderNodeMixShader")
    mix_ice.name = "Translucency_Mix"
    mix_ice.location = (440, 140)
    mix_ice.inputs["Fac"].default_value = translucency
    links.new(bsdf.outputs["BSDF"], mix_ice.inputs[1])
    links.new(translucent.outputs["BSDF"], mix_ice.inputs[2])

    # Transparent BSDF driven by (Image Alpha * snow_fade)
    transparent = nodes.new("ShaderNodeBsdfTransparent")
    transparent.location = (440, -80)

    mix_alpha = nodes.new("ShaderNodeMixShader")
    mix_alpha.name = "Alpha_Mix"
    mix_alpha.location = (700, 40)
    links.new(fade_fallback.outputs["Value"], mix_alpha.inputs["Fac"])
    links.new(transparent.outputs["BSDF"], mix_alpha.inputs[1])
    links.new(mix_ice.outputs["Shader"], mix_alpha.inputs[2])

    links.new(mix_alpha.outputs["Shader"], out.inputs["Surface"])

    # Store metadata for fast live updates
    mat["is_snowfall_material"] = True
    return mat


def update_all_flake_materials(
    *,
    brightness: float,
    translucency: float,
    glint_strength: float,
    tint: tuple[float, float, float],
) -> None:
    """Update shader parameters on all Snowfall materials without rebuilding."""
    for mat in bpy.data.materials:
        if not mat.get("is_snowfall_material") or not mat.use_nodes:
            continue
        nodes = mat.node_tree.nodes

        tint_node = nodes.get("Snow_Tint")
        if tint_node is not None:
            tint_node.inputs["B"].default_value = (
                tint[0] * brightness,
                tint[1] * brightness,
                tint[2] * brightness,
                1.0,
            )

        trans_mix = nodes.get("Translucency_Mix")
        if trans_mix is not None:
            trans_mix.inputs["Fac"].default_value = translucency

        glint_node = nodes.get("Glint_Strength")
        if glint_node is not None:
            glint_node.inputs[1].default_value = glint_strength

        bsdf = nodes.get("Snow_Principled")
        if bsdf is not None:
            if "Coat Weight" in bsdf.inputs:
                bsdf.inputs["Coat Weight"].default_value = min(1.0, glint_strength)
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (tint[0], tint[1], tint[2], 1.0)
