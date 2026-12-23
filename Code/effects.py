from settings import *


class _DummySound:
    """No-op sound fallback when audio device or file is unavailable."""
    def play(self, *args, **kwargs): pass
    def stop(self): pass
    def set_volume(self, value): pass
    def get_volume(self): return 0.0
    def get_num_channels(self): return 0


_ASSETS_SOUNDS_DIR = join(dirname(abspath(__file__)), '..', 'Assets', 'Sounds')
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
        path = join('Assets', 'Player', 'slasheffect')
        return load_animation_frames(path)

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
        path = join('Assets', 'Enemy', 'Wraith', 'projectile', 'impact')
        return load_animation_frames(path)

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
        path = join('Assets', 'Enemy', 'Bookie', 'dust')
        return [pygame.image.load(join(path, f'{i}.png')).convert_alpha() for i in range(3)]

    def update(self, dt):
        now = pygame.time.get_ticks()
        if now - self.last_update_time >= self.frame_duration:
            self.frame_index += 1
            self.last_update_time = now
            if self.frame_index >= len(self.frames):
                self.kill()
                return
            self.image = self.frames[self.frame_index]