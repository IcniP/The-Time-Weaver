import math
import pygame

from bossbase import BossBase
from effects import StompDust, bookie_die, bookie_hit, bookie_stomp, teleport
from entity import Entity, resolve_tile_collisions
from settings import TILE_SIZE, load_animation_frames, resource_path


class Cervus(pygame.sprite.Sprite):
    PHASE1_HP = 12
    PHASE2_HP = 30

    def __init__(self, pos, groups, player, collision_sprites=None, arena_center_x=800, floor_y=992):
        super().__init__(groups)
        self.phase = 1
        self.defeated = False
        self.sprite_groups = groups
        self.player = player
        self.collision_sprites = collision_sprites
        self.arena_center_x = arena_center_x
        self.floor_y = floor_y
        self.image = None
        self.rect = None

        self.current_phase = CervusPhase1(pos, groups, player, collision_sprites, max_hp=self.PHASE1_HP)

    def move(self, dt=0):
        pass

    def update(self, dt):
        if self.defeated:
            return
        if self.phase == 1:
            if self.current_phase.hp <= 0:
                self.next_phase()
        elif self.phase == 2:
            # Phase 2 sprites (main_body, left_hand, right_hand) are updated by all_sprites
            if self.current_phase.main_body.hp <= 0:
                self.next_phase()

    def next_phase(self):
        if hasattr(self.current_phase, 'kill'):
            self.current_phase.kill()

        if self.phase == 1:
            self.phase = 2
            self.current_phase = CervusPhase2(
                arena_center_x=self.arena_center_x,
                floor_y=self.floor_y,
                groups=self.sprite_groups,
                player=self.player,
                max_hp=self.PHASE2_HP,
            )
            self.rect = self.current_phase.main_body.rect
        elif self.phase == 2:
            self.phase = 3
            self.defeated = True
            bookie_die.play()
            print("Cervus has been defeated!")
            self.kill()

    def __getattr__(self, attr):
        return getattr(self.current_phase, attr)


class CervusPhase1(BossBase):
    # Inside 128x128 canvas, visible deer hooves sit at y=81
    HOOF_OFFSET_Y = 81

    def __init__(self, pos, groups, player, collision_sprites, max_hp=12):
        animation_paths = {
            'Deeridle': ['cervus', 'deer', 'idle'],
            'Deerwalk': ['cervus', 'deer', 'walk'],
            'Deerstomp': ['cervus', 'deer', 'stomp'],
            'Deerdash': ['cervus', 'deer', 'dash'],
        }
        super().__init__(pos, groups, player, 'CervusPhase1', animation_paths)
        self.collision_sprites = collision_sprites or pygame.sprite.Group()
        self.max_hp = max_hp
        self.hp = max_hp
        self.draw_layer = 0

        # Physics
        self.speed = 95
        self.lurch_speed = 420
        self.gravity = 1800
        self.direction = pygame.Vector2(0, 0)

        # Hitboxes
        self.deer_hitbox = pygame.Rect(0, 0, 36, 40)
        self.deer_hitbox.midbottom = pos
        self.entity_hitbox = self.deer_hitbox.inflate(16, 4)
        self._sync_rects()

        # AI state machine: approach -> windup -> lurch -> recover
        self.ai_state = 'approach'
        self.state_timer = 0.0
        self.attack_cooldown = 0.8
        self.engage_distance = 135
        self.min_spacing = 85
        self.windup_duration = 0.65
        self.lurch_duration = 0.45
        self.lurch_max_distance = 240
        self.lurch_progress = 0.0
        self.lurch_dir = 1
        self.lurch_hit_player = False
        self.recover_duration = 0.75
        self.animation_speed = 6

    def _sync_rects(self):
        self.rect.centerx = self.deer_hitbox.centerx
        self.rect.top = self.deer_hitbox.bottom - self.HOOF_OFFSET_Y
        self.entity_hitbox.center = self.deer_hitbox.center

    def move(self, dt=0):
        px = self.player.player_hitbox.centerx
        ex = self.deer_hitbox.centerx
        dx = px - ex
        dist_x = abs(dx)

        if self.attack_cooldown > 0:
            self.attack_cooldown = max(0.0, self.attack_cooldown - dt)

        if self.ai_state == 'approach':
            self.facing_right = dx >= 0
            if dist_x > self.engage_distance:
                self.direction.x = 1 if dx > 0 else -1
                self.status = 'Deerwalk'
            else:
                # Stop at engagement distance instead of sticking to the player
                self.direction.x = 0
                self.status = 'Deeridle'
                if self.attack_cooldown <= 0:
                    self.ai_state = 'windup'
                    self.state_timer = 0.0
                    self.lurch_dir = 1 if dx >= 0 else -1
                    self.facing_right = self.lurch_dir > 0
                    self.play_animation('Deerstomp')
                    self.animation_speed = 10

        elif self.ai_state == 'windup':
            self.direction.x = 0
            self.lurch_dir = 1 if dx >= 0 else -1
            self.facing_right = self.lurch_dir > 0
            self.state_timer += dt
            if self.state_timer >= self.windup_duration:
                self.ai_state = 'lurch'
                self.state_timer = 0.0
                self.lurch_progress = 0.0
                self.lurch_hit_player = False
                self.play_animation('Deerdash')
                self.animation_speed = 14

        elif self.ai_state == 'lurch':
            self.facing_right = self.lurch_dir > 0
            self.direction.x = 0
            self.state_timer += dt
            step_x = self.lurch_dir * self.lurch_speed * dt
            prev_x = self.deer_hitbox.x
            self.deer_hitbox.x += step_x
            hit_wall = self.collision('horizontal', move_x=self.lurch_dir)
            self.lurch_progress += abs(self.deer_hitbox.x - prev_x)
            self._sync_rects()

            if not self.lurch_hit_player and self.deer_hitbox.colliderect(self.player.player_hitbox):
                if not self.player.invincible:
                    self.player.take_damage(1)
                    self.lurch_hit_player = True

            if hit_wall or self.state_timer >= self.lurch_duration or self.lurch_progress >= self.lurch_max_distance:
                self.ai_state = 'recover'
                self.state_timer = 0.0
                self.play_animation('Deeridle')
                self.animation_speed = 6

        elif self.ai_state == 'recover':
            self.direction.x = 0
            self.state_timer += dt
            if self.state_timer >= self.recover_duration:
                self.ai_state = 'approach'
                self.attack_cooldown = 0.6

    def add_gravity(self, dt):
        self.direction.y += self.gravity * dt
        self.deer_hitbox.y += self.direction.y * dt
        self.collision('vertical')

        if self.ai_state == 'approach' and self.direction.x != 0:
            self.deer_hitbox.x += self.direction.x * self.speed * dt
            self.collision('horizontal', move_x=self.direction.x)

        self._sync_rects()

    def collision(self, direction, move_x=None):
        collided, _ = resolve_tile_collisions(
            self.deer_hitbox, self.collision_sprites, self.direction, direction, move_x=move_x
        )
        self._sync_rects()
        return collided

    def animate_deer(self, dt):
        frames = self.animations[self.status]
        self.frame_index += self.animation_speed * dt
        if self.frame_index >= len(frames):
            if self.ai_state in ('windup', 'lurch'):
                self.frame_index = len(frames) - 1
            else:
                self.frame_index = 0

        idx = int(self.frame_index)
        visual_key = (self.status, idx, self.facing_right)
        if visual_key != self._last_visual_key:
            self._last_visual_key = visual_key
            img = frames[idx]
            self.image = img if self.facing_right else pygame.transform.flip(img, True, False)
            self.mask = pygame.mask.from_surface(self.image)

    def take_damage(self, amount):
        self.hp = max(0, self.hp - amount)
        bookie_hit.play()

    def update(self, dt):
        self.move(dt)
        self.add_gravity(dt)
        self.animate_deer(dt)


class CervusPhase2:
    def __init__(self, arena_center_x, floor_y, groups, player, max_hp=30):
        self.hp = max_hp
        self.max_hp = max_hp
        self.player = player
        self.sprite_groups = groups
        self.arena_center_x = arena_center_x
        self.floor_y = floor_y

        animation_paths = {
            'Idle2': ['cervus', '1st'],
            'Hand': ['cervus', 'hand', 'idle'],
            'Handattack1': ['cervus', 'hand', 'a1'],
        }

        self.animations = {
            k: load_animation_frames(resource_path('Assets', 'Enemy', *v))
            for k, v in animation_paths.items()
        }

        self.main_body = MainBody(
            arena_center_x=arena_center_x,
            floor_y=floor_y,
            groups=groups,
            player=player,
            frames=self.animations['Idle2'],
            max_hp=max_hp,
        )
        self.left_hand = Hand(
            arena_center_x=arena_center_x,
            floor_y=floor_y,
            groups=groups,
            player=player,
            is_left=True,
            anchor=self.main_body,
            animations=self.animations,
        )
        self.right_hand = Hand(
            arena_center_x=arena_center_x,
            floor_y=floor_y,
            groups=groups,
            player=player,
            is_left=False,
            anchor=self.main_body,
            animations=self.animations,
        )

    def kill(self):
        self.main_body.kill()
        self.left_hand.kill()
        self.right_hand.kill()


class MainBody(Entity):
    # Inside 640x640 canvas, visible torso bottom sits at y=502
    TORSO_BOTTOM_Y = 502

    def __init__(self, arena_center_x, floor_y, groups, player, frames, max_hp=30):
        super().__init__(groups)
        self.frames = frames
        self.frame_index = 0.0
        self.animation_speed = 4
        self.image = self.frames[0]
        self.rect = self.image.get_rect(centerx=arena_center_x, top=floor_y - self.TORSO_BOTTOM_Y)
        self.draw_layer = -1  # Render behind player and hands

        # Central arena hitbox at player height; touching MainBody deals NO contact damage
        self.entity_hitbox = pygame.Rect(0, 0, 140, 130)
        self.entity_hitbox.midbottom = (arena_center_x, floor_y)

        self.player = player
        self.max_hp = max_hp
        self.hp = max_hp
        self.death_time = 0
        self.last_hit_time = 0
        self.hit_cooldown = 150

        # Proximity timed explosion attack (punishes camping close to MainBody)
        self.explosion_origin = pygame.Vector2(arena_center_x, floor_y - 68)
        self.close_range_radius = 135
        self.explosion_radius = 190
        self.close_stay_threshold = 2.5
        self.charge_duration = 1.6
        self.blast_visual_duration = 0.35
        self.explosion_cooldown_duration = 4.0

        self.close_timer = 0.0
        self.explosion_state = 'idle'  # 'idle' | 'charging' | 'exploding'
        self.explosion_timer = 0.0
        self.explosion_cooldown = 0.0
        self.explosion_hit_applied = False

        # Pre-allocated SRCALPHA surface for the visual ring/blast (no per-frame alloc)
        diam = self.explosion_radius * 2 + 8
        self._fx_surface = pygame.Surface((diam, diam), pygame.SRCALPHA)
        self._fx_center = (diam // 2, diam // 2)

    def import_assets(self):
        pass

    def move(self, dt=0):
        pass

    def _player_distance_to_origin(self):
        pbox = self.player.player_hitbox
        cx = max(pbox.left, min(self.explosion_origin.x, pbox.right))
        cy = max(pbox.top, min(self.explosion_origin.y, pbox.bottom))
        return pygame.Vector2(cx, cy).distance_to(self.explosion_origin)

    def _update_proximity_explosion(self, dt):
        if self.explosion_cooldown > 0:
            self.explosion_cooldown = max(0.0, self.explosion_cooldown - dt)

        dist = self._player_distance_to_origin()

        if self.explosion_state == 'idle':
            if dist <= self.close_range_radius and self.explosion_cooldown <= 0:
                self.close_timer += dt
                if self.close_timer >= self.close_stay_threshold:
                    self.explosion_state = 'charging'
                    self.explosion_timer = 0.0
                    self.close_timer = 0.0
                    self.explosion_hit_applied = False
                    teleport.play()
            else:
                self.close_timer = max(0.0, self.close_timer - dt * 1.5)

        elif self.explosion_state == 'charging':
            self.explosion_timer += dt
            if self.explosion_timer >= self.charge_duration:
                self.explosion_state = 'exploding'
                self.explosion_timer = 0.0
                bookie_stomp.play()
                if self.player.game:
                    self.player.game.shake_timer = 0.35
                    self.player.game.shake_duration = 0.35

                if not self.explosion_hit_applied and dist <= self.explosion_radius:
                    if not self.player.invincible:
                        self.player.take_damage(1)
                    self.explosion_hit_applied = True

        elif self.explosion_state == 'exploding':
            self.explosion_timer += dt
            if self.explosion_timer >= self.blast_visual_duration:
                self.explosion_state = 'idle'
                self.explosion_timer = 0.0
                self.explosion_cooldown = self.explosion_cooldown_duration

    def take_damage(self, damage):
        now = pygame.time.get_ticks()
        if now - self.last_hit_time >= self.hit_cooldown:
            self.hp = max(0, self.hp - damage)
            self.last_hit_time = now
            bookie_hit.play()

    def update(self, dt):
        self.frame_index = (self.frame_index + self.animation_speed * dt) % len(self.frames)
        self.image = self.frames[int(self.frame_index)]
        self._update_proximity_explosion(dt)

    def draw(self, surface, offset):
        if self.explosion_state == 'idle':
            return

        self._fx_surface.fill((0, 0, 0, 0))
        cx, cy = self._fx_center

        if self.explosion_state == 'charging':
            progress = max(0.0, min(1.0, self.explosion_timer / self.charge_duration))
            # Outer blast danger zone fill (shows exact area player must escape)
            fill_alpha = int(35 + 65 * progress)
            pygame.draw.circle(self._fx_surface, (220, 30, 30, fill_alpha), (cx, cy), self.explosion_radius)

            # Expanding inner timer ring reaching the outer boundary at detonation
            inner_r = max(4, int(self.explosion_radius * progress))
            pygame.draw.circle(self._fx_surface, (255, 120, 40, 140), (cx, cy), inner_r, 3)

            # Pulsing outer warning ring (flashes faster near detonation)
            pulse = 0.5 + 0.5 * math.sin(self.explosion_timer * (10 + 18 * progress))
            ring_color = (255, int(60 + 160 * pulse), 40, 230)
            ring_width = 3 if progress < 0.75 else 5
            pygame.draw.circle(self._fx_surface, ring_color, (cx, cy), self.explosion_radius, ring_width)

            # Glowing core on MainBody chest
            core_r = int(10 + 14 * progress)
            pygame.draw.circle(self._fx_surface, (255, 220, 160, 210), (cx, cy), core_r)

        elif self.explosion_state == 'exploding':
            progress = max(0.0, min(1.0, self.explosion_timer / self.blast_visual_duration))
            fade = 1.0 - progress
            # Bright blast flash fading out across the exact explosion radius
            pygame.draw.circle(
                self._fx_surface,
                (255, int(180 * fade + 40), int(80 * fade), int(210 * fade)),
                (cx, cy),
                self.explosion_radius,
            )
            shock_r = max(4, int(self.explosion_radius * (0.65 + 0.35 * progress)))
            pygame.draw.circle(
                self._fx_surface,
                (255, 255, 220, int(255 * fade)),
                (cx, cy),
                shock_r,
                max(1, int(8 * fade)),
            )

        draw_pos = (
            int(self.explosion_origin.x + offset.x - cx),
            int(self.explosion_origin.y + offset.y - cy),
        )
        surface.blit(self._fx_surface, draw_pos)


class Hand(pygame.sprite.Sprite):
    def __init__(self, arena_center_x, floor_y, groups, player, is_left, anchor, animations):
        super().__init__(groups)
        self.sprite_groups = groups
        self.animations = animations
        self.player = player
        self.is_left = is_left
        self.anchor = anchor
        self.arena_center_x = arena_center_x
        self.floor_y = floor_y
        self.draw_layer = 2

        # Inactive resting corner right next to MainBody's shoulder/corner
        corner_offset_x = -165 if is_left else 165
        self.rest_pos = pygame.Vector2(arena_center_x + corner_offset_x, floor_y - 145)

        self.anim_frames = animations['Hand']
        self.frame_index = 0.0
        self.image = self.anim_frames[0]
        self.pos = self.rest_pos.copy()
        self.rect = self.image.get_rect(center=(int(self.pos.x), int(self.pos.y)))

        # State machine: idle -> follow -> windup -> stomp -> recover
        self.state = 'idle'
        self.bob_timer = 0.0 if is_left else math.pi
        self.follow_timer = 0.0
        self.state_timer = 0.0
        self.attack_interval = 1.5
        self.windup_duration = 0.55
        self.stomp_hold_duration = 0.35
        self.recover_duration = 0.5
        self.stomp_speed = 920
        self.stomp_x = self.pos.x
        self.stomp_impacted = False
        self.damage_applied = False

        # Arena side boundaries so each hand stays strictly on its side
        self.min_x = 64 if is_left else arena_center_x + 24
        self.max_x = arena_center_x - 24 if is_left else (arena_center_x * 2) - 64

    def _is_player_on_my_side(self):
        px = self.player.player_hitbox.centerx
        return (px < self.arena_center_x) if self.is_left else (px >= self.arena_center_x)

    def _stomp_hitbox(self):
        # Bookie stomp is 2 tiles per side; hand stomp adds 1 extra tile per side (3 left + 1 center + 3 right = 7 tiles)
        aoe_width = TILE_SIZE * 7
        box = pygame.Rect(0, 0, aoe_width, TILE_SIZE)
        box.midbottom = (int(self.pos.x), self.floor_y)
        return box

    def update(self, dt):
        self.bob_timer += dt * 3.0
        on_my_side = self._is_player_on_my_side()

        if self.state == 'idle':
            # Stay at the corner of MainBody with subtle hover bob
            target = pygame.Vector2(self.rest_pos.x, self.rest_pos.y + math.sin(self.bob_timer) * 6)
            self.pos = self.pos.lerp(target, min(1.0, 5.0 * dt))
            self.anim_frames = self.animations['Hand']
            self.frame_index = (self.frame_index + 4 * dt) % len(self.anim_frames)
            self.follow_timer = 0.0

            if on_my_side:
                self.state = 'follow'
                self.follow_timer = 0.0

        elif self.state == 'follow':
            if not on_my_side:
                self.state = 'idle'
                self.follow_timer = 0.0
            else:
                target_x = max(self.min_x, min(self.max_x, self.player.player_hitbox.centerx))
                target_y = self.floor_y - 110 + math.sin(self.bob_timer) * 5
                target = pygame.Vector2(target_x, target_y)
                self.pos = self.pos.lerp(target, min(1.0, 6.0 * dt))
                self.anim_frames = self.animations['Hand']
                self.frame_index = (self.frame_index + 5 * dt) % len(self.anim_frames)

                self.follow_timer += dt
                if self.follow_timer >= self.attack_interval and abs(self.pos.x - target_x) <= 75:
                    self.state = 'windup'
                    self.state_timer = 0.0
                    self.stomp_x = target_x
                    self.stomp_impacted = False
                    self.damage_applied = False
                    self.anim_frames = self.animations['Handattack1']
                    self.frame_index = 0.0

        elif self.state == 'windup':
            # Raise hand up clearly before slamming down
            self.state_timer += dt
            windup_target = pygame.Vector2(self.stomp_x, self.floor_y - 150)
            self.pos = self.pos.lerp(windup_target, min(1.0, 9.0 * dt))
            self.anim_frames = self.animations['Handattack1']
            # Hold wind-up frames 0..1
            self.frame_index = min(1.0, (self.state_timer / self.windup_duration) * 1.5)

            if self.state_timer >= self.windup_duration:
                self.state = 'stomp'
                self.state_timer = 0.0
                self.frame_index = 2.0

        elif self.state == 'stomp':
            self.anim_frames = self.animations['Handattack1']
            impact_y = self.floor_y - 26
            if not self.stomp_impacted:
                self.pos.x = self.stomp_x
                self.pos.y = min(impact_y, self.pos.y + self.stomp_speed * dt)
                self.frame_index = 2.0
                if self.pos.y >= impact_y:
                    self.stomp_impacted = True
                    self.state_timer = 0.0
                    self.frame_index = 3.0
                    bookie_stomp.play()
                    cx = int(self.pos.x)
                    StompDust((cx - TILE_SIZE * 2, self.floor_y), self.sprite_groups)
                    StompDust((cx, self.floor_y), self.sprite_groups)
                    StompDust((cx + TILE_SIZE * 2, self.floor_y), self.sprite_groups)
                    if self.player.game:
                        self.player.game.shake_timer = 0.2
                        self.player.game.shake_duration = 0.2
            else:
                self.state_timer += dt
                # Play impact frames 3..5 while holding on the ground
                progress = self.state_timer / self.stomp_hold_duration
                self.frame_index = min(5.0, 3.0 + progress * 2.5)

                if not self.damage_applied and self.state_timer <= 0.15:
                    if self._stomp_hitbox().colliderect(self.player.player_hitbox) and not self.player.invincible:
                        self.player.take_damage(1)
                        self.damage_applied = True

                if self.state_timer >= self.stomp_hold_duration:
                    self.state = 'recover'
                    self.state_timer = 0.0
                    self.frame_index = 6.0

        elif self.state == 'recover':
            self.state_timer += dt
            self.anim_frames = self.animations['Handattack1']
            lift_target = pygame.Vector2(
                self.pos.x if on_my_side else self.rest_pos.x,
                self.floor_y - 125 if on_my_side else self.rest_pos.y,
            )
            self.pos = self.pos.lerp(lift_target, min(1.0, 6.0 * dt))
            self.frame_index = min(7.0, 6.0 + (self.state_timer / self.recover_duration) * 1.5)

            if self.state_timer >= self.recover_duration:
                self.state = 'follow' if on_my_side else 'idle'
                self.follow_timer = 0.0
                self.anim_frames = self.animations['Hand']
                self.frame_index = 0.0

        self.image = self.anim_frames[int(self.frame_index)]
        self.rect.center = (int(self.pos.x), int(self.pos.y))
