"""Hybrid Geometry Nodes builder for Cinematic Snowfall (Blender 5.0+).

Supports two switchable physics backends in a single node group:
- Procedural mode: instant scrubbing, infinite seamless wrap around active camera,
  size-dependent terminal velocity, wind + gusts, 4D turbulence, flutter, 3D tumble.
- Simulation Zone mode: stateful velocity/inertia physics with aerodynamic drag,
  wind gusts, turbulence force & torque, and camera-relative volume wrapping.
"""

from __future__ import annotations

import math
import bpy
from .constants import NODE_GROUP_NAME, RIG_MODIFIER_NAME


# Socket spec: (name, socket_type, default_value, min_val, max_val)
INPUT_SOCKETS: list[tuple] = [
    ("Use Simulation", "NodeSocketBool", False, None, None),
    ("Flake Collection", "NodeSocketCollection", None, None, None),
    ("Count", "NodeSocketInt", 4500, 10, 200000),
    ("Seed", "NodeSocketInt", 42, 0, 100000),
    ("Flake Size", "NodeSocketFloat", 0.028, 0.001, 1.0),
    ("Size Variation", "NodeSocketFloat", 0.65, 0.0, 0.95),
    ("Fall Speed", "NodeSocketFloat", 1.15, 0.0, 20.0),
    ("Speed Variation", "NodeSocketFloat", 0.5, 0.0, 0.95),
    ("Wind Speed", "NodeSocketFloat", 0.9, 0.0, 30.0),
    ("Wind Angle", "NodeSocketFloat", 0.5585, -math.pi * 2, math.pi * 2),  # radians (~32 deg)
    ("Gust Strength", "NodeSocketFloat", 0.55, 0.0, 20.0),
    ("Gust Frequency", "NodeSocketFloat", 0.35, 0.01, 5.0),
    ("Turbulence Strength", "NodeSocketFloat", 0.75, 0.0, 20.0),
    ("Turbulence Scale", "NodeSocketFloat", 0.42, 0.01, 5.0),
    ("Turbulence Speed", "NodeSocketFloat", 0.55, 0.0, 5.0),
    ("Flutter Strength", "NodeSocketFloat", 0.45, 0.0, 5.0),
    ("Tumble Speed", "NodeSocketFloat", 2.4, 0.0, 25.0),
    ("Drag", "NodeSocketFloat", 2.5, 0.1, 20.0),
    ("Volume Width", "NodeSocketFloat", 22.0, 1.0, 200.0),
    ("Volume Depth", "NodeSocketFloat", 24.0, 1.0, 200.0),
    ("Volume Height", "NodeSocketFloat", 14.0, 1.0, 200.0),
    ("Near Fade", "NodeSocketFloat", 0.8, 0.0, 20.0),
    ("Far Fade Start", "NodeSocketFloat", 11.0, 0.5, 200.0),
    ("Far Fade End", "NodeSocketFloat", 20.0, 1.0, 300.0),
    ("Camera Forward Offset", "NodeSocketFloat", 0.0, -50.0, 50.0),
]


def _make_vec_math(nodes, op: str, loc=(0, 0)):
    n = nodes.new("ShaderNodeVectorMath")
    n.operation = op
    n.location = loc
    return n


def _make_math(nodes, op: str, loc=(0, 0), clamp: bool = False):
    n = nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    n.location = loc
    return n


def _wrap_around_center(nodes, links, pos_sock, center_sock, size_sock, half_sock, loc=(0, 0)):
    """Wrap a world-space vector into [center - half, center + half]."""
    x, y = loc
    sub = _make_vec_math(nodes, "SUBTRACT", (x, y))
    links.new(pos_sock, sub.inputs[0])
    links.new(center_sock, sub.inputs[1])

    add_half = _make_vec_math(nodes, "ADD", (x + 170, y))
    links.new(sub.outputs["Vector"], add_half.inputs[0])
    links.new(half_sock, add_half.inputs[1])

    wrap = _make_vec_math(nodes, "WRAP", (x + 340, y))
    links.new(add_half.outputs["Vector"], wrap.inputs[0])
    links.new(size_sock, wrap.inputs[1])  # Max
    # Min = (0,0,0)

    sub_half = _make_vec_math(nodes, "SUBTRACT", (x + 510, y))
    links.new(wrap.outputs["Vector"], sub_half.inputs[0])
    links.new(half_sock, sub_half.inputs[1])

    add_center = _make_vec_math(nodes, "ADD", (x + 680, y))
    links.new(sub_half.outputs["Vector"], add_center.inputs[0])
    links.new(center_sock, add_center.inputs[1])
    return add_center.outputs["Vector"]


def _build_wind_gust_vector(
    nodes, links, time_sock, wind_speed_sock, wind_angle_sock, gust_str_sock, gust_freq_sock, loc=(0, 0)
):
    """Compute wind direction * (wind_speed + smooth multi-octave gust modulation)."""
    x, y = loc

    cos_a = _make_math(nodes, "COSINE", (x, y + 120))
    links.new(wind_angle_sock, cos_a.inputs[0])
    sin_a = _make_math(nodes, "SINE", (x, y - 20))
    links.new(wind_angle_sock, sin_a.inputs[0])

    wind_dir = nodes.new("ShaderNodeCombineXYZ")
    wind_dir.location = (x + 170, y + 60)
    links.new(cos_a.outputs["Value"], wind_dir.inputs["X"])
    links.new(sin_a.outputs["Value"], wind_dir.inputs["Y"])

    # Gust wave 1: sin(t * freq * 2*pi * 0.25)
    t_f1 = _make_math(nodes, "MULTIPLY", (x, y - 200))
    links.new(time_sock, t_f1.inputs[0])
    links.new(gust_freq_sock, t_f1.inputs[1])

    s1 = _make_math(nodes, "SINE", (x + 170, y - 200))
    links.new(t_f1.outputs["Value"], s1.inputs[0])

    # Gust wave 2: harmonic for organic non-robotic gusts
    t_f2 = _make_math(nodes, "MULTIPLY", (x, y - 340))
    links.new(t_f1.outputs["Value"], t_f2.inputs[0])
    t_f2.inputs[1].default_value = 2.17

    s2_add = _make_math(nodes, "ADD", (x + 170, y - 340))
    links.new(t_f2.outputs["Value"], s2_add.inputs[0])
    s2_add.inputs[1].default_value = 1.3

    s2 = _make_math(nodes, "SINE", (x + 330, y - 340))
    links.new(s2_add.outputs["Value"], s2.inputs[0])

    s2_half = _make_math(nodes, "MULTIPLY", (x + 490, y - 340))
    links.new(s2.outputs["Value"], s2_half.inputs[0])
    s2_half.inputs[1].default_value = 0.45

    gust_raw = _make_math(nodes, "ADD", (x + 650, y - 260))
    links.new(s1.outputs["Value"], gust_raw.inputs[0])
    links.new(s2_half.outputs["Value"], gust_raw.inputs[1])

    # Bias gusts mostly positive (0..1.45 range feel)
    gust_bias = nodes.new("ShaderNodeMapRange")
    gust_bias.location = (x + 810, y - 260)
    gust_bias.inputs["From Min"].default_value = -1.45
    gust_bias.inputs["From Max"].default_value = 1.45
    gust_bias.inputs["To Min"].default_value = -0.15
    gust_bias.inputs["To Max"].default_value = 1.0
    links.new(gust_raw.outputs["Value"], gust_bias.inputs["Value"])

    gust_amp = _make_math(nodes, "MULTIPLY", (x + 980, y - 200))
    links.new(gust_bias.outputs["Result"], gust_amp.inputs[0])
    links.new(gust_str_sock, gust_amp.inputs[1])

    total_wind = _make_math(nodes, "ADD", (x + 1140, y - 100))
    links.new(wind_speed_sock, total_wind.inputs[0])
    links.new(gust_amp.outputs["Value"], total_wind.inputs[1])

    wind_vec = _make_vec_math(nodes, "SCALE", (x + 1310, y + 20))
    links.new(wind_dir.outputs["Vector"], wind_vec.inputs[0])
    links.new(total_wind.outputs["Value"], wind_vec.inputs["Scale"])

    return wind_vec.outputs["Vector"], wind_dir.outputs["Vector"], total_wind.outputs["Value"]


def build_snowfall_node_group(collection: bpy.types.Collection | None = None) -> bpy.types.NodeTree:
    """Create or completely rebuild the GN_Cinematic_Snowfall Geometry Node group."""
    ng = bpy.data.node_groups.get(NODE_GROUP_NAME)
    if ng is None:
        ng = bpy.data.node_groups.new(NODE_GROUP_NAME, "GeometryNodeTree")

    # Clear existing interface & nodes cleanly
    ng.nodes.clear()
    for item in list(ng.interface.items_tree):
        ng.interface.remove(item)

    # Declare interface sockets
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    for name, stype, default, min_v, max_v in INPUT_SOCKETS:
        sock = ng.interface.new_socket(name=name, in_out="INPUT", socket_type=stype)
        if default is not None and hasattr(sock, "default_value"):
            sock.default_value = default
        if min_v is not None and hasattr(sock, "min_value"):
            sock.min_value = min_v
        if max_v is not None and hasattr(sock, "max_value"):
            sock.max_value = max_v

    nodes = ng.nodes
    links = ng.links

    gin = nodes.new("NodeGroupInput")
    gin.location = (-2600, 0)

    gout = nodes.new("NodeGroupOutput")
    gout.location = (3200, 0)

    # ------------------------------------------------------------------
    # 1. Volume Bounds & Active Camera Tracking
    # ------------------------------------------------------------------
    vol_size = nodes.new("ShaderNodeCombineXYZ")
    vol_size.location = (-2200, -420)
    links.new(gin.outputs["Volume Width"], vol_size.inputs["X"])
    links.new(gin.outputs["Volume Depth"], vol_size.inputs["Y"])
    links.new(gin.outputs["Volume Height"], vol_size.inputs["Z"])

    half_size = _make_vec_math(nodes, "SCALE", (-2000, -420))
    links.new(vol_size.outputs["Vector"], half_size.inputs[0])
    half_size.inputs["Scale"].default_value = 0.5

    neg_half = _make_vec_math(nodes, "SCALE", (-1820, -420))
    links.new(half_size.outputs["Vector"], neg_half.inputs[0])
    neg_half.inputs["Scale"].default_value = -1.0

    active_cam = nodes.new("GeometryNodeInputActiveCamera")
    active_cam.location = (-2200, -760)

    cam_info = nodes.new("GeometryNodeObjectInfo")
    cam_info.transform_space = "ORIGINAL"
    cam_info.location = (-2000, -760)
    links.new(active_cam.outputs["Active Camera"], cam_info.inputs["Object"])

    # Camera forward offset vector (Blender camera looks down local -Z)
    rot_offset = nodes.new("ShaderNodeVectorRotate")
    rot_offset.rotation_type = "EULER_XYZ"
    rot_offset.location = (-1780, -860)
    comb_fwd = nodes.new("ShaderNodeCombineXYZ")
    comb_fwd.location = (-1960, -980)
    neg_fwd = _make_math(nodes, "MULTIPLY", (-2140, -980))
    links.new(gin.outputs["Camera Forward Offset"], neg_fwd.inputs[0])
    neg_fwd.inputs[1].default_value = -1.0
    links.new(neg_fwd.outputs["Value"], comb_fwd.inputs["Z"])
    links.new(comb_fwd.outputs["Vector"], rot_offset.inputs["Vector"])
    links.new(cam_info.outputs["Rotation"], rot_offset.inputs["Rotation"])

    vol_center = _make_vec_math(nodes, "ADD", (-1560, -760))
    links.new(cam_info.outputs["Location"], vol_center.inputs[0])
    links.new(rot_offset.outputs["Vector"], vol_center.inputs[1])

    # Scene Time
    scene_time = nodes.new("GeometryNodeInputSceneTime")
    scene_time.location = (-2200, 420)

    # ------------------------------------------------------------------
    # 2. Spawn Initial Snow Points & Deterministic Random Attributes
    # ------------------------------------------------------------------
    points = nodes.new("GeometryNodePoints")
    points.location = (-1900, 120)
    links.new(gin.outputs["Count"], points.inputs["Count"])

    rand_pos = nodes.new("FunctionNodeRandomValue")
    rand_pos.data_type = "FLOAT_VECTOR"
    rand_pos.location = (-1700, 260)
    links.new(neg_half.outputs["Vector"], rand_pos.inputs["Min"])
    links.new(half_size.outputs["Vector"], rand_pos.inputs["Max"])
    links.new(gin.outputs["Seed"], rand_pos.inputs["Seed"])

    base_pos_world = _make_vec_math(nodes, "ADD", (-1500, 260))
    links.new(rand_pos.outputs["Value"], base_pos_world.inputs[0])
    links.new(vol_center.outputs["Vector"], base_pos_world.inputs[1])

    set_init_pos = nodes.new("GeometryNodeSetPosition")
    set_init_pos.location = (-1320, 120)
    links.new(points.outputs["Points"], set_init_pos.inputs["Geometry"])
    links.new(base_pos_world.outputs["Vector"], set_init_pos.inputs["Position"])

    # Per-flake random size factor [1 - var, 1 + var * 0.6]
    size_var_neg = _make_math(nodes, "SUBTRACT", (-1620, -20))
    size_var_neg.inputs[0].default_value = 1.0
    links.new(gin.outputs["Size Variation"], size_var_neg.inputs[1])

    size_var_pos = _make_math(nodes, "ADD", (-1620, -140))
    size_var_pos.inputs[0].default_value = 1.0
    links.new(gin.outputs["Size Variation"], size_var_pos.inputs[1])

    rand_size = nodes.new("FunctionNodeRandomValue")
    rand_size.data_type = "FLOAT"
    rand_size.location = (-1400, -60)
    links.new(size_var_neg.outputs["Value"], rand_size.inputs["Min"])
    links.new(size_var_pos.outputs["Value"], rand_size.inputs["Max"])
    links.new(gin.outputs["Seed"], rand_size.inputs["Seed"])
    rand_size.inputs["ID"].default_value = 0
    size_seed_add = _make_math(nodes, "ADD", (-1620, -240))
    links.new(gin.outputs["Seed"], size_seed_add.inputs[0])
    size_seed_add.inputs[1].default_value = 11
    links.new(size_seed_add.outputs["Value"], rand_size.inputs["Seed"])

    # Store base_size (before Flake Size multiply) & speed_mult (heavier flakes fall faster!)
    store_size = nodes.new("GeometryNodeStoreNamedAttribute")
    store_size.data_type = "FLOAT"
    store_size.domain = "POINT"
    store_size.inputs["Name"].default_value = "snow_size_fac"
    store_size.location = (-1100, 120)
    links.new(set_init_pos.outputs["Geometry"], store_size.inputs["Geometry"])
    links.new(rand_size.outputs["Value"], store_size.inputs["Value"])

    # Speed variation + slight coupling to flake size for realistic terminal velocity
    spd_var_neg = _make_math(nodes, "SUBTRACT", (-1380, -320))
    spd_var_neg.inputs[0].default_value = 1.0
    links.new(gin.outputs["Speed Variation"], spd_var_neg.inputs[1])

    spd_var_pos = _make_math(nodes, "ADD", (-1380, -440))
    spd_var_pos.inputs[0].default_value = 1.0
    links.new(gin.outputs["Speed Variation"], spd_var_pos.inputs[1])

    rand_spd = nodes.new("FunctionNodeRandomValue")
    rand_spd.data_type = "FLOAT"
    rand_spd.location = (-1160, -360)
    links.new(spd_var_neg.outputs["Value"], rand_spd.inputs["Min"])
    links.new(spd_var_pos.outputs["Value"], rand_spd.inputs["Max"])
    spd_seed_add = _make_math(nodes, "ADD", (-1380, -560))
    links.new(gin.outputs["Seed"], spd_seed_add.inputs[0])
    spd_seed_add.inputs[1].default_value = 29
    links.new(spd_seed_add.outputs["Value"], rand_spd.inputs["Seed"])

    # Blend speed factor with size factor (60% random, 40% size-based Stokes drift)
    spd_mix = nodes.new("ShaderNodeMix")
    spd_mix.data_type = "FLOAT"
    spd_mix.inputs["Factor"].default_value = 0.4
    spd_mix.location = (-940, -260)
    links.new(rand_spd.outputs["Value"], spd_mix.inputs["A"])
    links.new(rand_size.outputs["Value"], spd_mix.inputs["B"])

    store_spd = nodes.new("GeometryNodeStoreNamedAttribute")
    store_spd.data_type = "FLOAT"
    store_spd.domain = "POINT"
    store_spd.inputs["Name"].default_value = "snow_spd_fac"
    store_spd.location = (-900, 120)
    links.new(store_size.outputs["Geometry"], store_spd.inputs["Geometry"])
    links.new(spd_mix.outputs["Result"], store_spd.inputs["Value"])

    # Random phase & initial euler rotation
    rand_phase = nodes.new("FunctionNodeRandomValue")
    rand_phase.data_type = "FLOAT"
    rand_phase.inputs["Min"].default_value = 0.0
    rand_phase.inputs["Max"].default_value = math.tau
    rand_phase.location = (-900, -480)
    ph_seed_add = _make_math(nodes, "ADD", (-1100, -560))
    links.new(gin.outputs["Seed"], ph_seed_add.inputs[0])
    ph_seed_add.inputs[1].default_value = 53
    links.new(ph_seed_add.outputs["Value"], rand_phase.inputs["Seed"])

    store_phase = nodes.new("GeometryNodeStoreNamedAttribute")
    store_phase.data_type = "FLOAT"
    store_phase.domain = "POINT"
    store_phase.inputs["Name"].default_value = "snow_phase"
    store_phase.location = (-700, 120)
    links.new(store_spd.outputs["Geometry"], store_phase.inputs["Geometry"])
    links.new(rand_phase.outputs["Value"], store_phase.inputs["Value"])

    # Random tumble axis (normalized-ish vector in [-1, 1])
    rand_tumble = nodes.new("FunctionNodeRandomValue")
    rand_tumble.data_type = "FLOAT_VECTOR"
    rand_tumble.inputs["Min"].default_value = (-1.0, -1.0, -1.0)
    rand_tumble.inputs["Max"].default_value = (1.0, 1.0, 1.0)
    rand_tumble.location = (-700, -480)
    tb_seed_add = _make_math(nodes, "ADD", (-900, -640))
    links.new(gin.outputs["Seed"], tb_seed_add.inputs[0])
    tb_seed_add.inputs[1].default_value = 97
    links.new(tb_seed_add.outputs["Value"], rand_tumble.inputs["Seed"])

    store_tumble = nodes.new("GeometryNodeStoreNamedAttribute")
    store_tumble.data_type = "FLOAT_VECTOR"
    store_tumble.domain = "POINT"
    store_tumble.inputs["Name"].default_value = "snow_tumble_axis"
    store_tumble.location = (-500, 120)
    links.new(store_phase.outputs["Geometry"], store_tumble.inputs["Geometry"])
    links.new(rand_tumble.outputs["Value"], store_tumble.inputs["Value"])

    # Shared wind & gust vector
    wind_vec, _wind_dir, _total_wind = _build_wind_gust_vector(
        nodes,
        links,
        scene_time.outputs["Seconds"],
        gin.outputs["Wind Speed"],
        gin.outputs["Wind Angle"],
        gin.outputs["Gust Strength"],
        gin.outputs["Gust Frequency"],
        loc=(-1500, 820),
    )

    # ------------------------------------------------------------------
    # 3A. PROCEDURAL BRANCH (Instant scrubbable, infinite wrap)
    # ------------------------------------------------------------------
    p_pos_in = nodes.new("GeometryNodeInputPosition")
    p_pos_in.location = (-250, 760)

    p_attr_spd = nodes.new("GeometryNodeInputNamedAttribute")
    p_attr_spd.data_type = "FLOAT"
    p_attr_spd.inputs["Name"].default_value = "snow_spd_fac"
    p_attr_spd.location = (-250, 620)

    p_attr_ph = nodes.new("GeometryNodeInputNamedAttribute")
    p_attr_ph.data_type = "FLOAT"
    p_attr_ph.inputs["Name"].default_value = "snow_phase"
    p_attr_ph.location = (-250, 480)

    p_attr_tumb = nodes.new("GeometryNodeInputNamedAttribute")
    p_attr_tumb.data_type = "FLOAT_VECTOR"
    p_attr_tumb.inputs["Name"].default_value = "snow_tumble_axis"
    p_attr_tumb.location = (-250, 340)

    # Gravity displacement: -fall_speed * spd_fac * time
    p_fall = _make_math(nodes, "MULTIPLY", (0, 660))
    links.new(gin.outputs["Fall Speed"], p_fall.inputs[0])
    links.new(p_attr_spd.outputs["Attribute"], p_fall.inputs[1])

    p_fall_t = _make_math(nodes, "MULTIPLY", (170, 660))
    links.new(p_fall.outputs["Value"], p_fall_t.inputs[0])
    links.new(scene_time.outputs["Seconds"], p_fall_t.inputs[1])

    p_fall_neg = _make_math(nodes, "MULTIPLY", (340, 660))
    links.new(p_fall_t.outputs["Value"], p_fall_neg.inputs[0])
    p_fall_neg.inputs[1].default_value = -1.0

    p_fall_vec = nodes.new("ShaderNodeCombineXYZ")
    p_fall_vec.location = (510, 660)
    links.new(p_fall_neg.outputs["Value"], p_fall_vec.inputs["Z"])

    # Wind drift displacement: wind_vec * time
    p_wind_disp = _make_vec_math(nodes, "SCALE", (510, 820))
    links.new(wind_vec, p_wind_disp.inputs[0])
    links.new(scene_time.outputs["Seconds"], p_wind_disp.inputs["Scale"])

    # Flutter oscillation (leaf-like horizontal sway)
    p_fl_t = _make_math(nodes, "MULTIPLY", (0, 480))
    links.new(scene_time.outputs["Seconds"], p_fl_t.inputs[0])
    p_fl_t.inputs[1].default_value = 2.1

    p_fl_ph = _make_math(nodes, "ADD", (170, 480))
    links.new(p_fl_t.outputs["Value"], p_fl_ph.inputs[0])
    links.new(p_attr_ph.outputs["Attribute"], p_fl_ph.inputs[1])

    p_fl_sin = _make_math(nodes, "SINE", (340, 500))
    links.new(p_fl_ph.outputs["Value"], p_fl_sin.inputs[0])

    p_fl_cos = _make_math(nodes, "COSINE", (340, 380))
    links.new(p_fl_ph.outputs["Value"], p_fl_cos.inputs[0])

    p_fl_vec = nodes.new("ShaderNodeCombineXYZ")
    p_fl_vec.location = (510, 460)
    links.new(p_fl_sin.outputs["Value"], p_fl_vec.inputs["X"])
    links.new(p_fl_cos.outputs["Value"], p_fl_vec.inputs["Y"])

    p_fl_scaled = _make_vec_math(nodes, "SCALE", (680, 460))
    links.new(p_fl_vec.outputs["Vector"], p_fl_scaled.inputs[0])
    links.new(gin.outputs["Flutter Strength"], p_fl_scaled.inputs["Scale"])

    # 4D Noise turbulence
    p_noise = nodes.new("ShaderNodeTexNoise")
    p_noise.noise_dimensions = "4D"
    p_noise.location = (170, 1020)
    p_noise.inputs["Detail"].default_value = 2.0
    p_noise.inputs["Roughness"].default_value = 0.45
    links.new(p_pos_in.outputs["Position"], p_noise.inputs["Vector"])
    links.new(gin.outputs["Turbulence Scale"], p_noise.inputs["Scale"])
    p_nw = _make_math(nodes, "MULTIPLY", (-20, 960))
    links.new(scene_time.outputs["Seconds"], p_nw.inputs[0])
    links.new(gin.outputs["Turbulence Speed"], p_nw.inputs[1])
    links.new(p_nw.outputs["Value"], p_noise.inputs["W"])

    p_noise_ctr = _make_vec_math(nodes, "SUBTRACT", (360, 1020))
    links.new(p_noise.outputs["Color"], p_noise_ctr.inputs[0])
    p_noise_ctr.inputs[1].default_value = (0.5, 0.5, 0.5)

    p_noise_sc = _make_vec_math(nodes, "SCALE", (530, 1020))
    links.new(p_noise_ctr.outputs["Vector"], p_noise_sc.inputs[0])
    links.new(gin.outputs["Turbulence Strength"], p_noise_sc.inputs["Scale"])

    # Sum all procedural displacements
    p_sum1 = _make_vec_math(nodes, "ADD", (850, 740))
    links.new(p_pos_in.outputs["Position"], p_sum1.inputs[0])
    links.new(p_fall_vec.outputs["Vector"], p_sum1.inputs[1])

    p_sum2 = _make_vec_math(nodes, "ADD", (1020, 740))
    links.new(p_sum1.outputs["Vector"], p_sum2.inputs[0])
    links.new(p_wind_disp.outputs["Vector"], p_sum2.inputs[1])

    p_sum3 = _make_vec_math(nodes, "ADD", (1190, 740))
    links.new(p_sum2.outputs["Vector"], p_sum3.inputs[0])
    links.new(p_fl_scaled.outputs["Vector"], p_sum3.inputs[1])

    p_sum4 = _make_vec_math(nodes, "ADD", (1360, 740))
    links.new(p_sum3.outputs["Vector"], p_sum4.inputs[0])
    links.new(p_noise_sc.outputs["Vector"], p_sum4.inputs[1])

    p_wrapped = _wrap_around_center(
        nodes,
        links,
        p_sum4.outputs["Vector"],
        vol_center.outputs["Vector"],
        vol_size.outputs["Vector"],
        half_size.outputs["Vector"],
        loc=(1530, 740),
    )

    p_set_pos = nodes.new("GeometryNodeSetPosition")
    p_set_pos.location = (2380, 620)
    links.new(store_tumble.outputs["Geometry"], p_set_pos.inputs["Geometry"])
    links.new(p_wrapped, p_set_pos.inputs["Position"])

    # Procedural rotation Euler = tumble_axis * (time * tumble_speed + phase)
    p_rot_t = _make_math(nodes, "MULTIPLY", (1190, 420))
    links.new(scene_time.outputs["Seconds"], p_rot_t.inputs[0])
    links.new(gin.outputs["Tumble Speed"], p_rot_t.inputs[1])

    p_rot_ph = _make_math(nodes, "ADD", (1360, 420))
    links.new(p_rot_t.outputs["Value"], p_rot_ph.inputs[0])
    links.new(p_attr_ph.outputs["Attribute"], p_rot_ph.inputs[1])

    p_rot_vec = _make_vec_math(nodes, "SCALE", (1530, 420))
    links.new(p_attr_tumb.outputs["Attribute"], p_rot_vec.inputs[0])
    links.new(p_rot_ph.outputs["Value"], p_rot_vec.inputs["Scale"])

    p_store_rot = nodes.new("GeometryNodeStoreNamedAttribute")
    p_store_rot.data_type = "FLOAT_VECTOR"
    p_store_rot.domain = "POINT"
    p_store_rot.inputs["Name"].default_value = "snow_rot"
    p_store_rot.location = (2550, 620)
    links.new(p_set_pos.outputs["Geometry"], p_store_rot.inputs["Geometry"])
    links.new(p_rot_vec.outputs["Vector"], p_store_rot.inputs["Value"])

    # ------------------------------------------------------------------
    # 3B. SIMULATION ZONE BRANCH (Stateful drag, inertia, gusts, torque)
    # ------------------------------------------------------------------
    sim_in = nodes.new("GeometryNodeSimulationInput")
    sim_in.location = (-220, -280)
    sim_out = nodes.new("GeometryNodeSimulationOutput")
    sim_out.location = (2380, -280)
    sim_in.pair_with_output(sim_out)

    # Persistent simulation state items
    sim_out.state_items.new("VECTOR", "vel")
    sim_out.state_items.new("VECTOR", "rot")

    links.new(store_tumble.outputs["Geometry"], sim_in.inputs["Geometry"])

    s_pos = nodes.new("GeometryNodeInputPosition")
    s_pos.location = (60, -180)

    s_spd_fac = nodes.new("GeometryNodeInputNamedAttribute")
    s_spd_fac.data_type = "FLOAT"
    s_spd_fac.inputs["Name"].default_value = "snow_spd_fac"
    s_spd_fac.location = (60, -40)

    s_tumb_axis = nodes.new("GeometryNodeInputNamedAttribute")
    s_tumb_axis.data_type = "FLOAT_VECTOR"
    s_tumb_axis.inputs["Name"].default_value = "snow_tumble_axis"
    s_tumb_axis.location = (60, -420)

    # Terminal gravity velocity = (0, 0, -fall_speed * spd_fac)
    s_fall = _make_math(nodes, "MULTIPLY", (260, -40))
    links.new(gin.outputs["Fall Speed"], s_fall.inputs[0])
    links.new(s_spd_fac.outputs["Attribute"], s_fall.inputs[1])
    s_fall_neg = _make_math(nodes, "MULTIPLY", (420, -40))
    links.new(s_fall.outputs["Value"], s_fall_neg.inputs[0])
    s_fall_neg.inputs[1].default_value = -1.0
    s_grav = nodes.new("ShaderNodeCombineXYZ")
    s_grav.location = (580, -40)
    links.new(s_fall_neg.outputs["Value"], s_grav.inputs["Z"])

    # 4D Turbulent air velocity
    s_noise = nodes.new("ShaderNodeTexNoise")
    s_noise.noise_dimensions = "4D"
    s_noise.location = (260, -560)
    s_noise.inputs["Detail"].default_value = 2.0
    links.new(s_pos.outputs["Position"], s_noise.inputs["Vector"])
    links.new(gin.outputs["Turbulence Scale"], s_noise.inputs["Scale"])
    s_nw = _make_math(nodes, "MULTIPLY", (60, -640))
    links.new(scene_time.outputs["Seconds"], s_nw.inputs[0])
    links.new(gin.outputs["Turbulence Speed"], s_nw.inputs[1])
    links.new(s_nw.outputs["Value"], s_noise.inputs["W"])

    s_noise_ctr = _make_vec_math(nodes, "SUBTRACT", (440, -560))
    links.new(s_noise.outputs["Color"], s_noise_ctr.inputs[0])
    s_noise_ctr.inputs[1].default_value = (0.5, 0.5, 0.5)

    s_noise_vel = _make_vec_math(nodes, "SCALE", (600, -560))
    links.new(s_noise_ctr.outputs["Vector"], s_noise_vel.inputs[0])
    links.new(gin.outputs["Turbulence Strength"], s_noise_vel.inputs["Scale"])

    # Target velocity = wind_vec + turb_vel + gravity_vel
    s_tgt1 = _make_vec_math(nodes, "ADD", (780, -180))
    links.new(wind_vec, s_tgt1.inputs[0])
    links.new(s_grav.outputs["Vector"], s_tgt1.inputs[1])

    s_tgt = _make_vec_math(nodes, "ADD", (940, -180))
    links.new(s_tgt1.outputs["Vector"], s_tgt.inputs[0])
    links.new(s_noise_vel.outputs["Vector"], s_tgt.inputs[1])

    # Aerodynamic drag acceleration: (target_vel - vel) * drag * dt
    s_dv = _make_vec_math(nodes, "SUBTRACT", (1100, -260))
    links.new(s_tgt.outputs["Vector"], s_dv.inputs[0])
    links.new(sim_in.outputs["vel"], s_dv.inputs[1])

    s_drag_dt = _make_math(nodes, "MULTIPLY", (940, -400), clamp=True)
    links.new(gin.outputs["Drag"], s_drag_dt.inputs[0])
    links.new(sim_in.outputs["Delta Time"], s_drag_dt.inputs[1])

    s_vel_step = _make_vec_math(nodes, "SCALE", (1260, -260))
    links.new(s_dv.outputs["Vector"], s_vel_step.inputs[0])
    links.new(s_drag_dt.outputs["Value"], s_vel_step.inputs["Scale"])

    s_new_vel = _make_vec_math(nodes, "ADD", (1420, -260))
    links.new(sim_in.outputs["vel"], s_new_vel.inputs[0])
    links.new(s_vel_step.outputs["Vector"], s_new_vel.inputs[1])

    # Position step: pos + new_vel * dt, then wrap around camera volume
    s_dp = _make_vec_math(nodes, "SCALE", (1420, -80))
    links.new(s_new_vel.outputs["Vector"], s_dp.inputs[0])
    links.new(sim_in.outputs["Delta Time"], s_dp.inputs["Scale"])

    s_next_pos = _make_vec_math(nodes, "ADD", (1580, -80))
    links.new(s_pos.outputs["Position"], s_next_pos.inputs[0])
    links.new(s_dp.outputs["Vector"], s_next_pos.inputs[1])

    s_wrapped = _wrap_around_center(
        nodes,
        links,
        s_next_pos.outputs["Vector"],
        vol_center.outputs["Vector"],
        vol_size.outputs["Vector"],
        half_size.outputs["Vector"],
        loc=(1580, -340),
    )

    s_set_pos = nodes.new("GeometryNodeSetPosition")
    s_set_pos.location = (2060, -140)
    links.new(sim_in.outputs["Geometry"], s_set_pos.inputs["Geometry"])
    links.new(s_wrapped, s_set_pos.inputs["Position"])

    # Angular tumble step: rot += tumble_axis * tumble_speed * dt
    s_tumb_dt = _make_math(nodes, "MULTIPLY", (1260, -560))
    links.new(gin.outputs["Tumble Speed"], s_tumb_dt.inputs[0])
    links.new(sim_in.outputs["Delta Time"], s_tumb_dt.inputs[1])

    s_drot = _make_vec_math(nodes, "SCALE", (1420, -560))
    links.new(s_tumb_axis.outputs["Attribute"], s_drot.inputs[0])
    links.new(s_tumb_dt.outputs["Value"], s_drot.inputs["Scale"])

    s_new_rot = _make_vec_math(nodes, "ADD", (1580, -560))
    links.new(sim_in.outputs["rot"], s_new_rot.inputs[0])
    links.new(s_drot.outputs["Vector"], s_new_rot.inputs[1])

    s_store_rot = nodes.new("GeometryNodeStoreNamedAttribute")
    s_store_rot.data_type = "FLOAT_VECTOR"
    s_store_rot.domain = "POINT"
    s_store_rot.inputs["Name"].default_value = "snow_rot"
    s_store_rot.location = (2210, -140)
    links.new(s_set_pos.outputs["Geometry"], s_store_rot.inputs["Geometry"])
    links.new(s_new_rot.outputs["Vector"], s_store_rot.inputs["Value"])

    links.new(s_store_rot.outputs["Geometry"], sim_out.inputs["Geometry"])
    links.new(s_new_vel.outputs["Vector"], sim_out.inputs["vel"])
    links.new(s_new_rot.outputs["Vector"], sim_out.inputs["rot"])

    # ------------------------------------------------------------------
    # 4. Hybrid Physics Mode Switch
    # ------------------------------------------------------------------
    mode_switch = nodes.new("GeometryNodeSwitch")
    mode_switch.input_type = "GEOMETRY"
    mode_switch.location = (2620, 140)
    links.new(gin.outputs["Use Simulation"], mode_switch.inputs["Switch"])
    links.new(p_store_rot.outputs["Geometry"], mode_switch.inputs["False"])
    links.new(sim_out.outputs["Geometry"], mode_switch.inputs["True"])

    # ------------------------------------------------------------------
    # 5. Instance Realistic Snowflake Cards + Camera Distance Fade + Glint
    # ------------------------------------------------------------------
    coll_info = nodes.new("GeometryNodeCollectionInfo")
    coll_info.transform_space = "ORIGINAL"
    coll_info.inputs["Separate Children"].default_value = True
    coll_info.inputs["Reset Children"].default_value = True
    coll_info.location = (2200, 320)
    links.new(gin.outputs["Flake Collection"], coll_info.inputs["Collection"])

    inst_size_attr = nodes.new("GeometryNodeInputNamedAttribute")
    inst_size_attr.data_type = "FLOAT"
    inst_size_attr.inputs["Name"].default_value = "snow_size_fac"
    inst_size_attr.location = (2200, 160)

    inst_rot_attr = nodes.new("GeometryNodeInputNamedAttribute")
    inst_rot_attr.data_type = "FLOAT_VECTOR"
    inst_rot_attr.inputs["Name"].default_value = "snow_rot"
    inst_rot_attr.location = (2200, 40)

    inst_scale = _make_math(nodes, "MULTIPLY", (2420, 180))
    links.new(inst_size_attr.outputs["Attribute"], inst_scale.inputs[0])
    links.new(gin.outputs["Flake Size"], inst_scale.inputs[1])

    rand_idx = nodes.new("FunctionNodeRandomValue")
    rand_idx.data_type = "INT"
    rand_idx.inputs["Min"].default_value = 0
    rand_idx.inputs["Max"].default_value = 100
    rand_idx.location = (2420, 340)
    links.new(gin.outputs["Seed"], rand_idx.inputs["Seed"])

    inst_on_pts = nodes.new("GeometryNodeInstanceOnPoints")
    inst_on_pts.location = (2760, 140)
    inst_on_pts.inputs["Pick Instance"].default_value = True
    links.new(mode_switch.outputs["Output"], inst_on_pts.inputs["Points"])
    links.new(coll_info.outputs["Instances"], inst_on_pts.inputs["Instance"])
    links.new(rand_idx.outputs["Value"], inst_on_pts.inputs["Instance Index"])
    links.new(inst_rot_attr.outputs["Attribute"], inst_on_pts.inputs["Rotation"])
    links.new(inst_scale.outputs["Value"], inst_on_pts.inputs["Scale"])

    # Compute smooth camera near/far fade on INSTANCE domain
    inst_pos = nodes.new("GeometryNodeInputPosition")
    inst_pos.location = (2420, -480)

    cam_dist = _make_vec_math(nodes, "DISTANCE", (2600, -480))
    links.new(inst_pos.outputs["Position"], cam_dist.inputs[0])
    links.new(cam_info.outputs["Location"], cam_dist.inputs[1])

    near_fade_end = _make_math(nodes, "ADD", (2420, -640))
    links.new(gin.outputs["Near Fade"], near_fade_end.inputs[0])
    near_fade_end.inputs[1].default_value = 1.0

    near_ramp = nodes.new("ShaderNodeMapRange")
    near_ramp.clamp = True
    near_ramp.location = (2600, -640)
    links.new(cam_dist.outputs["Value"], near_ramp.inputs["Value"])
    links.new(gin.outputs["Near Fade"], near_ramp.inputs["From Min"])
    links.new(near_fade_end.outputs["Value"], near_ramp.inputs["From Max"])
    near_ramp.inputs["To Min"].default_value = 0.0
    near_ramp.inputs["To Max"].default_value = 1.0

    far_ramp = nodes.new("ShaderNodeMapRange")
    far_ramp.clamp = True
    far_ramp.location = (2600, -880)
    links.new(cam_dist.outputs["Value"], far_ramp.inputs["Value"])
    links.new(gin.outputs["Far Fade Start"], far_ramp.inputs["From Min"])
    links.new(gin.outputs["Far Fade End"], far_ramp.inputs["From Max"])
    far_ramp.inputs["To Min"].default_value = 1.0
    far_ramp.inputs["To Max"].default_value = 0.0

    fade_mul = _make_math(nodes, "MULTIPLY", (2790, -640), clamp=True)
    links.new(near_ramp.outputs["Result"], fade_mul.inputs[0])
    links.new(far_ramp.outputs["Result"], fade_mul.inputs[1])

    store_fade = nodes.new("GeometryNodeStoreNamedAttribute")
    store_fade.data_type = "FLOAT"
    store_fade.domain = "INSTANCE"
    store_fade.inputs["Name"].default_value = "snow_fade"
    store_fade.location = (2940, 140)
    links.new(inst_on_pts.outputs["Instances"], store_fade.inputs["Geometry"])
    links.new(fade_mul.outputs["Value"], store_fade.inputs["Value"])

    # Per-instance sparkle/glint seed
    rand_glint = nodes.new("FunctionNodeRandomValue")
    rand_glint.data_type = "FLOAT"
    rand_glint.inputs["Min"].default_value = 0.0
    rand_glint.inputs["Max"].default_value = 1.0
    rand_glint.location = (2790, -260)
    gl_seed = _make_math(nodes, "ADD", (2600, -260))
    links.new(gin.outputs["Seed"], gl_seed.inputs[0])
    gl_seed.inputs[1].default_value = 131
    links.new(gl_seed.outputs["Value"], rand_glint.inputs["Seed"])

    store_glint = nodes.new("GeometryNodeStoreNamedAttribute")
    store_glint.data_type = "FLOAT"
    store_glint.domain = "INSTANCE"
    store_glint.inputs["Name"].default_value = "snow_glint"
    store_glint.location = (3070, 140)
    links.new(store_fade.outputs["Geometry"], store_glint.inputs["Geometry"])
    links.new(rand_glint.outputs["Value"], store_glint.inputs["Value"])

    links.new(store_glint.outputs["Geometry"], gout.inputs["Geometry"])

    # Store reference if provided
    if collection is not None:
        ng["default_collection"] = collection.name

    return ng


def _socket_id_map(ng: bpy.types.NodeTree) -> dict[str, str]:
    """Map human-readable input socket name -> Blender modifier identifier."""
    mapping: dict[str, str] = {}
    for item in ng.interface.items_tree:
        if item.item_type == "SOCKET" and item.in_out == "INPUT":
            mapping[item.name] = item.identifier
    return mapping


def _set_modifier_input(mod: bpy.types.NodesModifier, ident: str, value) -> None:
    """Set a Geometry Nodes modifier input across Blender 5.0-5.1 and 5.2+ APIs."""
    # Blender 5.2+ stores modifier inputs under mod.properties.inputs[ident]["value"]
    props = getattr(mod, "properties", None)
    if props is not None and hasattr(props, "inputs"):
        inputs = props.inputs
        if ident in inputs:
            inputs[ident]["value"] = value
            return
    # Blender 4.x / 5.0 / 5.1 stores modifier inputs as IDProperties on the modifier
    mod[ident] = value


def apply_settings_to_modifier(mod: bpy.types.NodesModifier, settings, flake_collection=None) -> None:
    """Push all SnowfallSettings values onto the Geometry Nodes modifier."""
    if mod is None or mod.node_group is None:
        return
    ids = _socket_id_map(mod.node_group)

    def _set(name: str, value) -> None:
        ident = ids.get(name)
        if ident is not None:
            _set_modifier_input(mod, ident, value)

    _set("Use Simulation", settings.physics_mode == "SIMULATION")
    if flake_collection is not None:
        _set("Flake Collection", flake_collection)
    _set("Count", int(settings.count))
    _set("Seed", int(settings.seed))
    _set("Flake Size", float(settings.flake_size))
    _set("Size Variation", float(settings.size_variation))
    _set("Fall Speed", float(settings.fall_speed))
    _set("Speed Variation", float(settings.speed_variation))
    _set("Wind Speed", float(settings.wind_speed))
    _set("Wind Angle", math.radians(float(settings.wind_angle)))
    _set("Gust Strength", float(settings.gust_strength))
    _set("Gust Frequency", float(settings.gust_frequency))
    _set("Turbulence Strength", float(settings.turbulence_strength))
    _set("Turbulence Scale", float(settings.turbulence_scale))
    _set("Turbulence Speed", float(settings.turbulence_speed))
    _set("Flutter Strength", float(settings.flutter_strength))
    _set("Tumble Speed", float(settings.tumble_speed))
    _set("Drag", float(settings.drag))
    _set("Volume Width", float(settings.volume_width))
    _set("Volume Depth", float(settings.volume_depth))
    _set("Volume Height", float(settings.volume_height))
    _set("Near Fade", float(settings.near_fade))
    _set("Far Fade Start", float(settings.far_fade_start))
    _set("Far Fade End", float(settings.far_fade_end))
    _set("Camera Forward Offset", float(settings.camera_forward_offset))

    # Trigger clean viewport depsgraph update
    mod.id_data.update_tag()
    if mod.id_data.data is not None:
        mod.id_data.data.update()


def find_rig_object() -> bpy.types.Object | None:
    for obj in bpy.data.objects:
        if obj.get("is_snowfall_rig"):
            return obj
    return None


def find_rig_modifier(obj: bpy.types.Object | None) -> bpy.types.NodesModifier | None:
    if obj is None:
        return None
    mod = obj.modifiers.get(RIG_MODIFIER_NAME)
    if mod and mod.type == "NODES":
        return mod
    return None
