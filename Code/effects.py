from os.path import join
import pygame

from settings import load_animation_frames, resource_path


class _DummySound:
    """No-op sound fallback when audio device or file is unavailable."""
    def play(self, *args, **kwargs): pass
    def stop(self): pass
    def set_volume(self, value): pass
    def get_volume(self): return 0.0
    def get_num_channels(self): return 0


_ASSETS_SOUNDS_DIR = resource_path('Assets', 'Sounds')
_SFX_BASE_VOLUMES = []


def _init_mixer_safely():
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        return True
    except pygame.error:
        return False


def _load_sound(filename, base_volume=1.0):
    if not _init_mixer_safely():
        return _DummySound()
    try:
        snd = pygame.mixer.Sound(join(_ASSETS_SOUNDS_DIR, filename))
        snd.set_volume(base_volume)
        _SFX_BASE_VOLUMES.append((snd, base_volume))
        return snd
    except (pygame.error, FileNotFoundError):
        return _DummySound()


def set_sfx_volume(master_volume):
    """Scale all loaded sound effects proportionally to master_volume [0.0, 1.0]."""
    clamped = max(0.0, min(1.0, float(master_volume)))
    for snd, base_vol in _SFX_BASE_VOLUMES:
        snd.set_volume(max(0.0, min(1.0, base_vol * clamped)))


def draw_windup_glint(surface, center, progress, color=(255, 255, 255), core_color=(255, 255, 255), max_radius=8):
    """Draw a crisp, fast white 4-point star glint telegraph at screen position `center`."""
    p = max(0.0, min(1.0, float(progress)))
    # Fast sharp flash curve: quick rise and crisp peak
    intensity = 0.25 + 0.75 * (p ** 0.5)
    r_main = max(2, int(max_radius * intensity))
    r_diag = max(1, int(r_main * 0.4))
    cx, cy = int(center[0]), int(center[1])

    # Subtle soft white glow
    halo_r = r_main + 2
    halo_surf = pygame.Surface((halo_r * 2 + 2, halo_r * 2 + 2), pygame.SRCALPHA)
    hc = (halo_r + 1, halo_r + 1)
    pygame.draw.circle(halo_surf, (235, 245, 255, int(60 + 110 * p)), hc, max(2, int(r_main * 0.55)))
    surface.blit(halo_surf, (cx - hc[0], cy - hc[1]))

    # Sharp thin 4-point star
    pygame.draw.polygon(
        surface,
        color,
        [(cx, cy - r_main), (cx + 1, cy - 1), (cx + r_main, cy), (cx + 1, cy + 1),
         (cx, cy + r_main), (cx - 1, cy + 1), (cx - r_main, cy), (cx - 1, cy - 1)],
    )
    pygame.draw.line(surface, color, (cx - r_diag, cy - r_diag), (cx + r_diag, cy + r_diag), 1)
    pygame.draw.line(surface, color, (cx - r_diag, cy + r_diag), (cx + r_diag, cy - r_diag), 1)

    # Small bright white core
    core_r = 1 if p < 0.5 else 2
    pygame.draw.circle(surface, core_color, (cx, cy), core_r)


# sounds
heal = _load_sound('heal.mp3', 1.0)
hurt = _load_sound('hurt.mp3', 1.0)
swing = _load_sound('swing.mp3', 1.0)
throw = _load_sound('throw.mp3', 0.2)

skelly_hit = _load_sound('skelly-hit.mp3', 0.4)
skelly_die = _load_sound('skelly-die.mp3', 1.0)

bookie_hit = _load_sound('bookie-hit.mp3', 0.4)
bookie_die = _load_sound('bookie-die.mp3', 1.0)
bookie_idle = _load_sound('bookie-idle.mp3', 1.0)
bookie_stomp = _load_sound('bookie-stomp.mp3', 0.8)

wraith_hit = _load_sound('wraith-hit.mp3', 0.4)
wraith_attack = _load_sound('wraith-attack.mp3', 0.4)

teleport = _load_sound('teleport.mp3', 1.0)
sword_rain = _load_sound('swordrain.mp3', 1.0)




class SlashEffect(pygame.sprite.Sprite):
    def __init__(self, pos, groups):
        super().__init__(groups)
        self.frames = self.import_frames()
        self.frame_index = 0
        self.animation_speed = 10  # adjust as needed
        self.image = self.frames[self.frame_index]
        self.rect = self.image.get_rect(center=pos)
        self.timer = 0

    def import_frames(self):
        return load_animation_frames(resource_path('Assets', 'Player', 'slasheffect'))

    def update(self, dt):
        self.timer += self.animation_speed * dt
        if self.timer >= len(self.frames):
            self.kill()
        else:
            self.image = self.frames[int(self.timer)]

#Impact Blastny si Wraith
class FireBlast(pygame.sprite.Sprite):
    def __init__(self, pos, groups):
        super().__init__(groups)
        self.frames = self.import_frames()
        self.frame_index = 0
        self.animation_speed = 10  # adjust as needed
        self.image = self.frames[self.frame_index]
        self.rect = self.image.get_rect(center=pos)
        self.timer = 0

    def import_frames(self):
        return load_animation_frames(resource_path('Assets', 'Enemy', 'Wraith', 'projectile', 'impact'))

    def update(self, dt):
        self.timer += self.animation_speed * dt
        if self.timer >= len(self.frames):
            self.kill()
        else:
            self.image = self.frames[int(self.timer)]

#stomp dustnya si Bookie
class StompDust(pygame.sprite.Sprite):
    def __init__(self, pos, groups):
        super().__init__(groups)
        self.frames = self.import_frames()
        self.frame_index = 0
        self.frame_duration = 100  # ms per frame
        self.last_update_time = pygame.time.get_ticks()

        self.image = self.frames[self.frame_index]
        self.rect = self.image.get_rect(midbottom=pos)

    def import_frames(self):
        return load_animation_frames(resource_path('Assets', 'Enemy', 'Bookie', 'dust'))

    def update(self, dt):
        now = pygame.time.get_ticks()
        if now - self.last_update_time >= self.frame_duration:
            self.frame_index += 1
            self.last_update_time = now
            if self.frame_index >= len(self.frames):
                self.kill()
                return
            self.image = self.frames[self.frame_index]