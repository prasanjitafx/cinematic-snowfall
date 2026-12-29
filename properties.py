"""Scene properties and live Geometry Nodes / shader update callbacks."""

from __future__ import annotations

import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    IntProperty,
    StringProperty,
)

from .constants import FLAKE_COLLECTION_NAME, PRESET_ITEMS
from .geonodes import apply_settings_to_modifier, find_rig_modifier, find_rig_object
from .materials import update_all_flake_materials


def _sync_geonodes(self, context: bpy.types.Context) -> None:
    if context is None:
        return
    rig = find_rig_object()
    mod = find_rig_modifier(rig)
    if mod is None:
        return
    coll = bpy.data.collections.get(FLAKE_COLLECTION_NAME)
    apply_settings_to_modifier(mod, self, flake_collection=coll)


def _sync_shader(self, _context: bpy.types.Context) -> None:
    update_all_flake_materials(
        brightness=self.brightness,
        translucency=self.translucency,
        glint_strength=self.glint_strength,
        tint=tuple(self.snow_tint),
    )


class SnowfallSettings(bpy.types.PropertyGroup):
    """All N-panel parameters for Cinematic Snowfall."""

    preset: EnumProperty(
        name="Preset",
        description="Quick cinematic snowfall weather preset",
        items=PRESET_ITEMS,
        default="STEADY_SNOW",
    )

    physics_mode: EnumProperty(
        name="Physics Mode",
        description="Switch between instant procedural math and stateful Simulation Zone physics",
        items=[
            (
                "PROCEDURAL",
                "Procedural (Instant)",
                "Zero-bake, scrubbable falling snow with wind, gusts, turbulence, and flutter",
            ),
            (
                "SIMULATION",
                "Simulation Zone (Bakeable)",
                "Stateful velocity/inertia physics with aerodynamic drag and gusts (supports baking)",
            ),
        ],
        default="PROCEDURAL",
        update=_sync_geonodes,
    )

    # Textures
    texture_source: EnumProperty(
        name="Textures",
        description="Use bundled realistic crystal PNGs or your own custom image(s)",
        items=[
            ("BUNDLED", "Bundled Crystal Pack (6)", "Use the 6 included realistic snowflake PNG crystals"),
            ("CUSTOM", "Custom Folder / Image", "Load snowflake PNG/EXR/TGA images from a custom path"),
        ],
        default="BUNDLED",
    )
    custom_texture_path: StringProperty(
        name="Custom Path",
        description="Folder of snowflake PNGs or a single image file with transparency",
        subtype="FILE_PATH",
        default="",
    )
    loaded_texture_count: IntProperty(
        name="Loaded Textures",
        default=0,
    )

    # Emission & Flakes
    count: IntProperty(
        name="Flake Count",
        description="Number of active snowflakes inside the camera-relative volume",
        default=4500,
        min=50,
        max=150000,
        soft_max=40000,
        update=_sync_geonodes,
    )
    seed: IntProperty(
        name="Seed",
        description="Random seed for crystal distribution, sizes, and flutter phases",
        default=42,
        min=0,
        max=100000,
        update=_sync_geonodes,
    )
    flake_size: FloatProperty(
        name="Flake Size",
        description="Base physical size of snowflake crystals (meters)",
        default=0.028,
        min=0.002,
        max=0.5,
        soft_max=0.12,
        precision=4,
        subtype="DISTANCE",
        update=_sync_geonodes,
    )
    size_variation: FloatProperty(
        name="Size Variation",
        description="Random scale spread between tiny snow dust and broad dendritic flakes",
        default=0.65,
        min=0.0,
        max=0.95,
        subtype="FACTOR",
        update=_sync_geonodes,
    )

    # Physics & Wind
    fall_speed: FloatProperty(
        name="Fall Speed",
        description="Base terminal fall speed in meters per second",
        default=1.15,
        min=0.0,
        max=15.0,
        soft_max=5.0,
        update=_sync_geonodes,
    )
    speed_variation: FloatProperty(
        name="Speed Variation",
        description="Natural speed difference across flakes (coupled to flake size)",
        default=0.5,
        min=0.0,
        max=0.95,
        subtype="FACTOR",
        update=_sync_geonodes,
    )
    wind_speed: FloatProperty(
        name="Wind Speed",
        description="Steady horizontal wind speed (m/s)",
        default=0.9,
        min=0.0,
        max=25.0,
        soft_max=10.0,
        update=_sync_geonodes,
    )
    wind_angle: FloatProperty(
        name="Wind Direction",
        description="Horizontal wind direction in degrees",
        default=32.0,
        min=-180.0,
        max=180.0,
        subtype="ANGLE",
        update=_sync_geonodes,
    )
    gust_strength: FloatProperty(
        name="Gust Strength",
        description="Strength of organic multi-octave wind gusts",
        default=0.55,
        min=0.0,
        max=15.0,
        soft_max=5.0,
        update=_sync_geonodes,
    )
    gust_frequency: FloatProperty(
        name="Gust Frequency",
        description="How often wind gusts rise and fall",
        default=0.35,
        min=0.02,
        max=3.0,
        update=_sync_geonodes,
    )
    turbulence_strength: FloatProperty(
        name="Turbulence",
        description="4D air swirl / eddy strength",
        default=0.75,
        min=0.0,
        max=10.0,
        soft_max=3.0,
        update=_sync_geonodes,
    )
    turbulence_scale: FloatProperty(
        name="Turbulence Scale",
        description="Spatial scale of air eddies (smaller = broader swirls)",
        default=0.42,
        min=0.05,
        max=3.0,
        update=_sync_geonodes,
    )
    turbulence_speed: FloatProperty(
        name="Turbulence Speed",
        description="How quickly air eddies evolve over time",
        default=0.55,
        min=0.0,
        max=3.0,
        update=_sync_geonodes,
    )
    flutter_strength: FloatProperty(
        name="Flutter",
        description="Side-to-side leaf-like sway for falling crystals (Procedural mode)",
        default=0.45,
        min=0.0,
        max=3.0,
        soft_max=1.5,
        update=_sync_geonodes,
    )
    tumble_speed: FloatProperty(
        name="Tumble Speed",
        description="3D rotational tumbling speed of falling crystals",
        default=2.4,
        min=0.0,
        max=20.0,
        soft_max=8.0,
        update=_sync_geonodes,
    )
    drag: FloatProperty(
        name="Air Drag",
        description="Aerodynamic drag relaxation rate (Simulation Zone mode)",
        default=2.5,
        min=0.1,
        max=15.0,
        soft_max=6.0,
        update=_sync_geonodes,
    )

    # Camera Volume & Fade
    volume_width: FloatProperty(
        name="Width",
        description="Snow volume width around the active camera (meters)",
        default=22.0,
        min=2.0,
        max=120.0,
        subtype="DISTANCE",
        update=_sync_geonodes,
    )
    volume_depth: FloatProperty(
        name="Depth",
        description="Snow volume depth around the active camera (meters)",
        default=24.0,
        min=2.0,
        max=120.0,
        subtype="DISTANCE",
        update=_sync_geonodes,
    )
    volume_height: FloatProperty(
        name="Height",
        description="Snow volume height around the active camera (meters)",
        default=14.0,
        min=2.0,
        max=80.0,
        subtype="DISTANCE",
        update=_sync_geonodes,
    )
    camera_forward_offset: FloatProperty(
        name="Forward Offset",
        description="Shift snow volume forward (+) or backward (-) along the camera view axis",
        default=0.0,
        min=-30.0,
        max=30.0,
        subtype="DISTANCE",
        update=_sync_geonodes,
    )
    near_fade: FloatProperty(
        name="Near Fade",
        description="Distance from camera where flakes smoothly fade in (prevents giant near-clip flakes)",
        default=0.8,
        min=0.0,
        max=10.0,
        subtype="DISTANCE",
        update=_sync_geonodes,
    )
    far_fade_start: FloatProperty(
        name="Far Fade Start",
        description="Distance from camera where flakes begin fading out",
        default=11.0,
        min=1.0,
        max=120.0,
        subtype="DISTANCE",
        update=_sync_geonodes,
    )
    far_fade_end: FloatProperty(
        name="Far Fade End",
        description="Distance from camera where flakes are completely invisible",
        default=20.0,
        min=2.0,
        max=200.0,
        subtype="DISTANCE",
        update=_sync_geonodes,
    )

    # Shader / Lookdev
    snow_tint: FloatVectorProperty(
        name="Crystal Tint",
        description="Color tint multiplied over the snowflake textures",
        subtype="COLOR",
        size=3,
        min=0.0,
        max=1.0,
        default=(0.93, 0.96, 1.0),
        update=_sync_shader,
    )
    brightness: FloatProperty(
        name="Brightness",
        description="Overall ice crystal brightness multiplier",
        default=1.35,
        min=0.1,
        max=4.0,
        update=_sync_shader,
    )
    translucency: FloatProperty(
        name="Translucency",
        description="Backlit translucency mix (makes snow glow near streetlamps, sun, or moon)",
        default=0.6,
        min=0.0,
        max=1.0,
        subtype="FACTOR",
        update=_sync_shader,
    )
    glint_strength: FloatProperty(
        name="Crystal Glint",
        description="Subtle view-angle sparkle highlight as snowflakes tumble",
        default=0.55,
        min=0.0,
        max=3.0,
        soft_max=1.5,
        update=_sync_shader,
    )

    # UI foldouts
    ui_show_physics: BoolProperty(name="Physics & Wind", default=True)
    ui_show_volume: BoolProperty(name="Camera Volume & Fade", default=False)
    ui_show_shading: BoolProperty(name="Shading & Lookdev", default=False)
    ui_show_textures: BoolProperty(name="Snowflake Textures", default=False)
