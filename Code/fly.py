import math
from os.path import join
import pygame

from effects import FireBlast, draw_windup_glint, wraith_attack, wraith_hit
from entity import Entity
from settings import TILE_SIZE, WINDOW_HEIGHT, WINDOW_WIDTH, load_animation_frames, load_image_cached, resource_path

class Fly(Entity):
    def __init__(self, pos, groups, collision_sprites, player, range_rect = None):
        super().__init__(groups)
        self.start_pos = pygame.Vector2(pos)
        self.range_rect = range_rect
        self.player = player
        self.collision_sprites = collision_sprites

        self.animations = {k: [] for k in ['fly', 'attack']}
        self.state = 'fly'
        self.frame_index = 0
        self.animation_speed = 6

        self.import_assets()
        self.image = self.animations[self.state][self.frame_index]
        self.rect = self.image.get_rect(center=pos)
        self.direction = pygame.Vector2(1, 0)
        self.speed = 100
        self.facing_right = True

        # Wander bounds
        self.left_bound = self.start_pos.x - TILE_SIZE * 4
        self.right_bound = self.start_pos.x + TILE_SIZE * 4

        # Attack
        self.attack_cd = 3000  # ms
        self.last_attack_time = 0
        self.winding_up = False
        self.windup_timer = 0.0
        self.windup_duration = 0.4
        self.projectiles = groups  # will spawn projectiles into AllSprites

        self.entity_hitbox = pygame.Rect(0, 0, 32, 32)

        self.__hp = 1
        self.death_time = 0
        self.death_duration = 400
    
    def import_assets(self):
        base_path = resource_path('Assets', 'Enemy', 'Wraith')
        for action in self.animations:
            full_path = join(base_path, action)
            self.animations[action] = self.import_folder(full_path)

    def import_folder(self, path):
        return load_animation_frames(path)

    def take_damage(self, damage):
        if self.death_time != 0:
            return
        self.__hp -= damage

        if self.player:
            dx = self.entity_hitbox.centerx - self.player.player_hitbox.centerx
            self.direction.x = 1 if dx > 0 else -1

        if self.__hp <= 0:
            self.die()
    
    def die(self):
        self.death_time = pygame.time.get_ticks()
        wraith_hit.play()
        mask = pygame.mask.from_surface(self.image)
        surf = mask.to_surface(setcolor=(255, 100, 0), unsetcolor=(0, 0, 0, 0))
        surf.set_colorkey((0, 0, 0))
        self.image = surf
        self.direction = pygame.math.Vector2(0, 0)
        self.winding_up = False
        self.attacking = False

    def move(self, dt=0):
        if self.winding_up:
            # Face player while telegraphing claw attack
            dx = self.player.player_hitbox.centerx - self.rect.centerx
            self.facing_right = dx < 0
            return

        self.rect.x += self.direction.x * self.speed * dt

        if self.rect.centerx < self.left_bound:
            self.rect.centerx = self.left_bound
            self.direction.x = 1
        elif self.rect.centerx > self.right_bound:
            self.rect.centerx = self.right_bound
            self.direction.x = -1

        self.facing_right = self.direction.x < 0
    
    def can_attack(self):
        px, py = self.player.player_hitbox.center
        wx, wy = self.rect.center
        if abs(px - wx) > WINDOW_WIDTH // 2 + 24 or abs(py - wy) > WINDOW_HEIGHT // 2 + 24:
            return False

        if self.range_rect:
            if not self.range_rect.colliderect(self.player.player_hitbox):
                return False
        else:
            dist = pygame.Vector2(wx, wy).distance_to((px, py))
            if dist > TILE_SIZE * 10:
                return False
        
        now = pygame.time.get_ticks()
        if now - self.last_attack_time > self.attack_cd:
            self.last_attack_time = now
            return True
        return False

    def shoot(self):
        wraith_attack.play()
        projectile = FireBall(self.rect.center, self.player.player_hitbox.center, self.projectiles, self.player, self.collision_sprites)
        self.projectiles.add(projectile)

        self.state = 'attack'
        self.frame_index = 0

    def update_animation(self, dt):
        frames = self.animations[self.state]
        self.frame_index += self.animation_speed * dt

        if self.frame_index >= len(frames):
            self.frame_index = 0
            if self.state == 'attack':
                self.state = 'fly'

        self.image = frames[int(self.frame_index)]
        if not self.facing_right:
            self.image = pygame.transform.flip(self.image, True, False)

    def draw(self, surface, offset):
        if self.death_time != 0 or not self.winding_up:
            return
        progress = min(1.0, max(0.0, self.windup_timer / self.windup_duration))
        # Wraith sprites face left when facing_right=True; place glint on claws facing player
        px = self.player.player_hitbox.centerx
        claw_dir = 1 if px >= self.rect.centerx else -1
        gx = self.rect.centerx + claw_dir * 11
        gy = self.rect.centery + 5
        draw_windup_glint(surface, (gx + offset.x, gy + offset.y), progress, color=(255, 255, 255), max_radius=7)

    def update(self, dt):
        now = pygame.time.get_ticks()

        if self.death_time == 0:
            self.entity_hitbox.center = self.rect.center
            self.move(dt)
            if self.winding_up:
                self.windup_timer += dt
                if self.windup_timer >= self.windup_duration:
                    self.winding_up = False
                    self.windup_timer = 0.0
                    self.shoot()
            elif self.can_attack():
                self.winding_up = True
                self.windup_timer = 0.0
            self.update_animation(dt)
        elif now - self.death_time >= self.death_duration:
            self.kill()


class FireBall(pygame.sprite.Sprite):
    def __init__(self, pos, target_pos, groups, player, collision_sprites):
        super().__init__(groups)
        self.player = player
        self.collision_sprites = collision_sprites

        # Base image
        base_image = load_image_cached(resource_path('Assets', 'Enemy', 'Wraith', 'projectile', '0.png'))
        self.original_image = base_image

        # Direction setup
        self.pos = pygame.Vector2(pos)
        direction_vector = pygame.Vector2(target_pos) - self.pos
        self.direction = direction_vector.normalize() if direction_vector.length() > 0 else pygame.Vector2(1, 0)

        # Rotate the image to face direction where playa is
        angle = math.degrees(math.atan2(-self.direction.y, self.direction.x)) + 180
        self.image = pygame.transform.rotate(self.original_image, angle)
        self.rect = self.image.get_rect(center=pos)

        self.mask = pygame.mask.from_surface(self.image)

        self.speed = 200
        self.range = 800
        self.start_pos = self.pos.copy()
        self.damage = 1

    def update(self, dt):
        move = self.direction * self.speed * dt
        self.pos += move
        self.rect.center = self.pos

        # Range check
        if self.start_pos.distance_to(self.pos) > self.range:
            FireBlast(self.rect.center, self.groups())
            self.kill()
            return

        # Hit player
        if pygame.sprite.collide_mask(self, self.player):
            self.player.take_damage(self.damage)
            FireBlast(self.rect.center, self.groups())
            self.kill()
            return

        # Hit ground
        for sprite in self.collision_sprites:
            if self.rect.colliderect(sprite.rect):
                FireBlast(self.rect.center, self.groups())
                self.kill()
                return