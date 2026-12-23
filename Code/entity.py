from abc import ABC, abstractmethod
import pygame

from settings import WINDOW_HEIGHT, WINDOW_WIDTH, load_animation_frames, resource_path


def resolve_tile_collisions(hitbox, collision_sprites, direction, axis, move_x=None):
    """Resolve AABB collisions along 'horizontal' or 'vertical' axis.

    Returns (collided, landed) booleans.
    """
    dx = direction.x if move_x is None else move_x
    collided = False
    landed = False
    for sprite in collision_sprites:
        if sprite.rect.colliderect(hitbox):
            collided = True
            if axis == 'horizontal':
                if dx > 0:
                    hitbox.right = sprite.rect.left
                elif dx < 0:
                    hitbox.left = sprite.rect.right
            elif axis == 'vertical':
                if direction.y > 0:
                    hitbox.bottom = sprite.rect.top
                    direction.y = 0
                    landed = True
                elif direction.y < 0:
                    hitbox.top = sprite.rect.bottom
                    direction.y = 0
    return collided, landed


# ========================= Sprite Groups =========================
class AllSprites(pygame.sprite.Group):
    def __init__(self):
        super().__init__()
        self.display_surface = pygame.display.get_surface()
        self.offset = pygame.Vector2(0, 0)

    def draw(self, target_pos, map_w, map_h):
        self.offset.x = max(min(-(target_pos[0] - WINDOW_WIDTH / 2), 0), WINDOW_WIDTH - map_w)
        self.offset.y = max(min(-(target_pos[1] - WINDOW_HEIGHT / 2), 0), WINDOW_HEIGHT - map_h)

        for sprite in sorted(self, key=lambda s: getattr(s, 'draw_layer', 0)):
            if sprite.image and sprite.rect:
                self.display_surface.blit(sprite.image, pygame.Vector2(sprite.rect.topleft) + self.offset)
            if hasattr(sprite, 'draw'):
                sprite.draw(self.display_surface, self.offset)
            if hasattr(sprite, 'hand_image') and sprite.hand_image is not None:
                self.display_surface.blit(
                    sprite.hand_image,
                    sprite.rect.topleft + pygame.Vector2(0, -5) + self.offset,
                )


class Sprite(pygame.sprite.Sprite):
    def __init__(self, pos, surf, groups):
        super().__init__(groups)
        self.image = surf
        self.rect = self.image.get_frect(topleft=pos)


# ========================= Abstract Entity Class =========================
class Entity(pygame.sprite.Sprite, ABC):
    def __init__(self, groups):
        super().__init__(groups)

    def import_assets(self):
        pass

    def move(self, dt=0):
        pass

    def get_hitbox(self):
        if hasattr(self, 'entity_hitbox'):
            return self.entity_hitbox
        if hasattr(self, 'player_hitbox'):
            return self.player_hitbox
        return self.rect

    @abstractmethod
    def update(self, dt):
        pass


# ========================= World Pickups =========================
class PickupDrop(pygame.sprite.Sprite):
    def __init__(self, pos, groups, player, frames_path, attr_name, max_attr_name):
        super().__init__(groups)
        self.player = player
        self.attr_name = attr_name
        self.max_attr_name = max_attr_name

        self.frames = load_animation_frames(frames_path)
        self.frame_index = 0
        self.animation_speed = 6
        self.image = self.frames[self.frame_index]
        self.rect = self.image.get_rect(center=pos)
        self.timer = 0

    def update(self, dt):
        self.timer += self.animation_speed * dt
        if self.timer >= 1:
            self.timer = 0
            self.frame_index = (self.frame_index + 1) % len(self.frames)
            self.image = self.frames[self.frame_index]

        current_val = getattr(self.player, self.attr_name)
        max_val = getattr(self.player, self.max_attr_name)
        if self.rect.colliderect(self.player.player_hitbox) and current_val < max_val:
            setattr(self.player, self.attr_name, min(current_val + 1, max_val))
            self.kill()


class KnifeDrop(PickupDrop):
    def __init__(self, pos, groups, player):
        super().__init__(
            pos,
            groups,
            player,
            resource_path('Assets', 'ui', 'knife_in_world'),
            'knives',
            'max_knives',
        )


class PotionDrop(PickupDrop):
    def __init__(self, pos, groups, player):
        super().__init__(
            pos,
            groups,
            player,
            resource_path('Assets', 'ui', 'potion_in_world'),
            'potions',
            'max_potions',
        )
