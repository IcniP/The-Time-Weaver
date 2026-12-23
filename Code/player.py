import math
from os.path import join
import pygame

from effects import SlashEffect, heal, hurt, swing, throw
from entity import Entity, resolve_tile_collisions
from noliictu import Noliictu
from settings import load_animation_frames, load_image_cached, resource_path

class Player(Entity):
    def __init__(self, pos, groups, collision_sprites, camera_group):
        super().__init__(groups)
        self.animations = {k: [] for k in ['Idle', 'Move', 'Attack', 'Attack2', 'Jump', 'Fall', 'Dash', 'Heal']}
        self.import_assets()
        self.frame_index = 0
        self.animation_speed = 6
        self.state = 'idle'

        self.image = self.animations[self.get_animation_key()][self.frame_index]
        self.mask = pygame.mask.from_surface(self.image)
        self._last_visual_key = None
        self.draw_layer = 1
        self.rect = self.image.get_rect(midbottom=pos)
        self.collision_sprites = collision_sprites
        self.sprite_groups = groups
        self.camera_group = camera_group
        self.game = None

        # Stats
        #hp-----------
        self.max_hp = 4
        self.__hp = self.max_hp
        self.dead = False
        #stamina---------
        self.max_stamina = 4
        self.__stamina = self.max_stamina
        self.stamina_regen = 1
        self.last_stamina_use = pygame.time.get_ticks()

        self.invincible = False
        self.invincibility_duration = 1000
        self.last_hit_time = 0

        # Movement---------
        self.direction = pygame.math.Vector2(0, 0)
        self.speed = 200
        self.gravity = 1800
        self.jump_speed = -696
        self.jumping = False
        self.facing_right = True

        #dash---------
        self.can_dash = True
        self.is_dashing = False
        self.air_dash = False
        self.dash_pressed = False
        self.dash_timer = 0
        self.dash_duration = 0.3
        self.dash_speed = 300
        self.dash_cd = 1
        self.time_since_last_dash = 0
        self.attack_cd_after_dash = 500
        self.last_dash_end_time = -self.attack_cd_after_dash

        # Attack---------
        self.attacking = False
        self.attacking_two = False
        self.attack_locked = False
        self.attack_button_pressed = False
        self.max_combo = 2
        self.current_combo = 1
        self.combo_reset_time = 900
        self.last_attack_time = 0

        #throwing knife attack----------
        self.throw_hand = self.import_folder(resource_path('Assets', 'Player', 'throw', 'hand'))
        self.throw_body = self.import_folder(resource_path('Assets', 'Player', 'throw', 'base'))
        self.throw_frame_index = 0
        self.throwing = False
        self.throw_direction = pygame.Vector2(1, 0)
        self.knives = 4
        self.max_knives = 4

        #hp potions-------------
        self._potion_pressed = False
        self.potions = 2
        self.max_potions = 2

        self.player_hitbox = pygame.Rect(0, 0, 16, 32)

#-----------------------------------------------getters n setters-----------------------------------------------
    def set_hp(self, hp):
        self.__hp = max(0, min(hp, self.max_hp))
    
    def get_hp(self):
        return self.__hp

    def set_stamina(self, stamina):
        self.__stamina = max(0, min(stamina, self.max_stamina))
    
    def get_stamina(self):
        return self.__stamina
#-----------------------------------------------Importing thingy-----------------------------------------------
    def import_assets(self):
        base_path = resource_path('Assets', 'Player')
        for action in self.animations:
            full_path = join(base_path, action)
            self.animations[action] = self.import_folder(full_path)

    def import_folder(self, path):
        return load_animation_frames(path)

##-----------------------------------------------Movement-----------------------------------------------
    def jump(self, keys):
        if keys[pygame.K_SPACE] and self.on_ground() and not self.jumping:
            self.direction.y = self.jump_speed
            self.jumping = True
    
    def dash(self, keys, dt):
        self.time_since_last_dash += dt
        stamina_cost = 1

        if keys[pygame.K_LSHIFT] and not self.dash_pressed and not self.is_dashing and not self.attack_locked:
            
            if self.__stamina < stamina_cost:
                return

            if self.on_ground() or not self.air_dash:
                self.is_dashing = True
                self.dash_timer = 0
                self.frame_index = 0
                self.state = 'dash'
                self.attack_locked = True
                self.dash_pressed = True
                self.invincible = True

                self.__stamina -= stamina_cost
                self.last_stamina_use = pygame.time.get_ticks()

                if not self.on_ground():
                    self.air_dash = True  # mark dashed in air

        if not keys[pygame.K_LSHIFT]:
            self.dash_pressed = False

        # Dash movement
        if self.is_dashing:
            self.dash_timer += dt
            dash_dir = 1 if self.facing_right else -1
            self.player_hitbox.x += dash_dir * self.dash_speed * dt
            self.collision('horizontal', move_x=dash_dir)
            self.clamp_to_map_bounds()

            if self.dash_timer >= self.dash_duration:
                self.is_dashing = False
                if pygame.time.get_ticks() - self.last_hit_time > self.invincibility_duration:
                    self.invincible = False
                self.attacking = False
                self.attacking_two = False
                self.attack_locked = False
                self.last_dash_end_time = pygame.time.get_ticks()
                self.state = 'idle'

        # Reset air dash when grounded
        if self.on_ground():
            self.air_dash = False

    def move(self, dt=0):
        keys = pygame.key.get_pressed()
        mouse_pressed = pygame.mouse.get_pressed()

        self.direction.x = keys[pygame.K_d] - keys[pygame.K_a]

        if self.direction.x != 0:
            self.facing_right = self.direction.x > 0

        self.dash(keys, dt)
        self.jump(keys)
        self.attack(mouse_pressed)
        self.throw_knife(mouse_pressed)

#-----------------------------------------------attacking thingy-----------------------------------------------
    def attack(self, mouse_pressed):
        current_time = pygame.time.get_ticks()

        # Always release button latch when LMB is up so it never gets stuck during dash/throw/heal
        if not mouse_pressed[0]:
            self.attack_button_pressed = False
            return

        # Prevent attacking during dash, dash recovery, knife throw, or heal animation
        if (
            self.is_dashing
            or self.throwing
            or self.state == 'heal'
            or current_time - self.last_dash_end_time < self.attack_cd_after_dash
        ):
            return

        if current_time - self.last_attack_time > self.combo_reset_time:
            self.current_combo = 1

        if not self.attack_button_pressed:
            if self.current_combo == 1 and not self.attacking and not self.attacking_two:
                self.attack_button_pressed = True
                self.last_attack_time = current_time
                self.start_attack('attack1')
            elif self.current_combo == 2 and not self.attacking_two and not self.attacking:
                self.attack_button_pressed = True
                self.last_attack_time = current_time
                self.start_attack('attack2')

    def start_attack(self, state):
        stamina_cost = 0.5

        if self.__stamina < stamina_cost:
            return

        self.__stamina -= stamina_cost
        self.last_stamina_use = pygame.time.get_ticks()

        setattr(self, 'attacking' if state == 'attack1' else 'attacking_two', True)
        self.attack_locked = True
        self.frame_index = 0
        self.state = state
        swing.play()

        hitbox = self.attack_hitbox()
        for enemy in self.sprite_groups:
            if isinstance(enemy, Entity) and enemy is not self:
                if getattr(enemy, 'death_time', 0) != 0:
                    continue
                target_hitbox = enemy.get_hitbox()
                if target_hitbox and hitbox.colliderect(target_hitbox):
                    damage = 100 if isinstance(enemy, Noliictu) else 1
                    enemy.take_damage(damage)

                    effect_pos = target_hitbox.center
                    SlashEffect(effect_pos, self.sprite_groups)
                    
                    if self.game:
                        self.game.shake_timer = 0.2  # shake for 0.2 seconds
                        self.game.shake_duration = 0.2

    def attack_hitbox(self):
        hitbox = self.player_hitbox.copy()
        hitbox.height = 32
        hitbox.width = self.player_hitbox.width + 25
        if self.facing_right:
            hitbox.left = self.player_hitbox.left
        else:
            hitbox.right = self.player_hitbox.right
        return hitbox

    def take_damage(self, damage):
        if  self.invincible == False:
            hurt.play()
            self.__hp -= damage
            self.invincible = True
            self.last_hit_time = pygame.time.get_ticks()
            print(f"Player terkena damage! HP sekarang: {self.__hp}")
            if self.__hp <= 0:
                self.die()
                

    def die(self):
        if not self.dead:
            self.dead = True
            print("Player mati!")
            self.game.transition.start('fade')
            self.game.transition_target = 'respawn'
            self.game.transition.fade_reason = 'respawn'
            #self.kill()

#-----------------------------------------------using stuffs-----------------------------------------------
    def throw_knife(self, mouse_pressed):
         if self.knives != 0 and not self.is_dashing and self.state != 'heal':
            if mouse_pressed[2] and not self.throwing:
                self.throwing = True
                self.throw_frame_index = 0
                self.attacking = False
                self.attacking_two = False
                self.attack_locked = True

                mouse_pos = pygame.Vector2(pygame.mouse.get_pos())

                player_screen_pos = pygame.Vector2(self.rect.center) + self.camera_group.offset

                throw_vec = mouse_pos - player_screen_pos
                if throw_vec.length() > 0:
                    self.throw_direction = throw_vec.normalize()
                else:
                    self.throw_direction = pygame.Vector2(1 if self.facing_right else -1, 0)
                self.facing_right = self.throw_direction.x >= 0

                world_mouse = self.rect.center + (mouse_pos - player_screen_pos)

                enemies = [s for s in self.sprite_groups if isinstance(s, Entity) and s is not self]
                throw.play()
                PlayerKnife(self.rect.center, world_mouse, self.sprite_groups, enemies)
                self.knives -= 1

    def use_potion(self):
        keys = pygame.key.get_pressed()

        if keys[pygame.K_q]:
            if not self._potion_pressed:
                self._potion_pressed = True
                if not self.dead and self.potions > 0 and self.__hp < self.max_hp:
                    self.__hp = min(self.__hp + 1, self.max_hp)
                    heal.play()
                    self.potions -= 1
                    self.state = 'heal'
                    self.frame_index = 0
                    self.attacking = False
                    self.attacking_two = False
                    self.throwing = False
                    self.hand_image = None
                    self.is_dashing = False
                    self.attack_locked = True
        else:
            self._potion_pressed = False

#-----------------------------------------------Physics thingy-----------------------------------------------
    def clamp_to_map_bounds(self):
        if self.game and hasattr(self.game, 'map_w'):
            if self.player_hitbox.left < 0:
                self.player_hitbox.left = 0
            elif self.player_hitbox.right > self.game.map_w:
                self.player_hitbox.right = self.game.map_w
            self.rect.center = self.player_hitbox.center

    def add_gravity(self, dt):
        self.direction.y += self.gravity * dt
        self.player_hitbox.y += self.direction.y * dt
        self.collision('vertical')

        self.player_hitbox.x += self.direction.x * self.speed * dt
        self.collision('horizontal')
        self.clamp_to_map_bounds()

        self.rect.center = self.player_hitbox.center

    def collision(self, direction, move_x=None):
        _, landed = resolve_tile_collisions(
            self.player_hitbox, self.collision_sprites, self.direction, direction, move_x=move_x
        )
        if landed:
            self.jumping = False
        self.rect.center = self.player_hitbox.center

    def on_ground(self):
        self.player_hitbox.y += 1
        grounded = any(sprite.rect.colliderect(self.player_hitbox) for sprite in self.collision_sprites)
        self.player_hitbox.y -= 1
        return grounded

#-----------------------------------------------Animations thingy-----------------------------------------------
    def get_animation_key(self):
        return {
            'idle': 'Idle', 
            'move': 'Move', 
            'jump': 'Jump',
            'fall': 'Fall', 
            'attack1': 'Attack', 
            'attack2': 'Attack2', 
            'dash': 'Dash',
            'heal': 'Heal'
        }[self.state]

    def update_state(self):
        # Self-healing invariants so attack flags can never remain orphaned outside attack states
        if self.state != 'attack1':
            self.attacking = False
        if self.state != 'attack2':
            self.attacking_two = False
        if not self.throwing and self.state not in ('attack1', 'attack2', 'dash', 'heal'):
            self.attack_locked = False

        if self.attack_locked or self.throwing or self.state in ['heal', 'attack1', 'attack2', 'dash']:
            return

        if self.direction.y < 0:
            self.state = 'jump'
        elif self.direction.y > 60 and not self.on_ground():
            self.state = 'fall'
        elif self.direction.x != 0:
            self.state = 'move'
        else:
            self.state = 'idle'

    def update_animation(self, dt):
        if self.throwing:
            self.throw_frame_index += 8 * dt
            if self.throw_frame_index >= len(self.throw_hand):
                self.throw_frame_index = 0
                self.throwing = False
                self.attacking = False
                self.attacking_two = False
                self.hand_image = None
                self.state = 'idle'
                self.attack_locked = False
                return

            idx = int(self.throw_frame_index)
            visual_key = ('throw', idx, self.facing_right)
            if visual_key != self._last_visual_key:
                self._last_visual_key = visual_key
                self.image = self.throw_body[idx]
                self.hand_image = self.throw_hand[idx]
                if not self.facing_right:
                    self.image = pygame.transform.flip(self.image, True, False)
                    self.hand_image = pygame.transform.flip(self.hand_image, True, False)
                self.mask = pygame.mask.from_surface(self.image)
            return  # skip rest while throwing



        frames = self.animations[self.get_animation_key()]
        self.frame_index += (8 if 'attack' in self.state or self.state == 'dash' else 6) * dt

        if self.frame_index >= len(frames):
            self.frame_index = 0
            if self.state == 'attack1':
                self.attacking = False
                self.attack_locked = False
                self.current_combo = 2
                self.state = 'idle'
            elif self.state == 'attack2':
                self.attacking_two = False
                self.attack_locked = False
                self.current_combo = 1
                self.state = 'idle'
            elif self.state == 'dash':
                self.is_dashing = False
                if pygame.time.get_ticks() - self.last_hit_time > self.invincibility_duration:
                    self.invincible = False
                self.attack_locked = False
                self.last_dash_end_time = pygame.time.get_ticks()
                self.state = 'idle'
            elif self.state == 'heal':
                self.attack_locked = False
                self.state = 'idle'
        
        idx = int(self.frame_index)
        anim_key = self.get_animation_key()
        visual_key = (anim_key, idx, self.facing_right)
        if visual_key != self._last_visual_key:
            self._last_visual_key = visual_key
            frames = self.animations[anim_key]
            self.image = frames[idx]
            if not self.facing_right:
                self.image = pygame.transform.flip(self.image, True, False)
            self.mask = pygame.mask.from_surface(self.image)

#-----------------------------------------------Update-----------------------------------------------
    def update(self, dt):
        self.player_hitbox.center = self.rect.center
        self.move(dt)
        self.add_gravity(dt)
        self.update_state()
        self.update_animation(dt)
        self.use_potion()

        #combo reset-------------
        if pygame.time.get_ticks() - self.last_attack_time > self.combo_reset_time:
            self.current_combo = 1

        #regen stamina-----------
        time_since_use = (pygame.time.get_ticks() - self.last_stamina_use) / 1000
        regen_amount = self.stamina_regen * dt
        # 1 detik
        if time_since_use > 1 and self.__stamina < self.max_stamina and not self.attack_button_pressed and not self.jumping and not self.is_dashing:
            self.__stamina = min(self.__stamina + regen_amount, self.max_stamina)

        #playa invicible, utk testing----------
        if self.invincible and not self.is_dashing and pygame.time.get_ticks() - self.last_hit_time > self.invincibility_duration:
            self.invincible = False


class PlayerKnife(pygame.sprite.Sprite):
    def __init__(self, pos, target_pos, groups, enemies):
        super().__init__(groups)
        self.image_original = load_image_cached(resource_path('Assets', 'Player', 'throw', 'knife', '0.png'))

        self.start_pos = pygame.Vector2(pos)
        direction_vector = pygame.Vector2(target_pos) - self.start_pos
        self.direction = direction_vector.normalize() if direction_vector.length() > 0 else pygame.Vector2(1, 0)

        angle = math.degrees(math.atan2(self.direction.y, self.direction.x))
        self.image = pygame.transform.rotate(self.image_original, -angle)
        self.rect = self.image.get_rect(center=pos)
        self.mask = pygame.mask.from_surface(self.image)

        self.speed = 600
        self.range = 1000
        self.enemies = enemies  # Sprite group to collide with
        self.damage = 1

    def update(self, dt):
        move = self.direction * self.speed * dt
        self.rect.centerx += move.x
        self.rect.centery += move.y

        current_pos = pygame.Vector2(self.rect.center)
        if self.start_pos.distance_to(current_pos) >= self.range:
            self.kill()
            return

        for enemy in self.enemies:
            if not enemy.alive() or getattr(enemy, 'death_time', 0) != 0:
                continue
            target_hitbox = enemy.get_hitbox()
            if target_hitbox and self.rect.colliderect(target_hitbox):
                if isinstance(enemy, Noliictu):
                    enemy.take_damage(100)
                else:
                    enemy.take_damage(self.damage)
                self.kill()
                return