import random
from os.path import join
import pygame

from effects import draw_windup_glint, skelly_die, skelly_hit
from entity import Entity, KnifeDrop, PotionDrop, resolve_tile_collisions
from settings import TILE_SIZE, load_animation_frames, resource_path

# ========================= Humanoid Class =========================
class Humanoid(Entity):
    def __init__(self, type, pos, groups, collision_sprites):
        super().__init__(groups)
        self.sprite_groups = groups
        self.type = type
        self.animations = {k: [] for k in ['Idle', 'Move', 'Attack']}
        self.import_assets()
        self.frame_index = 0
        self.animation_speed = 6
        self.state = 'idle'

        self.image = self.animations[self.get_animation_key()][self.frame_index]
        self.rect = self.image.get_rect(midbottom=pos)
        self.collision_sprites = collision_sprites

        # Movement
        self.direction = pygame.math.Vector2(-1, 0)
        self.spear_direction = pygame.math.Vector2(0, 0) #agar spear nggk ngikut jalan kalau directionny berubah2
        self.speed = 60
        self.gravity = 3000
        self.facing_right = False
        self.left_bound = None
        self.right_bound = None
        self.knockback_timer = 0
        self.knockback_duration = 200

        # Wandering
        self.wandering = self.type in ['Sword', 'Axe']
        self.wander_timer = 0
        self.wander_duration = 2000
        self.idle_duration = 1000
        self.wander_lap = pygame.time.get_ticks()
        self.zone = None

        # Combat
        #attack delay before executing it
        self.attack_windup = 450  # milliseconds before sword/axe executes
        self.spear_windup = 650  # milliseconds before spear thrust executes
        self.attack_started_time = 0
        self.attack_ready = False  # set True when wind-up is active
        self.damage_applied = False
        
        #sword n axe
        self.attacking = False
        self.attack_cd = 1500
        self.last_attack_time = -self.attack_cd
        self.entity_hitbox = pygame.Rect(0, 0, 16, 32)

        #spear
        self.thrusting = False
        self.thrusting_distance = TILE_SIZE * 5
        self.thrust_speed = 300
        self.thrust_direction = 0
        self.thrust_progress = 0
        self.thrust_cd = 2000
        self.last_thrust_time = -self.thrust_cd

        # Health
        self.__hp = {'Sword': 2, 'Spear': 3, 'Axe': 4}.get(self.type, 1)
        self.death_time = 0
        self.death_duration = 400

#-----------------------------------------------Importing thingy-----------------------------------------------
    def import_assets(self):
        base_path = resource_path('Assets', 'Enemy', 'Skelly', self.type)
        for action in self.animations:
            full_path = join(base_path, action)
            self.animations[action] = self.import_folder(full_path)

    def import_folder(self, path):
        return load_animation_frames(path)

#-----------------------------------------------status thingy-----------------------------------------------
    def take_damage(self, damage):
        if self.death_time != 0:
            return
        self.__hp -= damage
        skelly_hit.play()

        if hasattr(self, 'player_ref'):
            dx = self.entity_hitbox.centerx - self.player_ref.player_hitbox.centerx
            knockback_speed = 100
            knockback_upward = -360

            self.direction.x = 1 if dx > 0 else -1
            self.direction.x *= knockback_speed / self.speed
            self.direction.y = knockback_upward

            self.knockback_timer = pygame.time.get_ticks()

        if self.__hp <= 0:
            skelly_die.play()
            self.die()

    def die(self, instant = False):
        if instant:
            self.kill()
            return

        self.death_time = pygame.time.get_ticks()
        mask = pygame.mask.from_surface(self.image)
        surf = mask.to_surface(setcolor=(255, 100, 0), unsetcolor=(0, 0, 0, 0))
        surf.set_colorkey((0, 0, 0))
        self.image = surf
        self.direction = pygame.math.Vector2(0, 0)
        self.attacking = False

        if random.randint(1, 100) <= 40:
            if random.randint(1, 100) <= 50:
                KnifeDrop(self.rect.center, self.sprite_groups, self.player_ref)
            else:
                PotionDrop(self.rect.center, self.sprite_groups, self.player_ref)

#-----------------------------------------------movement thingy-----------------------------------------------
    def move(self, dt=0):
        now = pygame.time.get_ticks()

        if not self.wandering or self.type == 'Spear':
            self.direction.x = 0
            return

        if self.state == 'idle':
            self.direction.x = 0
            if now - self.wander_lap >= self.idle_duration:
                self.state = 'move'
                self.direction.x = 1 if self.facing_right else -1
                self.wander_lap = now
        elif self.state == 'move':
            if now - self.wander_lap >= self.wander_duration:
                self.state = 'idle'
                self.wander_lap = now
                self.facing_right = not self.facing_right
            self.direction.x = 1 if self.facing_right else -1

        if self.left_bound is not None and self.right_bound is not None:
            cx = self.entity_hitbox.centerx
            if cx <= self.left_bound:
                self.facing_right = True
                self.state = 'move'
                self.direction.x = 1
                self.wander_lap = now
            elif cx >= self.right_bound:
                self.facing_right = False
                self.state = 'move'
                self.direction.x = -1
                self.wander_lap = now

        self.direction.x = max(-1, min(1, self.direction.x))

    def patrol_bounds(self, rect):
            if rect:
                self.left_bound = rect.left
                self.right_bound = rect.right
                self.zone = rect
    
    def _melee_behavior(self, detect_top_offset, detect_height):
        if not hasattr(self, 'player_ref'):
            self.move()
            return

        current_time = pygame.time.get_ticks()

        # Never slide or walk while executing an attack swing
        if self.attacking:
            self.direction.x = 0
            return

        # Commit to wind-up even if the player moves away from range
        if self.attack_ready:
            self.direction.x = 0
            self.state = 'idle'
            if current_time - self.attack_started_time >= self.attack_windup:
                self.attacking = True
                self.attack_ready = False
                self.damage_applied = False
                self.state = 'attack'
                self.frame_index = 0
                self.last_attack_time = current_time
            return

        player = self.player_ref
        px, py = player.player_hitbox.center
        ex, ey = self.entity_hitbox.center
        dx = px - ex
        distance_x = abs(dx)
        dy = abs(py - ey)

        # Engage if player is inside patrol zone, or nearby if this enemy has no zone / player is right beside it
        in_zone = (self.zone is not None and self.zone.colliderect(player.player_hitbox))
        nearby_fallback = (distance_x <= TILE_SIZE * 4 and dy <= detect_height) if self.zone is None else (
            distance_x <= TILE_SIZE * 1.75 and dy <= detect_height
        )

        if not in_zone and not nearby_fallback:
            self.move()
            return

        self.facing_right = dx >= 0
        attack_reach = TILE_SIZE + 8  # ~40px reach matching 32px slash + half hitboxes
        vertical_ok = (ey - detect_top_offset) <= py <= (ey - detect_top_offset + detect_height) or dy <= TILE_SIZE

        if distance_x <= attack_reach and vertical_ok:
            self.direction.x = 0
            self.state = 'idle'
            if current_time - self.last_attack_time >= self.attack_cd:
                self.attack_started_time = current_time
                self.attack_ready = True
                self.frame_index = 0
        elif distance_x <= TILE_SIZE * 4 and vertical_ok:
            # Approach player while staying inside patrol bounds if present
            move_dir = 1 if dx > 0 else -1
            if self.left_bound is not None and move_dir < 0 and ex <= self.left_bound:
                self.direction.x = 0
                self.state = 'idle'
            elif self.right_bound is not None and move_dir > 0 and ex >= self.right_bound:
                self.direction.x = 0
                self.state = 'idle'
            else:
                self.direction.x = move_dir
                self.state = 'move'
        else:
            self.move()

    def sword_behavior(self):
        self._melee_behavior(detect_top_offset=16, detect_height=32)

    def axe_behavior(self):
        self._melee_behavior(detect_top_offset=48, detect_height=64)

    def spear_behavior(self, dt):
        if not hasattr(self, 'player_ref'):
            return
        
        if pygame.time.get_ticks() - self.knockback_timer < self.knockback_duration:
            return

        player = self.player_ref
        px, py = player.player_hitbox.center
        ex, ey = self.entity_hitbox.center
        dx = px - ex
        dy = abs(py - ey)
        distance_x = abs(dx)
        now = pygame.time.get_ticks()

        in_range = distance_x <= TILE_SIZE * 5 and dy < TILE_SIZE

        # Always face the player while in range
        if in_range:
            self.facing_right = dx > 0

        # --- Thrusting logic ---
        if self.thrusting:
            move = self.thrust_direction * self.thrust_speed * dt
            prev_x = self.entity_hitbox.x
            self.entity_hitbox.x += move
            hit_wall = self.collision('horizontal', move_x=self.thrust_direction)
            self.thrust_progress += abs(self.entity_hitbox.x - prev_x)
            self.rect.center = self.entity_hitbox.center

            # Thrust hitbox
            thrust_hitbox = pygame.Rect(0, 0, TILE_SIZE, TILE_SIZE)
            if self.facing_right:
                thrust_hitbox.midleft = self.entity_hitbox.midright
            else:
                thrust_hitbox.midright = self.entity_hitbox.midleft

            if thrust_hitbox.colliderect(player.player_hitbox) and not player.invincible:
                player.take_damage(1)

            if hit_wall or self.thrust_progress >= self.thrusting_distance:
                self.thrusting = False
                self.state = 'idle'
                self.frame_index = 0
            return

        # --- Windup logic (start only once when player first enters range) ---
        if in_range and not self.attack_ready and now - self.last_thrust_time >= self.thrust_cd:
            self.attack_ready = True
            self.attack_started_time = now
            self.state = 'idle'
            self.frame_index = 0

        # --- Do the thrust after windup passed (even if player left range) ---
        if self.attack_ready and now - self.attack_started_time >= self.spear_windup:
            self.thrusting = True
            self.thrust_progress = 0
            self.thrust_direction = 1 if dx >= 0 else -1
            self.facing_right = self.thrust_direction > 0
            self.state = 'attack'
            self.frame_index = 0
            self.last_thrust_time = now
            self.attack_ready = False  # reset windup flag

#-----------------------------------------------Attack---------------------------------
    def attack_hitbox(self):
        hitbox = self.entity_hitbox.copy()
        if self.type == 'Sword':
            # Horizontal slash starting from center so hugging the skelly still connects
            hitbox.width = TILE_SIZE + 8
            if self.facing_right:
                hitbox.left = self.entity_hitbox.centerx
            else:
                hitbox.right = self.entity_hitbox.centerx

        elif self.type == 'Axe':
            # Bigger hitbox: wide and tall arc starting from center
            hitbox.width = TILE_SIZE + 8
            hitbox.height = TILE_SIZE * 2
            hitbox.top = self.entity_hitbox.top - TILE_SIZE  # reach 1 tile above
            if self.facing_right:
                hitbox.left = self.entity_hitbox.centerx
            else:
                hitbox.right = self.entity_hitbox.centerx

        return hitbox

#-----------------------------------------------Physics thingy-----------------------------------------------
    def add_gravity(self, dt):
        self.direction.y += self.gravity * dt
        self.entity_hitbox.y += self.direction.y * dt
        self.collision('vertical')

        if not (self.type == 'Spear' and self.thrusting):
            self.entity_hitbox.x += self.direction.x * self.speed * dt
            self.collision('horizontal')

        self.rect.center = self.entity_hitbox.center

    def collision(self, direction, move_x=None):
        collided, _ = resolve_tile_collisions(
            self.entity_hitbox, self.collision_sprites, self.direction, direction, move_x=move_x
        )
        self.rect.center = self.entity_hitbox.center
        return collided

#-----------------------------------------------Animations thingy-----------------------------------------------
    def get_animation_key(self):
        return {'idle': 'Idle', 'move': 'Move', 'attack': 'Attack'}[self.state]

    def update_state(self):
        if self.attacking or self.thrusting or self.attack_ready:
            return

        if self.type == 'Spear':
            self.state = 'idle'
        else:
            self.state = 'move' if self.direction.x != 0 else 'idle'

    def update_animation(self, dt):
        frames = self.animations[self.get_animation_key()]
        self.frame_index += (8 if 'attack' in self.state else 6) * dt

        if self.attacking and self.type != 'Spear' and self.state == 'attack' and int(self.frame_index) >= 2 and not self.damage_applied:
            hitbox = self.attack_hitbox()
            if hitbox.colliderect(self.player_ref.player_hitbox) and not self.player_ref.invincible:
                self.player_ref.take_damage(1)
            self.damage_applied = True

        if self.frame_index >= len(frames):
            self.frame_index = 0
            if self.state == 'attack':
                self.attacking = False
                self.state = 'idle'
                self.last_attack_time = pygame.time.get_ticks()

        self.image = frames[int(self.frame_index)]
        if not self.facing_right:
            self.image = pygame.transform.flip(self.image, True, False)

    def draw(self, surface, offset):
        if self.death_time != 0 or not self.attack_ready:
            return
        now = pygame.time.get_ticks()
        duration = self.spear_windup if self.type == 'Spear' else self.attack_windup
        progress = min(1.0, max(0.0, (now - self.attack_started_time) / max(1, duration)))
        dir_sign = 1 if self.facing_right else -1
        if self.type == 'Spear':
            gx = self.entity_hitbox.centerx + dir_sign * 18
            gy = self.entity_hitbox.centery - 2
        elif self.type == 'Axe':
            gx = self.entity_hitbox.centerx + dir_sign * 14
            gy = self.entity_hitbox.centery - 12
        else:  # Sword
            gx = self.entity_hitbox.centerx + dir_sign * 14
            gy = self.entity_hitbox.centery - 6
        draw_windup_glint(surface, (gx + offset.x, gy + offset.y), progress, color=(255, 255, 255), max_radius=8)

#-----------------------------------------------Update-----------------------------------------------
    def update(self, dt):
        now = pygame.time.get_ticks()
        if self.death_time == 0:
            self.entity_hitbox.center = self.rect.center

            if now - self.knockback_timer < self.knockback_duration:                
                pass
            else:
                if self.type == 'Sword':
                    self.sword_behavior()
                elif self.type == 'Axe':
                    self.axe_behavior()
                elif self.type == 'Spear':
                    self.spear_behavior(dt)

            if self.type == 'Spear' and not self.thrusting:
                if pygame.time.get_ticks() - self.knockback_timer >= self.knockback_duration:
                    self.direction.x = 0

            self.add_gravity(dt)
            self.update_state()
            self.update_animation(dt)
        elif now - self.death_time >= self.death_duration:
            self.kill()