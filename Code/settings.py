from os import listdir
from os.path import abspath, isfile, join
from pathlib import Path
import pygame


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def resource_path(*parts):
    """Resolve a path relative to the project root regardless of current working directory."""
    return str(PROJECT_ROOT.joinpath(*parts))


IMAGE_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.bmp', '.webp')
_IMAGE_CACHE = {}
_FRAMES_CACHE = {}


def load_image_cached(path):
    """Load an image with alpha and cache the converted Surface."""
    resolved = path if Path(path).is_absolute() else resource_path(path)
    key = abspath(resolved)
    surf = _IMAGE_CACHE.get(key)
    if surf is None:
        surf = pygame.image.load(resolved).convert_alpha()
        _IMAGE_CACHE[key] = surf
    return surf


def load_animation_frames(path):
    """Safely load, sort, and cache animation image frames from a directory."""
    resolved = path if Path(path).is_absolute() else resource_path(path)
    key = abspath(resolved)
    cached = _FRAMES_CACHE.get(key)
    if cached is not None:
        return list(cached)

    image_files = [
        f for f in listdir(resolved)
        if isfile(join(resolved, f)) and f.lower().endswith(IMAGE_EXTENSIONS)
    ]

    def sort_key(filename):
        stem = filename.rsplit('.', 1)[0]
        return (0, int(stem)) if stem.isdigit() else (1, filename.lower())

    image_files.sort(key=sort_key)
    frames = [load_image_cached(join(resolved, f)) for f in image_files]
    _FRAMES_CACHE[key] = frames
    return list(frames)


# Default resolution
WINDOW_WIDTH, WINDOW_HEIGHT = 640, 360

# Tile size and framerate
TILE_SIZE = 32
FRAMERATE = 60
