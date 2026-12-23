import pygame
from pytmx.util_pygame import load_pygame

import sys
import random
import math
from abc import ABC, abstractmethod

from os import walk, listdir
from os.path import join, dirname, abspath, isfile
from pathlib import Path
import xml.etree.ElementTree as ET


IMAGE_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.bmp', '.webp')
_IMAGE_CACHE = {}
_FRAMES_CACHE = {}


def load_image_cached(path):
    """Load an image with alpha and cache the converted Surface."""
    key = abspath(path)
    surf = _IMAGE_CACHE.get(key)
    if surf is None:
        surf = pygame.image.load(path).convert_alpha()
        _IMAGE_CACHE[key] = surf
    return surf


def load_animation_frames(path):
    """Safely load, sort, and cache animation image frames from a directory."""
    key = abspath(path)
    cached = _FRAMES_CACHE.get(key)
    if cached is not None:
        return list(cached)

    image_files = [
        f for f in listdir(path)
        if isfile(join(path, f)) and f.lower().endswith(IMAGE_EXTENSIONS)
    ]

    def sort_key(filename):
        stem = filename.rsplit('.', 1)[0]
        return (0, int(stem)) if stem.isdigit() else (1, filename.lower())

    image_files.sort(key=sort_key)
    frames = [load_image_cached(join(path, f)) for f in image_files]
    _FRAMES_CACHE[key] = frames
    return list(frames)


# Default resolution
WINDOW_WIDTH, WINDOW_HEIGHT = 640, 360

# Tile size and framerate
TILE_SIZE = 32 
FRAMERATE = 60