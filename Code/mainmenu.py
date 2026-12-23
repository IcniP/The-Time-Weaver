import pygame

from effects import set_sfx_volume
from save_system import SaveManager
from settings import FRAMERATE, WINDOW_HEIGHT, WINDOW_WIDTH, load_image_cached, resource_path

class MainMenuManager:
    def __init__(self, screen, game):
        self.screen = screen
        self.game = game  # reference ke Game instance
        self.volume = 0.5

        self.lvl4_music = pygame.mixer.Sound(resource_path('Assets', 'ost', 'pollux.mp3'))
        self.lobby_music = pygame.mixer.Sound(resource_path('Assets', 'ost', 'lobby.mp3'))
        self.level_music = pygame.mixer.Sound(resource_path('Assets', 'ost', 'normlevel.mp3'))
        self.current_track = None
        self.set_all_volume(self.volume)

        raw_lobby = load_image_cached(resource_path('Assets', 'lobby', '1.png'))
        scale_h = WINDOW_HEIGHT
        scale_w = max(1, int(raw_lobby.get_width() * (scale_h / raw_lobby.get_height())))
        self.lobbybg = pygame.transform.smoothscale(raw_lobby, (scale_w, scale_h))
        self.lobbybg_rect = self.lobbybg.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2))
        self.button_font = pygame.font.Font(resource_path('Assets', 'Fonts', 'm5x7.ttf'), 40)

        self.start_button = self.create_button("Start", (WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 + 30))
        self.load_button = self.create_button("Load", (WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 + 60))
        self.setting_button = self.create_button("Settings", (WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 + 90))
        self.exit_button = self.create_button("Exit", (WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 + 120))
        
        self.resume_button = self.create_button("Resume", (WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 - 60))
        self.return_button = self.create_button("Return to Main Menu", (WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 - 30))
        self.pause_setting_button = self.create_button("Settings", (WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2))
        self.save_button = self.create_button("Save", (WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 + 30))

        self.volume_up_button = self.create_button("Volume +", (WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 - 60))
        self.volume_down_button = self.create_button("Volume -", (WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 - 30))
        self.back_button = self.create_button("Back", (WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 + 60))

    def create_button(self, text, position):
        surface = self.button_font.render(text, True, 'White')
        hover_surface = self.button_font.render(text, True, (255, 220, 120))
        rect = surface.get_rect(center=position)
        return {"surface": surface, "hover_surface": hover_surface, "rect": rect}

    def draw_button(self, button, mouse_pos):
        surf = button["hover_surface"] if button["rect"].collidepoint(mouse_pos) else button["surface"]
        self.screen.blit(surf, button["rect"])

    def detect_mouse_collision(self, mouse_pos, buttons):
        for button_name, button in buttons.items():
            if button["rect"].collidepoint(mouse_pos):
                return button_name
        return None
    
    def play_lobby_music(self):
        if self.current_track == 'lobby':
            return
        self.level_music.stop()
        self.lvl4_music.stop()
        self.lobby_music.stop()
        self.current_track = 'lobby'
        self.lobby_music.play(loops=-1)

    def play_level_music(self, level_key):
        boss_alive = (level_key == '2-0') and ('Noliictu' not in getattr(self.game, 'defeated_bosses', set()))
        target = 'boss' if boss_alive else 'level'
        if self.current_track == target:
            return
        self.lobby_music.stop()
        self.level_music.stop()
        self.lvl4_music.stop()
        self.current_track = target
        if target == 'boss':
            self.lvl4_music.play(loops=-1)
        else:
            self.level_music.play(loops=-1)

    def save_menu(self):
        pygame.event.clear()
        font = pygame.font.Font(resource_path('Assets', 'Fonts', 'm5x7.ttf'), 28)
        back_btn = self.create_button("Back", (WINDOW_WIDTH // 2, WINDOW_HEIGHT - 55))
        slots = [1, 2, 3]
        existing = {slot: meta for slot, meta in SaveManager.list_saves()}

        while self.game.running:
            mouse_pos = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.game.running = False
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    return
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    for idx, slot in enumerate(slots):
                        rect = pygame.Rect(WINDOW_WIDTH // 2 - 170, 115 + idx * 46, 340, 40)
                        if rect.collidepoint(mouse_pos):
                            SaveManager.save_game(
                                self.game.player,
                                checkpoint=self.game.level,
                                slot=slot,
                                respawn_data=self.game.respawn_data,
                                defeated_bosses=self.game.defeated_bosses,
                            )
                            self.flash_text(f"Saved to Slot {slot}!", 1.2)
                            return
                    if back_btn["rect"].collidepoint(mouse_pos):
                        return

            self.screen.fill("black")
            header = font.render("Save to Slot", True, "white")
            self.screen.blit(header, header.get_rect(center=(WINDOW_WIDTH // 2, 70)))

            for idx, slot in enumerate(slots):
                rect = pygame.Rect(WINDOW_WIDTH // 2 - 170, 115 + idx * 46, 340, 40)
                meta = existing.get(slot)
                if meta:
                    txt = f"Slot {slot} - Stage {meta['checkpoint']} (HP {meta['hp']})"
                else:
                    txt = f"Slot {slot} - Empty"
                hovered = rect.collidepoint(mouse_pos)
                pygame.draw.rect(self.screen, (65, 60, 45) if hovered else (40, 40, 40), rect)
                pygame.draw.rect(self.screen, (255, 220, 120) if hovered else (200, 200, 200), rect, 1)
                surf = font.render(txt, True, (255, 220, 120) if hovered else "white")
                self.screen.blit(surf, surf.get_rect(center=rect.center))

            self.draw_button(back_btn, mouse_pos)
            pygame.display.update()
            self.game.clock.tick(FRAMERATE)

    def load_menu(self):
        pygame.event.clear()
        font = pygame.font.Font(resource_path('Assets', 'Fonts', 'm5x7.ttf'), 28)
        back_btn = self.create_button("Back", (WINDOW_WIDTH // 2, WINDOW_HEIGHT - 55))
        saves = SaveManager.list_saves()

        while self.game.running:
            mouse_pos = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.game.running = False
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    return

                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    # klik slot
                    for idx, (slot, meta) in enumerate(saves[:3]):
                        rect = pygame.Rect(WINDOW_WIDTH // 2 - 170, 115 + idx * 46, 340, 40)
                        if rect.collidepoint(mouse_pos):
                            self.game.load_game_slot(slot)   # → restore & masuk game
                            return

                    # klik back
                    if back_btn["rect"].collidepoint(mouse_pos):
                        return                               # balik ke main_menu()

            # ──── DRAW ──────────────────────────────────────────────────────
            self.screen.fill("black")
            header = font.render("Select Save", True, "white")
            self.screen.blit(header, header.get_rect(center=(WINDOW_WIDTH // 2, 70)))

            for idx, (slot, meta) in enumerate(saves[:3]):
                rect = pygame.Rect(WINDOW_WIDTH // 2 - 170, 115 + idx * 46, 340, 40)
                txt = f"Slot {slot} - Stage {meta['checkpoint']} (HP {meta['hp']})"
                hovered = rect.collidepoint(mouse_pos)
                pygame.draw.rect(self.screen, (65, 60, 45) if hovered else (40, 40, 40), rect)
                pygame.draw.rect(self.screen, (255, 220, 120) if hovered else (200, 200, 200), rect, 1)
                surf = font.render(txt, True, (255, 220, 120) if hovered else "white")
                self.screen.blit(surf, surf.get_rect(center=rect.center))

            # kalau belum ada save sama sekali
            if not saves:
                note = font.render("No save file found", True, "gray")
                self.screen.blit(note, note.get_rect(center=(WINDOW_WIDTH // 2, 180)))

            # back button
            self.draw_button(back_btn, mouse_pos)

            pygame.display.update()
            self.game.clock.tick(FRAMERATE)

    def flash_text(self, text: str, seconds: float = 2):
        font = pygame.font.Font(resource_path('Assets', 'Fonts', 'm5x7.ttf'), 40)
        surf = font.render(text, True, 'white')
        rect = surf.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2))

        start = pygame.time.get_ticks()
        while (pygame.time.get_ticks() - start) < seconds * 1000 and self.game.running:
            # keep polling quit so ESC saat pop-up tidak freeze
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.game.running = False
                    return

            self.screen.blit(surf, rect)
            pygame.display.update()
            self.game.clock.tick(FRAMERATE)

    def main_menu(self):
        title_font = pygame.font.Font(resource_path('Assets', 'Fonts', 'm5x7.ttf'), 100)
        title_surface = title_font.render('The Time Weaver', True, 'White')

        # Play lobby music kalau belum aktif
        self.play_lobby_music()

        while not self.game.game_active and self.game.running:
            mouse_pos = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.game.running = False
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    action = self.detect_mouse_collision(mouse_pos, {
                        "start": self.start_button,
                        "load": self.load_button,
                        "settings": self.setting_button,
                        "exit": self.exit_button
                    })
                    if action == "start":
                        self.game.set_checkpoint("1-0")
                        self.game.respawn_marker = 'Player'
                        self.game.respawn_data = {
                            'map_key': '1-0',
                            'marker_name': 'Player'
                        }
                        self.game.noliictu_intro_seen = False
                        self.game.defeated_bosses = set()
                        self.game.reset_player_state(restore_stats=True)
                        self.game.reset_game()
                        self.game.update_background_assets()
                        self.game.game_active = True
                        self.game.controls_overlay.show_temporarily()
                        self.play_level_music(self.game.level)
                    elif action == "load":
                        self.load_menu()   
                    elif action == "settings":
                        self.settings_menu()
                    elif action == "exit":
                        self.game.running = False

            self.screen.fill('black')
            self.screen.blit(self.lobbybg, self.lobbybg_rect)
            self.screen.blit(title_surface, (WINDOW_WIDTH // 2 - title_surface.get_width() // 2, WINDOW_HEIGHT // 3 - title_surface.get_height() // 2))
            self.draw_button(self.start_button, mouse_pos)
            self.draw_button(self.load_button, mouse_pos)
            self.draw_button(self.setting_button, mouse_pos)
            self.draw_button(self.exit_button, mouse_pos)

            pygame.display.update()
            self.game.clock.tick(FRAMERATE)

    def pause_menu(self):
        self.game.paused = True
        while self.game.paused and self.game.running:
            mouse_pos = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.game.running = False
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    self.game.paused = False
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    action = self.detect_mouse_collision(mouse_pos, {
                        "resume": self.resume_button,
                        "return": self.return_button,
                        "settings": self.pause_setting_button,
                        "save": self.save_button
                    })
                    if action == "resume":
                        self.game.paused = False
                    elif action == "return":
                        self.game.game_active = False
                        self.game.paused = False
                        self.play_lobby_music()
                    elif action == "settings":
                        self.settings_menu()
                    elif action == "save":
                        self.save_menu()

            self.screen.fill('black')
            self.draw_button(self.resume_button, mouse_pos)
            self.draw_button(self.return_button, mouse_pos)
            self.draw_button(self.pause_setting_button, mouse_pos)
            self.draw_button(self.save_button, mouse_pos)

            pygame.display.update()
            self.game.clock.tick(FRAMERATE)

    def set_all_volume(self, volume):
        clamped = max(0.0, min(1.0, float(volume)))
        self.volume = clamped
        self.lvl4_music.set_volume(clamped)
        self.level_music.set_volume(clamped)
        self.lobby_music.set_volume(clamped)
        set_sfx_volume(clamped)

    def settings_menu(self):
        label_font = pygame.font.Font(resource_path('Assets', 'Fonts', 'm5x7.ttf'), 32)
        while self.game.running:
            mouse_pos = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.game.running = False
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    return
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    action = self.detect_mouse_collision(mouse_pos, {
                        "volume_up": self.volume_up_button,
                        "volume_down": self.volume_down_button,
                        "back": self.back_button
                    })
                    if action == "volume_up":
                        self.set_all_volume(round(self.volume + 0.1, 2))
                    elif action == "volume_down":
                        self.set_all_volume(round(self.volume - 0.1, 2))
                    elif action == "back":
                        return

            self.screen.fill('black')
            vol_surf = label_font.render(f"Volume: {int(round(self.volume * 100))}%", True, 'White')
            self.screen.blit(vol_surf, vol_surf.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 - 105)))
            self.draw_button(self.volume_up_button, mouse_pos)
            self.draw_button(self.volume_down_button, mouse_pos)
            self.draw_button(self.back_button, mouse_pos)
            self.game.controls_overlay.draw_static(self.screen)

            pygame.display.update()
            self.game.clock.tick(FRAMERATE)

class Transition:
    def __init__(self, duration):
        self.duration = duration
        self.timer = 0
        self.active = False
        self.alpha = 0
        self.next_state = None
        self.fade_surf = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        self.fade_surf.fill((0, 0, 0))
        self.font = pygame.font.Font(resource_path('Assets', 'Fonts', 'm5x7.ttf'), 80)
        self.died_text = self.font.render("YOU DIED", True, 'Red')
        self.died_rect = self.died_text.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2))
    
    def start(self, mode='fade'):
        self.start_time = pygame.time.get_ticks()
        self.active = True
        self.fade_in = (mode == 'fadein')

    def update(self, dt):
        if not self.active:
            return
        
        elapsed = pygame.time.get_ticks() - self.start_time
        if elapsed > self.duration:
            self.active = False
            return
            

    def draw(self, surface):
        if not self.active:
            return
        elapsed = pygame.time.get_ticks() - self.start_time
        alpha = int((elapsed / self.duration) * 255)
        if self.fade_in:
            alpha = 255 - alpha
        alpha = max(0, min(alpha, 255))

        if self.fade_surf.get_size() != surface.get_size():
            self.fade_surf = pygame.Surface(surface.get_size())
            self.fade_surf.fill((0, 0, 0))
        self.fade_surf.set_alpha(alpha)
        surface.blit(self.fade_surf, (0, 0))

        if self.next_state == 'respawn' or (hasattr(self, 'fade_reason') and self.fade_reason == 'respawn'):
            surface.blit(self.died_text, self.died_rect)