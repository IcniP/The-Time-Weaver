from settings import *
from player import Player
from humanoid import Humanoid
from monstrosity import Monstrosity
from fly import Fly
from entity import AllSprites, Sprite
from interface import *
from cervus import Cervus
import xml.etree.ElementTree as ET
from pathlib import Path
from mainmenu import MainMenuManager, Transition
from noliictu import Noliictu
from save_system import SaveManager


from effects import heal, sword_rain


def wrap_text(text, font, max_width):
    """Membungkus teks panjang agar muat dalam layar (mendukung newline)."""
    lines = []
    for paragraph in text.split('\n'):
        words = paragraph.split(' ')
        current_line = ""
        for word in words:
            test_line = (current_line + word + " ") if current_line else (word + " ")
            if font.size(test_line.strip())[0] <= max_width:
                current_line = test_line
            else:
                if current_line:
                    lines.append(current_line.strip())
                current_line = word + " "
        if current_line:
            lines.append(current_line.strip())
    return lines


def noliictu_intro_dialogue(game, noliictu):
    game.paused = True
    font = pygame.font.Font('Assets/Fonts/m5x7.ttf', 18)
    max_width = WINDOW_WIDTH - 60  # untuk wrap text

    dialog_lines = [
        "Udara terdistorsi saat pintu marmer terbuka. Sebuah aula luas membentang, langit-langitnya tenggelam dalam bayang. Di tengahnya berdiri ICTU, tangannya terlipat di belakang punggung.",
        "ICTU:\nJadi batas antar realitas akhirnya retak. Aku menghitung butiran pasir, menunggu celahnya menganga... dan ternyata kamulah yang datang. Tak kusangka.",
        "ICTU:\nMendekatlah. Biarkan aku melihat pantulan dunia yang memuntahkanmu. Detak nadimu tidak berasal dari dimensi ini. Rapuh... tapi menggugah.",
        "ICTU:\nTahukah kamu, di mana kakimu berdiri? Ini rahim dari Mundus Devorans, jurang yang akan melahap kerajaan. Aku arsiteknya, pusat dari badai bernama Kiamat.",
        "ICTU:\nKau ragu, bukan? Manusia selalu begitu. Mereka bersandar pada dinding hukum dan dewa yang kini hanya berbisik. Aku akan merobek mereka semua.",
        "ICTU:\nTapi kau... kau tidak ada dalam catatanku. Tak ada nubuat yang menyebut namamu. Kau noda tinta di atas mahakaryaku. Kecelakaan, atau justru pilihan?",
        "ICTU:\nMungkin Takdir yang ketakutan lalu mengirimmu ke sini sebagai taruhan terakhir. Atau... kau adalah pilihan yang tak terhitungkan. Dan aku menyukai ketidakpastian.",
        "ICTU:\nKau merasakannya, bukan? Dunia ini sudah tak mampu menanggung deritanya sendiri. Aku akan merobek kulitnya, membakar semua aturan. Di dalam kobaran itu, rasa sakit tak akan lagi punya bahasa.",
        "ICTU:\nMinggirlah dan saksikan. Atau angkat senjatamu dan jadi nada pertama dari requiem semesta. Keduanya akan berujung pada kehancuran.",
        "ICTU:\nSekarang... mari kita uji siapa di antara kita yang memang pantas untuk ada."
    ]

    current_line = 0

    while game.running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                game.running = False
                return
            if event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                if event.type == pygame.KEYDOWN and event.key not in (pygame.K_SPACE, pygame.K_RETURN):
                    continue
                current_line += 1

        if current_line >= len(dialog_lines):
            break

        # GAMESCENE DITAMPILKAN dulu
        game.screen.blit(game.map_scaled, (0, 0))
        game.draw_parallax_layers(game.player.rect.center)
        game.all_sprites.draw(game.player.rect.center, game.map_w, game.map_h)
        game.draw_branches_layer(game.player.rect.center)
        game.ui.draw(game.player)

        # DIALOG BOX
        wrapped = wrap_text(dialog_lines[current_line], font, max_width)
        line_spacing = 18  # jarak antar baris
        text_top_margin = 10  # padding dari atas box
        box_height = max(84, text_top_margin * 2 + len(wrapped) * line_spacing)
        box_rect = pygame.Rect(20, WINDOW_HEIGHT - box_height - 16, WINDOW_WIDTH - 40, box_height)
        pygame.draw.rect(game.screen, (0, 0, 0), box_rect)
        pygame.draw.rect(game.screen, (255, 255, 255), box_rect, 2)

        for i, line in enumerate(wrapped):
            text_surface = font.render(line, True, 'white')
            game.screen.blit(text_surface, (box_rect.left + 10, box_rect.top + text_top_margin + i * line_spacing))

        pygame.display.update()
        game.clock.tick(FRAMERATE)

    game.paused = False


class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SCALED)
        pygame.display.set_caption('Time Weaver')
        self.clock = pygame.time.Clock()
        self.running = True

        #sprite groups----------------------------------------
        self.all_sprites = AllSprites()
        self.collision_sprites = pygame.sprite.Group()
        self.spike_sprites = pygame.sprite.Group()

        #level thingy----------------------------------------
        self.level_map = {
            '1-0': "lvl1-0.tmx",
            '1-1': "lvl1-1.tmx",
            '1-2': "lvl1-2.tmx",
            '1-3': "lvl2-0.tmx",
            '2-0': "noliictu.tmx",
            '3-0': 'lvl2-1.tmx',
            '3-1': "lvl2-2.tmx",
            '3-2': "lvl3-0.tmx",
            '3-3': "lvl3-1.tmx",
            '3-4': "lvl3-2.tmx",
            '3-5': "cervus.tmx"
        }
        self.set_checkpoint("1-0")
        self.bg_folder_map = {
            '1': 'outdoor',
            '2': 'castle',
            '3': 'forest'
        }

        #background n parallax layers----------------------------------------
        folder_name = self.bg_folder_map.get(self.level.split('-')[0], 'outdoor')
        self.map = pygame.image.load(f'Assets/Bg/{folder_name}/0.png').convert_alpha()
        self.map_scaled = pygame.transform.scale(self.map, (WINDOW_WIDTH, WINDOW_HEIGHT))

        self.parallax_layers = [
            (pygame.image.load(f'Assets/Bg/{folder_name}/1.png').convert_alpha(), 0.2),
            (pygame.image.load(f'Assets/Bg/{folder_name}/2.png').convert_alpha(), 0.3),
            (pygame.image.load(f'Assets/Bg/{folder_name}/3.png').convert_alpha(), 0.4),
            (pygame.image.load(f'Assets/Bg/{folder_name}/4.png').convert_alpha(), 0.5),
        ]

        self.branches_above = pygame.image.load(f'Assets/Bg/{folder_name}/5.png').convert_alpha()
        self.branches_above_speed = 0.6

        #create playa n camera----------------------------------------
        camera_group = self.all_sprites
        self.player = Player((0, 0), self.all_sprites, self.collision_sprites, camera_group)
        self.player.game = self

        #camera shake when attack thingy----------------------------------------
        self.shake_duration = 0
        self.shake_timer = 0
        self.shake_intensity = 2
        self.shake_offset = pygame.Vector2(0, 0)

        self.fix_tmx_tileset('data/maps', 'Assets/Tilesets')
        self.game_active = False
        self.paused = False
        #transition thingy----------------------------------------
        self.transition = Transition(2000)
        self.transition_target = None
        #main menu n ui thingy----------------------------------------
        self.menu_manager = MainMenuManager(self.screen, self)
        self.ui = UserInterface(self.screen)

        self.cervus_hp_bar = BossHealthBar(max_health=800, length=400, pos=(WINDOW_WIDTH//2 - 200, 320), name="Cervus The Devourer")
        self.noliictu_hp_bar = BossHealthBar(max_health=3000, length=400, pos=(WINDOW_WIDTH//2 - 200, 320), name ="Noliictu The One who stands above all")

        #checkpoints n respawn thingy----------------------------------------
        self.respawn_marker = 'Player'
        self.respawn_data = {
            'map_key': self.level,
            'marker_name': 'Player'
        }
        self.noliictu_intro_seen = False
        self.pending_noliictu_intro = False
        self.notice_text = ""
        self.notice_until = 0
        self.notice_font = pygame.font.Font('Assets/Fonts/m5x7.ttf', 24)

    def set_checkpoint(self, chk:str):
        if chk not in self.level_map:
            chk = '1-0'
        self.level = chk
        self.mapz  = self.level_map[chk]

    def fix_tmx_tileset(self, map_folder, tileset_folder):
        map_folder = Path(map_folder)
        tileset_folder = Path(tileset_folder)
        for tmx_file in map_folder.glob('*.tmx'):
            tree = ET.parse(tmx_file)
            root = tree.getroot()
            for tileset in root.findall('tileset'):
                image = tileset.find('image')
                if image is not None:
                    filename = Path(image.attrib['source']).name
                    correct_path = tileset_folder / filename
                    image.attrib['source'] = str(correct_path.as_posix())
            tree.write(tmx_file, encoding='utf-8', xml_declaration=True)

    def reset_player_state(self, restore_stats=False):
        self.player.dead = False
        self.player.direction = pygame.math.Vector2(0, 0)
        self.player.is_dashing = False
        self.player.jumping = False
        self.player.attacking = False
        self.player.attacking_two = False
        self.player.attack_locked = False
        self.player.throwing = False
        self.player.hand_image = None
        self.player.invincible = False
        self.player._potion_pressed = False
        self.player.state = 'idle'
        if restore_stats:
            self.player.set_hp(self.player.max_hp)
            self.player.set_stamina(self.player.max_stamina)
            self.player.knives = self.player.max_knives
            self.player.potions = self.player.max_potions

    #reset game when dying / transitioning between levels
    def reset_game(self):
        sword_rain.stop()
        self.all_sprites.empty()
        self.collision_sprites.empty()
        self.spike_sprites.empty()
        if hasattr(self, 'noliictu'):
            del self.noliictu
        if hasattr(self, 'cervus'):
            del self.cervus
        self.map1()
    #method untuk load map ny------------------------------
    def map1(self):
        map = load_pygame(join('data', 'maps', self.mapz))
        self.map_w = map.width * TILE_SIZE
        self.map_h = map.height * TILE_SIZE

        try:
            range_layer = map.get_layer_by_name('range')
            self.range_rects = [
                pygame.Rect(obj.x, obj.y, obj.width, obj.height)
                for obj in range_layer
                if obj.width > 0 and obj.height > 0
            ]
        except ValueError:
            self.range_rects = []

        for x, y, image in map.get_layer_by_name('ground').tiles():
            if image and image.get_bounding_rect().width > 0:
                Sprite((x * TILE_SIZE, y * TILE_SIZE), image, (self.all_sprites, self.collision_sprites))

        try:
            for pit in map.get_layer_by_name('pits'):
                spike_rect = pygame.Rect(pit.x, pit.y, pit.width, pit.height)
                spike = pygame.sprite.Sprite(self.spike_sprites)
                spike.rect = spike_rect
                spike.image = pygame.Surface((pit.width, pit.height))
        except ValueError:
            pass

        try:
            for x, y, image in map.get_layer_by_name('spikes').tiles():
                Sprite((x * TILE_SIZE, y * TILE_SIZE), image, (self.all_sprites, self.spike_sprites))
        except ValueError:
            pass

        try:
            for x, y, image in map.get_layer_by_name('things').tiles():
                Sprite((x * TILE_SIZE, y * TILE_SIZE), image, self.all_sprites)
        except ValueError:
            pass

        self.transition_zones = {}
        self.patrol_zones = []
        self.checkpoints = []
        try:
            for obj in map.get_layer_by_name('zones'):
                if obj.name in ['forward', 'back']:
                    self.transition_zones[obj.name] = pygame.Rect(obj.x, obj.y, obj.width, obj.height)
                elif obj.name == 'checkpoint':
                    self.checkpoints.append(pygame.Rect(obj.x, obj.y, obj.width, obj.height))
                else:
                    rect = pygame.Rect(obj.x, obj.y, obj.width, obj.height)
                    self.patrol_zones.append(rect)
        except ValueError:
            pass

        if self.transition_target == 'respawn':
            spawn_marker = self.respawn_data.get('marker_name', 'Player')
        else:
            spawn_marker = getattr(self, 'respawn_marker', 'Player')

        cervus_marker = None
        player_spawned = False
        fallback_player_marker = None
        for marker in map.get_layer_by_name('entities'):
            if marker.name == 'Player':
                fallback_player_marker = marker
            if marker.name == spawn_marker:
                self.player.rect.midbottom = (marker.x, marker.y)
                self.player.player_hitbox.center = self.player.rect.center
                self.all_sprites.add(self.player)
                self.player.collision_sprites = self.collision_sprites
                player_spawned = True
            elif marker.name == 'Cervus':
                cervus_marker = marker

        if not player_spawned:
            if fallback_player_marker:
                self.player.rect.midbottom = (fallback_player_marker.x, fallback_player_marker.y)
                self.player.player_hitbox.center = self.player.rect.center
            self.all_sprites.add(self.player)
            self.player.collision_sprites = self.collision_sprites

        # Enemy and boss entities
        for marker in map.get_layer_by_name('entities'):
            if marker.name in ['sword', 'axe']:
                skelly_slash = Humanoid(marker.name.capitalize(), (marker.x, marker.y), self.all_sprites, self.collision_sprites)
                skelly_slash.player_ref = self.player
                for zone in self.patrol_zones:
                    if zone.collidepoint(marker.x, marker.y):
                        skelly_slash.patrol_bounds(zone)
                        break
            elif marker.name == 'spear':
                skelly_thrust = Humanoid('Spear', (marker.x, marker.y), self.all_sprites, self.collision_sprites)
                skelly_thrust.player_ref = self.player
            elif marker.name == 'bookie':
                bookie = Monstrosity((marker.x, marker.y), self.all_sprites, self.collision_sprites, self.player)
            elif marker.name == 'wraith':
                self.range_rect = None
                for r in self.range_rects:
                    if r.collidepoint(marker.x, marker.y):
                        self.range_rect = r
                        break
                wraith = Fly((marker.x, marker.y), self.all_sprites, self.collision_sprites, self.player, self.range_rect)
            elif marker.name == 'Noliictu':
                self.noliictu = Noliictu((marker.x, marker.y), self.all_sprites, self.player)
                if not self.noliictu_intro_seen:
                    self.pending_noliictu_intro = True

        # Spawn Cervus after player to ensure it's placed behind
        if cervus_marker:
            self.cervus = Cervus((self.player.rect.centerx - 80, self.player.rect.top - 96), self.all_sprites, self.player, self.collision_sprites)
            self.all_sprites.add(self.cervus)
            if hasattr(self.cervus.current_phase, 'main_body'):
                self.all_sprites.add(self.cervus.current_phase.main_body)


    #method utk nampilin gambar2 buat parallaxny---------------------
    def draw_parallax_layers(self, target_pos):
        for image, speed in self.parallax_layers:
            image_width = image.get_width()
            offset_x = (target_pos[0] - self.map_w // 2) * speed
            draw_x = -offset_x + (WINDOW_WIDTH // 2 - image_width // 2)
            self.screen.blit(image, (draw_x, 0))

    #method utk nampilin gambar parallax branchesny,-------------------- 
    #karna di layer atas segalany jdiny dipisah
    def draw_branches_layer(self, target_pos):
        image = self.branches_above
        speed = self.branches_above_speed
        image_width = image.get_width()
        offset_x = (target_pos[0] - self.map_w // 2) * speed
        draw_x = -offset_x + (WINDOW_WIDTH // 2 - image_width // 2)
        self.screen.blit(image, (draw_x, 0))

    #method utk pindah kedepan level/mapny---------------------------
    def next_level(self):
        world, stage = map(int, self.level.split('-'))
        next_stage = stage + 1
        next_key = f"{world}-{next_stage}"
        if next_key not in self.level_map:
            world += 1
            next_key = f"{world}-0"

        if next_key not in self.level_map:
            return

        self.set_checkpoint(next_key)
        self.respawn_marker = 'Player'
        self.transition.start('fade')
        self.transition_target = 'forward'

    #method utk mundur level/mapny-----------------------------------
    def previous_level(self):
        world, stage = map(int, self.level.split('-'))
        prev_stage = stage - 1
        if prev_stage < 0:
            world -= 1
            prev_stages = [
                int(k.split('-')[1]) for k in self.level_map
                if k.startswith(f"{world}-")
            ]
            if not prev_stages:
                return
            prev_stage = max(prev_stages)

        prev_key = f"{world}-{prev_stage}"
        if prev_key not in self.level_map:
            return

        self.set_checkpoint(prev_key)   # ← pakai helper
        self.respawn_marker = 'Player_back'
        self.player.facing_right = False
        self.transition.start('fade')
        self.transition_target = 'back'

    def load_game_slot(self, slot:int):
        data = SaveManager.load_game(slot)
        if not data:
            print("❌ Save tidak ditemukan / rusak"); return

        # selalu muat ulang map & asset background agar state bersih
        self.set_checkpoint(data["checkpoint"])
        self.respawn_marker = 'Player'
        self.reset_game()
        self.update_background_assets()

        # pulihkan posisi & stats
        self.reset_player_state(restore_stats=False)
        self.player.rect.topleft = tuple(data["position"])
        self.player.player_hitbox.center = self.player.rect.center
        self.player.clamp_to_map_bounds()

        saved_hp = data.get("hp", self.player.max_hp)
        saved_stamina = data.get("stamina", self.player.max_stamina)
        # Kompatibilitas dengan save lama yang menyimpan hp=0 & stamina=0
        if saved_hp <= 0:
            saved_hp = self.player.max_hp
            if saved_stamina <= 0:
                saved_stamina = self.player.max_stamina
        self.player.set_hp(saved_hp)
        self.player.set_stamina(saved_stamina)

        if "knives" in data:
            self.player.knives = max(0, min(int(data["knives"]), self.player.max_knives))
        else:
            self.player.knives = self.player.max_knives

        if "potions" in data:
            self.player.potions = max(0, min(int(data["potions"]), self.player.max_potions))
        else:
            self.player.potions = self.player.max_potions

        saved_respawn = data.get("respawn_data")
        if isinstance(saved_respawn, dict) and saved_respawn.get("map_key") in self.level_map:
            self.respawn_data = dict(saved_respawn)
        else:
            self.respawn_data = {
                'map_key': self.level,
                'marker_name': 'Player'
            }

        if "level" in data and hasattr(self.player, "level"):
            self.player.level = data["level"]

        # ── print aman ──
        print(f"✔  Slot {slot} loaded — Stage {self.level} (HP {self.player.get_hp()}/{self.player.max_hp})")

        self.game_active = True
        self.menu_manager.play_level_music(self.level)

    def update_background_assets(self):
        folder_name = self.bg_folder_map.get(self.level.split('-')[0], 'outdoor')

        self.map = pygame.image.load(f'Assets/Bg/{folder_name}/0.png').convert_alpha()
        self.map_scaled = pygame.transform.scale(self.map, (WINDOW_WIDTH, WINDOW_HEIGHT))

        self.parallax_layers = [
            (pygame.image.load(f'Assets/Bg/{folder_name}/1.png').convert_alpha(), 0.2),
            (pygame.image.load(f'Assets/Bg/{folder_name}/2.png').convert_alpha(), 0.3),
            (pygame.image.load(f'Assets/Bg/{folder_name}/3.png').convert_alpha(), 0.4),
            (pygame.image.load(f'Assets/Bg/{folder_name}/4.png').convert_alpha(), 0.5),
        ]

        self.branches_above = pygame.image.load(f'Assets/Bg/{folder_name}/5.png').convert_alpha()

    #method run utama gameny-----------------------------------------
    def run(self):
        while self.running:
            if not self.paused:
                dt = min(self.clock.tick(FRAMERATE) / 1000, 0.05)
            else:
                self.clock.tick(FRAMERATE)
                dt = 0

            #events2 ny
            for event in pygame.event.get():
                #klo klik close button, gameny ditutup
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                #klo mencet tombol escape, gameny di pause
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    if self.game_active:
                        self.menu_manager.pause_menu()
                #klo mencet e pas collide sma rect checkpoint, respawnny jdi disitu
                if event.type == pygame.KEYDOWN and event.key == pygame.K_e:
                    if self.game_active and not self.paused and not self.transition.active:
                        for checkpoint in self.checkpoints:
                            if checkpoint.colliderect(self.player.player_hitbox):
                                self.respawn_data = {
                                    'map_key': self.level,
                                    'marker_name': 'Player_rest'
                                }
                                self.player.set_hp(self.player.max_hp)
                                self.player.set_stamina(self.player.max_stamina)
                                self.player.knives = self.player.max_knives
                                self.player.potions = self.player.max_potions
                                heal.play()
                                self.notice_text = "Checkpoint Activated!"
                                self.notice_until = pygame.time.get_ticks() + 2000
                                print("Checkpoint activated!")
                                break

            if not self.game_active:
                self.menu_manager.main_menu()
                continue

            if not self.transition.active and not self.paused:
                #ngejalanin semua method update class yg objek2ny di group all_sprites
                self.all_sprites.update(dt)
                #shake_timerny di assign di player.start_attack()
                if self.shake_timer > 0:
                    self.shake_timer -= dt
                    self.shake_offset.x = random.randint(-self.shake_intensity, self.shake_intensity)
                    self.shake_offset.y = random.randint(-self.shake_intensity, self.shake_intensity)
                else:
                    self.shake_offset = pygame.Vector2(0, 0)

                for spike in self.spike_sprites:
                    #ngecek collision player sama rect2 spikes
                    if spike.rect.colliderect(self.player.player_hitbox):
                        self.player.die()
                        break

                    #ngecek collision spike sama rect2 Humanoid(skellies) n Mosntrosity(Bookie)
                    for sprite in self.all_sprites:
                        if isinstance(sprite, (Humanoid, Monstrosity)):
                            hitbox = getattr(sprite, 'entity_hitbox', getattr(sprite, 'hitbox', sprite.rect))
                            if spike.rect.colliderect(hitbox):
                                if hasattr(sprite, 'die'):
                                    sprite.die(instant=True)

                if self.player.player_hitbox.top > self.map_h:
                    self.player.die()

                # Unlock arena exit after defeating Noliictu
                if self.level == '2-0' and hasattr(self, 'noliictu') and not self.noliictu.alive():
                    if 'forward' not in self.transition_zones:
                        self.transition_zones['forward'] = pygame.Rect(
                            self.map_w - 16, 24 * TILE_SIZE, 16, 2 * TILE_SIZE
                        )

                #utk pindah antar levelny
                if not self.player.dead:
                    if 'forward' in self.transition_zones and self.player.player_hitbox.colliderect(self.transition_zones['forward']):
                        self.next_level()
                        self.update_background_assets()
                    if 'back' in self.transition_zones and self.player.player_hitbox.colliderect(self.transition_zones['back']):
                        self.previous_level()
                        self.update_background_assets()

            if hasattr(self, 'cervus'):
                self.cervus.update(dt)
                if hasattr(self.cervus.current_phase, 'main_body'):
                    if self.cervus.current_phase.main_body not in self.all_sprites:
                        self.all_sprites.add(self.cervus.current_phase.main_body)

            self.screen.blit(self.map_scaled, (0, 0))
            self.draw_parallax_layers(self.player.rect.center)
            self.all_sprites.draw(self.player.rect.center + self.shake_offset, self.map_w, self.map_h)
            self.draw_branches_layer(self.player.rect.center)
            self.ui.draw(self.player)

            if hasattr(self, 'cervus') and hasattr(self.cervus.current_phase, 'main_body'):
                self.cervus_hp_bar.update(self.cervus.current_phase.main_body.hp)
                self.cervus_hp_bar.draw(self.screen)

            if hasattr(self, 'noliictu') and self.noliictu.alive():
                self.noliictu_hp_bar.update(self.noliictu.hp)
                self.noliictu_hp_bar.draw(self.screen)

            if self.notice_text and pygame.time.get_ticks() < self.notice_until:
                notice_surf = self.notice_font.render(self.notice_text, True, (255, 230, 120))
                notice_rect = notice_surf.get_rect(midtop=(WINDOW_WIDTH // 2, 16))
                bg_rect = notice_rect.inflate(16, 8)
                pygame.draw.rect(self.screen, (0, 0, 0), bg_rect)
                pygame.draw.rect(self.screen, (255, 230, 120), bg_rect, 1)
                self.screen.blit(notice_surf, notice_rect)

            if self.transition.active:
                self.transition.draw(self.screen)
                self.transition.update(self.clock.get_time())

             #respawn thingy
            if self.transition_target and not self.transition.active:
                if self.transition_target == 'respawn':
                    self.reset_player_state(restore_stats=True)
                    # Go to checkpoint map
                    self.set_checkpoint(self.respawn_data.get('map_key', '1-0'))
                    self.update_background_assets()

                    self.reset_game()
                    self.menu_manager.play_level_music(self.level)
                    self.transition_target = None
                    self.transition.fade_reason = None
                else:
                    self.reset_game()
                    self.menu_manager.play_level_music(self.level)
                    self.transition_target = None

            if self.pending_noliictu_intro and not self.transition.active and hasattr(self, 'noliictu'):
                self.pending_noliictu_intro = False
                self.noliictu_intro_seen = True
                noliictu_intro_dialogue(self, self.noliictu)

            pygame.display.update()

        pygame.quit()

if __name__ == '__main__':
    game = Game()
    game.run()