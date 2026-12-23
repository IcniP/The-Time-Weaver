from os.path import join
import pygame

from settings import load_image_cached, resource_path

class UserInterface:
    def __init__(self, surface):
        self.display = surface
        
        self.health_bars = self.load_frames(resource_path('Assets', 'ui', 'hp_bar'))
        self.stamina_bars = self.load_frames(resource_path('Assets', 'ui', 'stamina_bar'))
        self.knives = self.load_frames(resource_path('Assets', 'ui', 'knives'))
        self.potions = self.load_frames_potion(resource_path('Assets', 'ui', 'potions'))
    
    def load_frames(self, folder_path):
        frames = []
        for i in range(5):
            path = join(folder_path, f'{i}.png')
            image = pygame.transform.scale2x(load_image_cached(path)) #uiny di 2x
            frames.append(image)
        return frames
    
    def load_frames_potion(self, folder_path):
        frames = []
        for i in range(3):
            path = join(folder_path, f'{i}.png')
            image = pygame.transform.scale2x(load_image_cached(path))
            frames.append(image)
        return frames

    #nampilin hp bar
    def draw_bar(self, frames, current, max_value, position, bg = None):
        ratio = max(0, min(current / max_value, 1)) if max_value > 0 else 0
        index = int(ratio * (len(frames) - 1))
        frame = frames[index]

        if bg:
            self.display.blit(bg, position)
        self.display.blit(frame, position)

    #nampilin stamina bar
    def draw(self, player):
        self.draw_bar(
            frames = self.health_bars,
            current = player.get_hp(),
            max_value = player.max_hp,
            position = (10, 10),
        )
        self.draw_bar(
            frames = self.stamina_bars,
            current = player.get_stamina(),
            max_value = player.max_stamina,
            position = (10, 10),
        )
        self.draw_bar(
            frames = self.knives,
            current = player.knives,
            max_value = player.max_knives,
            position = (10, 68)
        )
        self.draw_bar(
            frames = self.potions,
            current = player.potions,
            max_value = player.max_potions,
            position = (64, 20)
        )
 #mista Jesta
class BossHealthBar:
    def __init__(self, max_health, length, pos, name='Boss', height=6):
        self.max_health = max_health
        self.current_health = max_health
        self.target_health = max_health
        self.health_bar_length = length
        self.bar_height = height
        self.health_ratio = self.max_health / self.health_bar_length
        self.health_change_speed = max(0.05, self.max_health / 500)
        self.pos = pos  # (x, y)
        self.name = name
        self.font = pygame.font.Font(resource_path('Assets', 'Fonts', 'm5x7.ttf'), 18)
        self.text_surface = self.font.render(self.name, True, (255, 255, 255))
        self.text_rect = self.text_surface.get_rect(
            midbottom=(self.pos[0] + self.health_bar_length // 2, self.pos[1] - 3)
        )

    def reset(self):
        self.current_health = self.max_health
        self.target_health = self.max_health

    def update(self, current_hp):
        self.target_health = max(0, min(current_hp, self.max_health))

    def draw(self, surface):
        if self.current_health < self.target_health:
            self.current_health = min(self.current_health + self.health_change_speed, self.target_health)
        elif self.current_health > self.target_health:
            self.current_health = max(self.current_health - self.health_change_speed, self.target_health)

        h = self.bar_height
        bg_rect = pygame.Rect(self.pos[0], self.pos[1], self.health_bar_length, h)
        pygame.draw.rect(surface, (30, 30, 30), bg_rect)

        current_width = int(self.current_health / self.health_ratio)
        target_width = int(self.target_health / self.health_ratio)

        if self.current_health > self.target_health:
            # Taking damage: red actual HP + yellow trailing drain bar
            bar_rect = pygame.Rect(self.pos[0], self.pos[1], target_width, h)
            drain_rect = pygame.Rect(self.pos[0] + target_width, self.pos[1], current_width - target_width, h)
            pygame.draw.rect(surface, (200, 30, 30), bar_rect)
            pygame.draw.rect(surface, (255, 220, 40), drain_rect)
        elif self.current_health < self.target_health:
            # Healing: red current HP + green incoming heal bar
            bar_rect = pygame.Rect(self.pos[0], self.pos[1], current_width, h)
            heal_rect = pygame.Rect(self.pos[0] + current_width, self.pos[1], target_width - current_width, h)
            pygame.draw.rect(surface, (200, 30, 30), bar_rect)
            pygame.draw.rect(surface, (40, 220, 80), heal_rect)
        else:
            bar_rect = pygame.Rect(self.pos[0], self.pos[1], current_width, h)
            pygame.draw.rect(surface, (200, 30, 30), bar_rect)

        pygame.draw.rect(surface, (255, 255, 255), bg_rect, 1)
        surface.blit(self.text_surface, self.text_rect)