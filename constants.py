"""Constants, naming, and cinematic presets for Cinematic Snowfall."""

from __future__ import annotations

import os

ADDON_DIR = os.path.dirname(os.path.abspath(__file__))
BUNDLED_TEX_DIR = os.path.join(ADDON_DIR, "assets", "textures")

RIG_OBJECT_NAME = "Snowfall_Rig"
RIG_MODIFIER_NAME = "CinematicSnowfall"
NODE_GROUP_NAME = "GN_Cinematic_Snowfall"
FLAKE_COLLECTION_NAME = "Snowfall_Flakes"
FLAKE_MATERIAL_PREFIX = "Snowfall_Mat_"

SUPPORTED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tga", ".tif", ".tiff", ".webp", ".exr"}

# Presets store values mapped directly onto SnowfallSettings attributes.
PRESETS: dict[str, dict] = {
    "LIGHT_FLURRIES": {
        "label": "Light Flurries",
        "count": 1800,
        "flake_size": 0.022,
        "size_variation": 0.55,
        "fall_speed": 0.75,
        "speed_variation": 0.45,
        "wind_speed": 0.45,
        "wind_angle": 25.0,
        "gust_strength": 0.35,
        "gust_frequency": 0.28,
        "turbulence_strength": 0.55,
        "turbulence_scale": 0.35,
        "turbulence_speed": 0.4,
        "flutter_strength": 0.35,
        "tumble_speed": 1.6,
        "drag": 2.2,
        "volume_width": 20.0,
        "volume_depth": 22.0,
        "volume_height": 12.0,
        "near_fade": 0.8,
        "far_fade_start": 10.0,
        "far_fade_end": 18.0,
        "brightness": 1.25,
        "translucency": 0.55,
        "glint_strength": 0.45,
    },
    "STEADY_SNOW": {
        "label": "Steady Snow",
        "count": 4500,
        "flake_size": 0.028,
        "size_variation": 0.65,
        "fall_speed": 1.15,
        "speed_variation": 0.5,
        "wind_speed": 0.9,
        "wind_angle": 32.0,
        "gust_strength": 0.55,
        "gust_frequency": 0.35,
        "turbulence_strength": 0.75,
        "turbulence_scale": 0.42,
        "turbulence_speed": 0.55,
        "flutter_strength": 0.45,
        "tumble_speed": 2.4,
        "drag": 2.5,
        "volume_width": 22.0,
        "volume_depth": 24.0,
        "volume_height": 14.0,
        "near_fade": 0.8,
        "far_fade_start": 11.0,
        "far_fade_end": 20.0,
        "brightness": 1.35,
        "translucency": 0.6,
        "glint_strength": 0.55,
    },
    "CINEMATIC_HEAVY": {
        "label": "Cinematic Heavy",
        "count": 9000,
        "flake_size": 0.036,
        "size_variation": 0.78,
        "fall_speed": 1.55,
        "speed_variation": 0.6,
        "wind_speed": 1.8,
        "wind_angle": 40.0,
        "gust_strength": 1.2,
        "gust_frequency": 0.45,
        "turbulence_strength": 1.15,
        "turbulence_scale": 0.38,
        "turbulence_speed": 0.7,
        "flutter_strength": 0.55,
        "tumble_speed": 3.4,
        "drag": 2.8,
        "volume_width": 24.0,
        "volume_depth": 26.0,
        "volume_height": 15.0,
        "near_fade": 0.9,
        "far_fade_start": 12.0,
        "far_fade_end": 22.0,
        "brightness": 1.4,
        "translucency": 0.65,
        "glint_strength": 0.75,
    },
    "BLIZZARD": {
        "label": "Blizzard",
        "count": 16000,
        "flake_size": 0.032,
        "size_variation": 0.82,
        "fall_speed": 2.8,
        "speed_variation": 0.55,
        "wind_speed": 6.5,
        "wind_angle": 20.0,
        "gust_strength": 3.8,
        "gust_frequency": 0.85,
        "turbulence_strength": 2.4,
        "turbulence_scale": 0.3,
        "turbulence_speed": 1.4,
        "flutter_strength": 0.85,
        "tumble_speed": 6.5,
        "drag": 3.4,
        "volume_width": 26.0,
        "volume_depth": 28.0,
        "volume_height": 16.0,
        "near_fade": 1.0,
        "far_fade_start": 12.0,
        "far_fade_end": 24.0,
        "brightness": 1.45,
        "translucency": 0.7,
        "glint_strength": 0.85,
    },
}

PRESET_ITEMS = [
    (key, data["label"], f"Apply the {data['label']} snowfall preset")
    for key, data in PRESETS.items()
]
