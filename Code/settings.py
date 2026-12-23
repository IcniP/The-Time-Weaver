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


def load_animation_frames(path):
    """Safely load and sort animation image frames from a directory."""
    image_files = [
        f for f in listdir(path)
        if isfile(join(path, f)) and f.lower().endswith(IMAGE_EXTENSIONS)
    ]

    def sort_key(filename):
        stem = filename.rsplit('.', 1)[0]
        return (0, int(stem)) if stem.isdigit() else (1, filename.lower())

    image_files.sort(key=sort_key)
    return [pygame.image.load(join(path, f)).convert_alpha() for f in image_files]


# Default resolution
WINDOW_WIDTH, WINDOW_HEIGHT = 640, 360

# Tile size and framerate
TILE_SIZE = 32 
FRAMERATE = 60