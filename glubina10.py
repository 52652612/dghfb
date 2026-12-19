"""ГЛУБИНА: последняя ветка.  pip install pygame-ce"""
import array, functools, json, math, os, random, socket, sys, time, zlib
import pygame
from pygame import Vector2 as V

pygame.init()
screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
pygame.display.set_caption("Глубина: последняя ветка")
clock = pygame.time.Clock()
F = pygame.font.SysFont("arial", 19)
BIG = pygame.font.SysFont("arial", 40, bold=True)
MID = pygame.font.SysFont("arial", 26, bold=True)

# ---------- звуки (синтезируются при запуске, внешних файлов нет) ----------
try:
    pygame.mixer.init(22050, -16, 1, 512)
    pygame.mixer.set_num_channels(28)
    pygame.mixer.set_reserved(4)
    SOUND_ON = True
except pygame.error:
    SOUND_ON = False
VOL = {"sfx": .6, "amb": .5}
SND = {}


def _wave(freq, dur, kind="sine", decay=6.0, noise=0.0, sweep=0.0, vol=.5):
    n, buf, ph = int(22050 * dur), array.array("h"), 0.0
    for i in range(n):
        ph += (freq + sweep * i / 22050) / 22050
        v = math.sin(ph * math.tau) if kind == "sine" else \
            ((1.0 if ph % 1 < .5 else -1.0) if kind == "square" else (ph % 1) * 2 - 1)
        v = v * (1 - noise) + random.uniform(-1, 1) * noise
        buf.append(int(max(-1, min(1, v * math.exp(-decay * i / n) * vol)) * 32000))
    return pygame.mixer.Sound(buffer=buf.tobytes())


SPECS = {  # частота, длина, форма, затухание, шум, сдвиг частоты, громкость
    "pistol": (220, .16, "saw", 9, .8, -700, .6), "rifle": (150, .2, "saw", 8, .85, -400, .7),
    "shotgun": (90, .35, "saw", 6, .95, -200, .8), "smg": (260, .08, "saw", 10, .8, -900, .5),
    "bolt": (700, .12, "square", 8, .2, -3000, .4), "swing": (0, .18, "sine", 3, 1, 0, .25),
    "hit": (140, .1, "sine", 8, .5, -200, .5), "die": (110, .4, "saw", 5, .3, -90, .5),
    "pickup": (700, .14, "sine", 4, 0, 900, .4), "click": (1500, .04, "square", 5, 0, 0, .3),
    "pick_ok": (1100, .08, "sine", 5, 0, 300, .4), "pick_break": (300, .2, "saw", 6, .9, -200, .5),
    "door": (70, .4, "saw", 4, .5, -30, .6), "craft": (500, .22, "sine", 3, 0, 700, .45),
    "reload": (320, .12, "square", 8, .3, -500, .35), "heal": (500, .4, "sine", 3, 0, 300, .45),
    "hurt": (170, .2, "saw", 6, .4, -120, .6), "boss": (50, 1.0, "saw", 3, .4, -10, .8),
    "build": (110, .25, "saw", 6, .7, -50, .6), "turret": (800, .05, "square", 8, .3, -1500, .3),
    "engine": (50, .5, "saw", 0, .15, 0, .35), "rail": (35, .5, "saw", 0, .75, 0, .35),
    "wind": (0, 2.0, "sine", 0, 1, 0, .22), "drone": (48, 1.0, "saw", 0, .1, 0, .2)}
WSND = {"Пистолет": "pistol", "Револьвер": "rifle", "Обрез": "shotgun", "Дробовик": "shotgun",
        "Автомат": "smg", "Винтовка": "rifle", "Арбалет": "bolt", "ПП": "smg"}
if SOUND_ON:
    for _n, _sp in SPECS.items():
        SND[_n] = _wave(*_sp)


def snd(name, vol=1.0):
    if SOUND_ON:
        SND[name].set_volume(min(1.0, vol * VOL["sfx"]))
        SND[name].play()


LOOPS = {}


def init_loops():
    if SOUND_ON and not LOOPS:
        for i, n in enumerate(("engine", "rail", "wind", "drone")):
            LOOPS[n] = pygame.mixer.Channel(i)
            LOOPS[n].play(SND[n], loops=-1)
            LOOPS[n].set_volume(0)


def update_loops(g):
    if not SOUND_ON:
        return
    out, sp = outside(g.pos), (abs(g.car[2]) / 400 if g.car else 0)
    rail = bool(g.car) and g.car[3] == "дрезина"
    want = {"engine": min(1, sp) * .9 if g.car and not rail else 0, "rail": min(1, sp) if rail else 0,
            "wind": .6 if out else 0, "drone": 0 if out else .5}
    for n, ch in LOOPS.items():
        ch.set_volume(want[n] * VOL["amb"])

DARK = True
ST_R, TUN, HOME = 260, 75, "Тихая"
STATIONS = {n: V(x, y) for n, x, y in (
    (HOME, 2500, 2500), ("Ржавая", 2500, 1400), ("Фонарная", 3500, 1800), ("Соляная", 3800, 2900),
    ("Котельная", 3000, 3700), ("Глухая", 1800, 3600), ("Архивная", 1200, 2700),
    ("Сортировочная", 1500, 1700), ("Обвал", 2500, 500), ("Затон", 4700, 3300), ("Тупик", 400, 3100),
    ("Депо", 700, 1500), ("Кладбище", 1500, 4800), ("Водокачка", 3000, 5000), ("Рынок", 4400, 4600))}
RING = ["Ржавая", "Фонарная", "Соляная", "Котельная", "Глухая", "Архивная", "Сортировочная"]
LINKS = [(RING[i - 1], RING[i]) for i in range(len(RING))] + [
    (HOME, "Ржавая"), (HOME, "Соляная"), (HOME, "Архивная"), ("Ржавая", "Обвал"),
    ("Соляная", "Затон"), ("Архивная", "Тупик"),
    ("Сортировочная", "Депо"), ("Депо", "Тупик"), ("Глухая", "Кладбище"), ("Кладбище", "Водокачка"),
    ("Котельная", "Водокачка"), ("Водокачка", "Рынок"), ("Затон", "Рынок")]
HOSTILE = ("Котельная", "Обвал", "Тупик", "Сортировочная", "Водокачка", "Кладбище")
# Новый большой район: кольцо с ветками (авторская схема, не копия чужой карты)
RC = V(4500, 9700)
RING_NAMES = ["Часовая", "Литейная", "Медная", "Привокзальная", "Угольная", "Светлая",
              "Кирпичная", "Мостовая", "Каменная", "Гончарная", "Лампадная", "Заводская"]
STATIONS["Развилка"], STATIONS["Узел"] = V(4450, 6250), V(RC)
for _i, _n in enumerate(RING_NAMES):
    STATIONS[_n] = RC + V(1800, 0).rotate(-90 + 30 * _i)
LINKS += [("Рынок", "Развилка"), ("Водокачка", "Развилка"), ("Развилка", RING_NAMES[0])]
LINKS += [(RING_NAMES[_i - 1], RING_NAMES[_i]) for _i in range(12)]
for _k, _i in enumerate((1, 4, 7, 10)):
    _d = V(1, 0).rotate(-90 + 30 * _i)
    _o1, _o2 = f"Застава {'АБВГ'[_k]}1", f"Застава {'АБВГ'[_k]}2"
    STATIONS[_o1], STATIONS[_o2] = RC + _d * 2750, RC + _d * 3500
    LINKS += [("Узел", RING_NAMES[_i]), (RING_NAMES[_i], _o1), (_o1, _o2)]
for _k, _i in enumerate((3, 6, 9)):
    _o = f"Застава {'ДЕЖ'[_k]}"
    STATIONS[_o] = RC + V(1, 0).rotate(-90 + 30 * _i) * 2750
    LINKS.append((RING_NAMES[_i], _o))
HOSTILE += ("Литейная", "Кирпичная", "Лампадная", "Застава А2", "Застава В2")
NEIGH = {}
for _a, _b in LINKS:
    NEIGH.setdefault(_a, []).append(_b)
    NEIGH.setdefault(_b, []).append(_a)
BLOCKERS = []
ESC = pygame.Rect(4880, 3230, 940, 140)          # эскалатор: только пешком
STREET = pygame.Rect(5750, 600, 5200, 5200)
HOUSES = [pygame.Rect(x, y, 400, 450) for x in (6050, 6900, 8300) for y in (1350, 2300, 3700)]
HOUSES += [pygame.Rect(x, y, 400, 450) for x in (9250, 10100) for y in (1350, 2300, 3700, 4600)]
HOUSES += [pygame.Rect(x, 4600, 400, 450) for x in (6050, 6900, 8300)]
WALL, OPEN = 36, set()
INNER = [h.inflate(-2 * WALL, -2 * WALL) for h in HOUSES]
DOORS = [pygame.Rect(h.centerx - 35, h.bottom - WALL - 30, 70, WALL + 60) for h in HOUSES]
DOOR_C = [V(h.centerx, h.bottom - WALL // 2) for h in HOUSES]
_rb = random.Random(5)
BOXES = []   # позиция, вид, дом, номер
for _i, _in in enumerate(INNER):
    for _j, (_dx, _dy) in enumerate(((-110, -150), (110, -150), (-125, 20), (125, 20))):
        BOXES.append((V(_in.centerx + _dx, _in.centery + _dy),
                      _rb.choice(("шкаф", "ящик", "ящик", "аптечка", "сейф")), _i, _j))
BOX_KIND = {(i, j): k for _, k, i, j in BOXES}
NPC = {"elder": V(0, -110), "bench": V(-150, 30), "trader": V(150, 30)}

# урон, задержка, магазин (0 = ближний бой), разброс, дробин, калибр, металл, цена
WEAPONS = {
    "Нож": (30, .3, 0, 0, 0, None, 0, 0),
    "Топор": (75, .8, 0, 0, 0, None, 8, 40),
    "Пистолет": (22, .35, 8, .03, 1, "9мм", 6, 30),
    "Револьвер": (55, .6, 6, .02, 1, ".44", 10, 70),
    "Обрез": (12, .5, 2, .3, 9, "12к", 10, 60),
    "Дробовик": (15, .85, 6, .18, 7, "12к", 14, 110),
    "Автомат": (18, .1, 30, .07, 1, "5.45", 22, 180),
    "Винтовка": (110, 1.1, 5, .004, 1, "7.62", 28, 240),
    "Мачете": (48, .4, 0, 0, 0, None, 6, 35),
    "Арбалет": (75, .9, 1, .01, 1, "болт", 12, 95),
    "ПП": (12, .07, 25, .1, 1, "9мм", 18, 140),
}
TYPES = ("обычные", "экспансивные", "зажигательные", "бронебойные")
TCOL = ((255, 230, 120), (255, 150, 220), (255, 120, 30), (120, 220, 255))
# hp, скорость, урон, цвет, радиус, стреляет, броня
KINDS = {
    "мутант": (50, 185, 12, (150, 50, 60), 17, False, False),
    "бегун": (30, 285, 8, (200, 90, 120), 13, False, False),
    "громила": (180, 110, 25, (110, 40, 90), 27, False, False),
    "бандит": (70, 115, 10, (170, 130, 60), 17, True, False),
    "латник": (130, 90, 13, (110, 115, 125), 20, True, True),
    "волк": (55, 265, 14, (90, 95, 110), 16, False, False),
    "Ледяной великан": (1100, 135, 35, (140, 200, 230), 50, False, True),
    "Вожак стаи": (700, 260, 22, (60, 60, 80), 34, False, False),
    "Атаман пустоши": (900, 100, 11, (140, 60, 40), 34, True, True),
    "крыса": (20, 300, 5, (120, 110, 100), 10, False, False),
    "кислотник": (60, 120, 9, (110, 190, 70), 18, True, False),
    "снежный бродяга": (95, 150, 16, (190, 205, 225), 19, False, False),
    "Королева гнезда": (1000, 120, 28, (90, 160, 60), 46, True, False),
    "Хозяин узла": (1400, 130, 30, (180, 140, 60), 48, True, True),
}
QUESTS = [("Убей врагов", "kill", 8), ("Поднимись на улицу", "street", 1), ("Захвати вражескую станцию", "station", 1),
          ("Сбей врагов машиной", "ram", 3), ("Победи босса", "boss", 1),
          ("Вскрой две двери", "door", 2), ("Найди сброс припасов", "drop", 1), ("Обыщи 5 контейнеров", "box", 5),
          ("Доедь на дрезине до Кольца", "ring", 1)]
BUILD_ORDER = ["Баррикада", "Костёр", "Турель", "Верстак", "Койка"]
BUILD_COST = {"Баррикада": {"металл": 5}, "Костёр": {"уголь": 3, "металл": 1}, "Турель": {"металл": 14, "порох": 6},
              "Верстак": {"металл": 12, "ткань": 4}, "Койка": {"ткань": 6, "металл": 4}}
CARS = {"легковая": (600, 40, 22, (170, 75, 45)), "грузовик": (420, 60, 30, (80, 110, 70)),
        "снегоход": (750, 30, 14, (60, 110, 190)), "вездеход": (520, 52, 28, (120, 120, 60)), "дрезина": (400, 46, 24, (150, 110, 50))}


def seg_dist(p, a, b):
    ab = b - a
    t = max(0, min(1, (p - a).dot(ab) / ab.length_squared())) if ab.length_squared() else 0
    return p.distance_to(a + ab * t)


def outside(p, r=0):
    return (STREET.inflate(-2 * r, -2 * r).collidepoint(p) and
            not any(h.inflate(2 * r, 2 * r).collidepoint(p) for h in HOUSES))


CIRCLES = [(c.x, c.y) for c in STATIONS.values()]
SEGMENTS = []
for _a, _b in LINKS:
    p0, p1 = STATIONS[_a], STATIONS[_b]
    d0 = p1 - p0
    SEGMENTS.append((p0.x, p0.y, d0.x, d0.y, d0.length_squared(),
                     min(p0.x, p1.x) - TUN, max(p0.x, p1.x) + TUN,
                     min(p0.y, p1.y) - TUN, max(p0.y, p1.y) + TUN))


def in_house(x, y, r):
    for i, ir in enumerate(INNER):
        if ir.left + r <= x <= ir.right - r and ir.top + r <= y <= ir.bottom - r:
            return True
        d = DOORS[i]
        if i in OPEN and d.left + r <= x <= d.right - r and d.top <= y <= d.bottom:
            return True
    return False


def house_at(p):
    return next((i for i, h in enumerate(HOUSES) if h.collidepoint(p)), None)


def walkable(p, r=0):
    x, y = p
    if x > 5750 and (outside(p, r) or in_house(x, y, r)):
        return True
    if 4880 <= x < 5820 and 3230 + r <= y < 3370 - r:
        return True
    rr = (ST_R - r) ** 2
    for cx, cy in CIRCLES:
        if (x - cx) * (x - cx) + (y - cy) * (y - cy) < rr:
            return True
    tt = (TUN - r) ** 2
    for ax, ay, dx, dy, ln, x0, x1, y0, y1 in SEGMENTS:
        if x0 <= x <= x1 and y0 <= y <= y1:
            t = ((x - ax) * dx + (y - ay) * dy) / ln
            t = 0 if t < 0 else 1 if t > 1 else t
            ex, ey = x - ax - dx * t, y - ay - dy * t
            if ex * ex + ey * ey < tt:
                return True
    return False


def safe(p):
    return (p.distance_to(STATIONS[HOME]) < ST_R + 20 or p.distance_to(STATIONS["Рынок"]) < ST_R + 20)


def move(pos, delta, r, enemy=False):
    for step in (V(delta.x, 0), V(0, delta.y)):
        n = pos + step
        if walkable(n, r) and not (enemy and (safe(n) or ESC.collidepoint(n))) and \
                not any(b.inflate(2 * r, 2 * r).collidepoint(n) for b in BLOCKERS):
            pos.update(n)


def random_point(street=None):
    while True:
        if street or (street is None and random.random() < .35):
            p = V(random.randrange(STREET.left, STREET.right), random.randrange(STREET.top, STREET.bottom))
        else:
            a, b = random.choice(LINKS)
            p = STATIONS[a].lerp(STATIONS[b], random.random())
        if walkable(p, 30) and not safe(p) and house_at(p) is None:
            return p


def snap_rail(p):
    return min(LINKS, key=lambda l: seg_dist(p, STATIONS[l[0]], STATIONS[l[1]]))


def new_draisines():
    out = []
    for a, b, t in (("Рынок", "Развилка", .35), ("Развилка", "Часовая", .5), ("Часовая", "Литейная", .5)):
        d = (STATIONS[b] - STATIONS[a]).normalize()
        out.append([STATIONS[a].lerp(STATIONS[b], t), math.atan2(d.y, d.x), 0.0, "дрезина", (a, b)])
    return out


def set_blockers(g):
    BLOCKERS[:] = []
    for b in g.built:
        if b[0] == "Баррикада":
            r = pygame.Rect(0, 0, 90 if b[2] == 0 else 28, 28 if b[2] == 0 else 90)
            r.center = (b[1].x, b[1].y)
            BLOCKERS.append(r)


class Enemy:
    def __init__(self, kind, p, base=None):
        self.kind, self.p, self.base = kind, V(p), base
        self.hp, self.cd, self.burn = KINDS[kind][0], 1.0, 0
        self.boss = KINDS[kind][0] >= 500
        self.dir = V(1, 0).rotate(random.randrange(360))


SAVE = os.path.join(os.path.expanduser("~"), ".glubina_save.json")
FIELDS = ("hp armor med kills inv guns gun atype filters filter stat quest qnum qstart").split()


def save_game(g):
    if g.hp <= 0:
        return
    data = {k: getattr(g, k, 0) for k in FIELDS}
    data.update(pos=list(g.pos), captured=list(g.captured), open=sorted(OPEN), gtime=g.gtime, has_watch=g.has_watch,
                built=[[b[0], list(b[1]), b[2]] for b in g.built],
                looted=[list(x) for x in g.looted],
                ammo=[[c, t, n] for (c, t), n in g.ammo.items()],
                cars=[[list(c[0]), c[1], c[3]] for c in g.cars],
                car=next((i for i, c in enumerate(g.cars) if c is g.car), None),
                enemies=[[e.kind, list(e.p), e.base, e.hp] for e in g.enemies],
                loot=[[list(p), k, n] for p, k, n in g.loot])
    try:
        with open(SAVE + ".tmp", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(SAVE + ".tmp", SAVE)
        g.say("Игра сохранена")
    except OSError:
        g.say("Не удалось сохранить игру")


def load_game():
    g = Game()
    try:
        with open(SAVE, encoding="utf-8") as f:
            d = json.load(f)
        for k in FIELDS:
            if k in d:
                setattr(g, k, d[k])
        g.pos, g.captured = V(d["pos"]), set(d["captured"])
        OPEN.clear()
        OPEN.update(d.get("open", []))
        g.looted = {tuple(x) for x in d.get("looted", [])}
        for k in ("отмычки", "большая аптечка", "стимулятор"):
            g.inv.setdefault(k, 0)
        g.gtime, g.has_watch = d.get("gtime", 480.0), d.get("has_watch", False)
        g.built = [[k, V(p), o, 0.0, 0.0] for k, p, o in d.get("built", [])]
        set_blockers(g)
        for q in QUESTS:
            g.stat.setdefault(q[1], 0)
        g.ammo.update({(c, t): n for c, t, n in d["ammo"]})
        g.cars = [[V(p), a, 0.0, k] for p, a, k in d["cars"]]
        if not any(c[3] == "дрезина" for c in g.cars):
            g.cars += new_draisines()
        g.car = None if d["car"] is None else g.cars[d["car"]]
        g.enemies = []
        for kind, p, base, hp in d["enemies"]:
            g.enemies.append(Enemy(kind, p, base))
            g.enemies[-1].hp = hp
        g.loot = [[V(p), k, n] for p, k, n in d["loot"]]
        if "gtime" not in d:
            g.enemies.append(Enemy("Хозяин узла", STATIONS["Узел"]))
        for st in HOSTILE:
            if st not in g.captured and not any(e.base == st for e in g.enemies):
                g.spawn_guards(st)
        g.say("Прогресс загружен")
    except FileNotFoundError:
        pass
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        try:
            os.replace(SAVE, SAVE + ".bad")   # не затираем повреждённый файл
        except OSError:
            pass
        g = Game()
        g.say("Сохранение повреждено, начата новая игра")
    return g


class Game:
    def __init__(self):
        self.pos = V(STATIONS[HOME])
        self.hp, self.armor, self.med, self.kills = 100, 0, 1, 0
        self.inv = {"металл": 8, "порох": 6, "ткань": 4, "уголь": 4, "жетоны": 50, "отмычки": 3, "большая аптечка": 0, "стимулятор": 0}
        self.ammo = {(w[5], t): 0 for w in WEAPONS.values() if w[5] for t in range(4)}
        self.ammo[("9мм", 0)] = 40
        self.guns = {"Нож": [0, 0], "Пистолет": [8, 0]}  # заряжено, тип
        self.gun, self.atype = "Пистолет", 0
        self.cool = self.reload = self.spawn = self.swing = 0
        self.filters, self.filter = 2, 60.0
        self.fx, self.qstart, self.face = [], 0, 0
        self.bullets, self.captured, self.car = [], set(), None
        self.stat = dict.fromkeys([q[1] for q in QUESTS], 0)
        self.quest, self.qnum = None, 0
        self.cars = [[V(x, y), a, 0.0, k] for x, y, a, k in (
            (5950, 3050, -1.57, "легковая"), (7750, 2000, 1.57, "грузовик"), (7750, 4600, 0, "снегоход"),
            (9000, 3100, 1.57, "вездеход"), (6200, 5300, 0, "легковая"))]
        self.enemies = [Enemy(k, p) for k, p in (("Ледяной великан", (8750, 1300)),
                        ("Вожак стаи", (8000, 4900)), ("Атаман пустоши", (8700, 3200)))]
        for s in HOSTILE:
            self.spawn_guards(s)
        self.enemies.append(Enemy("Королева гнезда", STATIONS["Депо"]))
        self.drops, self.drop_t, self.clock = [], 60, 0
        self.enemies.append(Enemy("Хозяин узла", STATIONS["Узел"]))
        self.cars += new_draisines()
        self.gtime, self.has_watch, self.show_time, self.stim = 480.0, False, 0.0, 0.0   # 20 мин реальных = 1 игровые сутки
        self.built, self.build, self.orient, self.ghost = [], None, 0, None
        self.rp, self.others = None, []
        self.loot = [self.make_loot(random_point()) for _ in range(70)]
        OPEN.clear()
        self.looted, self.lock = set(), None
        for i, ir in enumerate(INNER):   # жильцы
            for _ in range(random.choice((0, 1, 1, 2))):
                q = V(random.uniform(ir.left + 40, ir.right - 40), random.uniform(ir.top + 40, ir.bottom - 90))
                self.enemies.append(Enemy(random.choice(("бандит", "мутант", "бегун")), q))
        self.say("Староста, верстак и торговец ждут на «Тихой». Клавиша E")

    def say(self, text):
        self.msg, self.msg_t = text, 3

    def make_loot(self, p):
        kinds = ["металл", "порох", "ткань", "уголь", "жетоны", "отмычки"]
        return [V(p), random.choices(kinds, [3, 3, 3, 2, 2, 1])[0], random.randint(1, 3)]

    def supplies(self):
        cal = WEAPONS[self.gun][5] or "9мм"
        out = []
        for t, name in enumerate(TYPES):
            out.append((f"{cal} {name} x15", {"металл": 2, "порох": 2 + t}, 12 + t * 8, ("ammo", cal, t)))
        out += [("Аптечка", {"ткань": 3}, 20, ("med",)), ("Фильтр", {"ткань": 2, "уголь": 2}, 18, ("filter",)),
                ("Броня +50", {"металл": 6, "ткань": 4}, 45, ("armor",)),
                ("Отмычки x3", {"металл": 3}, 25, ("picks",))]
        return out

    def items(self, kind, page):
        if page == 2:
            cal = WEAPONS[self.gun][5] or "9мм"
            rows = [("Часы (аксессуар)", {"металл": 4, "ткань": 1}, 60, ("watch",)),
                    ("Большая аптечка", {"ткань": 6, "уголь": 2}, 40, ("big",)),
                    ("Стимулятор", {"порох": 3, "ткань": 2, "уголь": 3}, 35, ("stim",)),
                    (f"Патроны {cal} x60", {"металл": 5, "порох": 4}, 30, ("ammoN", cal)),
                    ("Фильтры x3", {"ткань": 5, "уголь": 5}, 45, ("filters3",))]
            return [(n, c if kind == "bench" else {"жетоны": pr}, a) for n, c, pr, a in rows]
        if page == 0:
            return [(n, c if kind == "bench" else {"жетоны": price}, a) for n, c, price, a in self.supplies()]
        return [(n, {"металл": w[6], "порох": w[6] // 3} if kind == "bench" else {"жетоны": w[7]}, ("gun", n))
                for n, w in WEAPONS.items() if n != "Нож"]

    def take(self, item):
        name, cost, action = item
        if action[0] == "watch" and self.has_watch:
            return self.say("Часы уже есть")
        if action[0] == "gun" and name in self.guns:
            return self.say("Уже есть")
        if any(self.inv[k] < v for k, v in cost.items()):
            return self.say("Не хватает ресурсов")
        for k, v in cost.items():
            self.inv[k] -= v
        if action[0] == "gun":
            self.guns[name] = [0, 0]
        elif action[0] == "ammo":
            self.ammo[action[1:]] += 15
        elif action[0] == "med":
            self.med += 1
        elif action[0] == "picks":
            self.inv["отмычки"] += 3
        elif action[0] == "filter":
            self.filters += 1
        elif action[0] == "watch":
            self.has_watch = True
            self.say("Часы надеты. Кнопка T показывает время")
        elif action[0] == "big":
            self.inv["большая аптечка"] += 1
        elif action[0] == "stim":
            self.inv["стимулятор"] += 1
        elif action[0] == "ammoN":
            self.ammo[(action[1], 0)] += 60
        elif action[0] == "filters3":
            self.filters += 3
        else:
            self.armor = min(100, self.armor + 50)
        snd("craft")
        if action[0] != "watch":
            self.say("Получено: " + name)

    def select(self, name):
        if name in self.guns:
            self.gun, self.reload, self.atype = name, 0, self.guns[name][1]

    def cycle_ammo(self):
        cal = WEAPONS[self.gun][5]
        if not cal:
            return
        loaded = self.guns[self.gun]
        self.ammo[(cal, loaded[1])] += loaded[0]
        self.atype = (self.atype + 1) % 4
        loaded[:] = [0, self.atype]
        self.reload = 0
        self.say("Патроны: " + TYPES[self.atype])

    def interact(self):
        if self.car:
            for a in (90, -90, 180, 0):
                q = self.car[0] + V(75, 0).rotate(a)
                if (walkable(q, 16) if self.car[3] == "дрезина" else outside(q, 16)):
                    self.pos, self.car = q, None
                    break
            return None
        home = STATIONS[HOME]
        for who, off in NPC.items():
            if self.pos.distance_to(home + off) < 70:
                if who != "elder":
                    return who
                name, key, need = QUESTS[self.qnum % len(QUESTS)]
                if self.quest is None:
                    self.quest, self.qstart = key, self.stat[key]
                    self.say("Староста: " + name)
                elif (self.stat[key] - self.qstart >= need
                      or (key == "station" and len(self.captured) == len(HOSTILE))
                      or (key == "boss" and not any(e.boss for e in self.enemies))):
                    self.inv["жетоны"] += 60
                    self.inv["металл"] += 8
                    self.quest, self.qnum = None, self.qnum + 1
                    self.say("Квест выполнен! +60 жетонов, +8 металла")
                else:
                    self.say("Староста: ещё не всё сделано")
                return None
        for b in self.built:
            if b[1].distance_to(self.pos) < 75 and b[0] in ("Верстак", "Койка"):
                if b[0] == "Верстак":
                    return "bench"
                return self.sleep()
        mk = STATIONS["Рынок"]
        if self.pos.distance_to(mk + V(-100, -60)) < 70:
            return "trader"
        if self.pos.distance_to(mk + V(100, -60)) < 70:
            if self.hp >= 99:
                self.say("Врач: вы здоровы")
            elif self.inv["жетоны"] < 10:
                self.say("Врач: нужно 10 жетонов")
            else:
                self.inv["жетоны"] -= 10
                self.hp = 100
                self.say("Врач вас подлатал")
            return None
        res = self.interact_house()
        if res:
            return "lock" if res == "lock" else None
        for car in self.cars:
            if self.pos.distance_to(car[0]) < 90:
                self.car, self.reload = car, 0
                self.say(f"{car[3]}: W/S газ, A/D руль, E выйти")

    def near_target(self):
        if self.car:
            return None
        for i, c in enumerate(DOOR_C):
            if i not in OPEN and self.pos.distance_to(c) < 85:
                return ("door", i)
        for pos, kind, i, j in BOXES:
            if (i, j) not in self.looted and self.pos.distance_to(pos) < 60:
                return ("box", i, j)

    def prompt(self):
        for b in self.built:
            if b[1].distance_to(self.pos) < 75 and b[0] in ("Верстак", "Койка"):
                return "E — верстак" if b[0] == "Верстак" else "E — спать до 8:00 и сохраниться"
        t = self.near_target()
        if not t:
            return ""
        if t[0] == "door":
            return f"E — вскрыть дверь (отмычек: {self.inv['отмычки']})"
        if BOX_KIND[t[1:]] == "сейф":
            return f"E — вскрыть сейф (отмычек: {self.inv['отмычки']})"
        return f"E — обыскать: {BOX_KIND[t[1:]]}"

    def interact_house(self):
        t = self.near_target()
        if not t:
            return None
        if t[0] == "box" and BOX_KIND[t[1:]] != "сейф":
            self.open_box(*t[1:])
            return "done"
        if self.inv["отмычки"] < 1:
            self.say("Нужна отмычка: купите у торговца или скрафтите на верстаке")
            return "done"
        level = 3 if t[0] == "box" else t[1] % 3
        self.lock = {"target": t, "pin": 0, "pos": 0.0, "dir": 1, "c": random.uniform(.2, .8),
                     "w": (.26, .19, .14, .10)[level], "speed": (.9, 1.3, 1.7, 2.0)[level],
                     "name": ("простой замок", "обычный замок", "сложный замок", "сейф")[level]}
        return "lock"

    def lock_tick(self, dt):
        l = self.lock
        l["pos"] += l["dir"] * l["speed"] * dt
        if not 0 <= l["pos"] <= 1:
            l["pos"], l["dir"] = max(0, min(1, l["pos"])), -l["dir"]

    def lock_press(self):
        l = self.lock
        if abs(l["pos"] - l["c"]) <= l["w"] / 2:
            l["pin"] += 1
            snd("pick_ok")
            l["c"] = random.uniform(.15, .85)
            if l["pin"] == 3:
                t, self.lock = l["target"], None
                if t[0] == "door":
                    OPEN.add(t[1])
                    snd("door")
                    self.stat["door"] += 1
                    self.say("Замок вскрыт!")
                else:
                    self.open_box(*t[1:])
            return
        self.inv["отмычки"] -= 1
        l["pin"], l["c"] = 0, random.uniform(.15, .85)
        self.say("Отмычка сломалась!")
        snd("pick_break")
        if self.inv["отмычки"] <= 0:
            self.lock = None
            self.say("Отмычки кончились")

    def open_box(self, i, j):
        kind, got = BOX_KIND[(i, j)], []
        self.looted.add((i, j))
        self.stat["box"] += 1

        def add(k, n):
            self.inv[k] += n
            got.append(f"{n} {k}")
        if kind == "шкаф":
            add("ткань", random.randint(2, 5))
            add("металл", random.randint(1, 3))
        elif kind == "ящик":
            add("порох", random.randint(2, 4))
            add("металл", random.randint(2, 5))
            key = random.choice(list(self.ammo))
            n = random.randint(8, 16)
            self.ammo[key] += n
            got.append(f"{n} патр. {key[0]} ({TYPES[key[1]]})")
        elif kind == "аптечка":
            self.med += random.randint(1, 2)
            self.filters += random.randint(1, 2)
            got.append("аптечки и фильтры")
        else:
            add("жетоны", random.randint(40, 90))
            add("отмычки", 2)
            free = [n for n in WEAPONS if n not in self.guns and n != "Нож"]
            if free and random.random() < .5:
                w = random.choice(free)
                self.guns[w] = [0, 0]
                got.append(w)
        self.say("Найдено: " + ", ".join(got))

    def spawn_guards(self, name):
        for i in range(6):
            self.enemies.append(Enemy("латник" if i < 2 else "бандит", STATIONS[name] + V(150, 0).rotate(i * 60), name))

    def storm(self):
        return self.clock % 240 > 175

    def hour(self):
        return self.gtime / 60 % 24

    def night(self):
        return 1 - max(0.0, min(1.0, math.sin((self.hour() - 6) / 24 * math.tau) * 1.6 + .35))

    def use_item(self, what):
        if what == "med" and self.med and self.hp < 100:
            self.med -= 1
            self.hp = min(100, self.hp + 50)
            snd("heal")
        elif what == "big" and self.inv["большая аптечка"] and self.hp < 100:
            self.inv["большая аптечка"] -= 1
            self.hp = 100
            snd("heal")
        elif what == "stim" and self.inv["стимулятор"] and self.stim <= 0:
            self.inv["стимулятор"] -= 1
            self.stim = 20
            snd("heal")
            self.say("Стимулятор: скорость +40% на 20 с")
        elif what == "filter" and self.filters:
            self.filters -= 1
            self.filter = 60.0
            snd("click")
            self.say("Фильтр заменён")
        elif what == "time":
            if self.has_watch:
                self.show_time = 5
            else:
                self.say("Нужны часы: создайте их на верстаке")

    def place(self, wpos):
        kind, cost = BUILD_ORDER[self.build], BUILD_COST[BUILD_ORDER[self.build]]
        if len(self.built) >= 40:
            return self.say("Лимит построек: 40")
        if not walkable(wpos, 20) or wpos.distance_to(self.pos) < 35:
            return self.say("Сюда строить нельзя")
        if any(self.inv[k] < v for k, v in cost.items()):
            return self.say("Не хватает: " + ", ".join(f"{k} {v}" for k, v in cost.items()))
        for k, v in cost.items():
            self.inv[k] -= v
        self.built.append([kind, V(wpos), self.orient, 0.0, 0.0])
        set_blockers(self)
        snd("build")

    def remove_built(self, wpos):
        near = [b for b in self.built if b[1].distance_to(wpos) < 70]
        if near:
            b = min(near, key=lambda b: b[1].distance_to(wpos))
            self.built.remove(b)
            for k, v in BUILD_COST[b[0]].items():
                self.inv[k] += v // 2
            set_blockers(self)
            snd("click")
            self.say("Постройка разобрана (возврат 50%)")

    def sleep(self):
        if any(e.p.distance_to(self.pos) < 600 for e in self.enemies):
            self.say("Рядом враги — не уснуть")
            return None
        nxt = self.gtime // 1440 * 1440 + 480
        self.gtime = nxt + (1440 if self.gtime % 1440 >= 480 else 0)
        self.hp = 100
        save_game(self)
        self.say("Вы выспались. Игра сохранена")
        return None

    def rail_step(self, dt, held):
        car = self.car
        if len(car) < 5:
            car.append(snap_rail(car[0]))
        a, b = car[4]
        A, B = STATIONS[a], STATIONS[b]
        d = (B - A).normalize()
        gas = (pygame.KSCAN_W in held) - (pygame.KSCAN_S in held)
        car[2] = max(-250, min(400, (car[2] + gas * 330 * dt) * (1 - .45 * dt)))
        t, length = (car[0] - A).dot(d) + car[2] * dt, A.distance_to(B)
        node = None
        if t >= length and car[2] > 0:
            node, frm, head = b, a, d
        elif t <= 0 and car[2] < 0:
            node, frm, head = a, b, -d
        if node:
            opts = [n for n in NEIGH[node] if n != frm]
            turn = (pygame.KSCAN_D in held) - (pygame.KSCAN_A in held)

            def ang(n):
                v = (STATIONS[n] - STATIONS[node]).normalize()
                return math.atan2(head.x * v.y - head.y * v.x, head.dot(v))
            car[0].update(STATIONS[node])
            if opts:
                car[4] = (node, min(opts, key=lambda n: -turn * ang(n) if turn else abs(ang(n))))
                car[2] = abs(car[2])
                if node in RING_NAMES:
                    self.stat["ring"] += 1
            else:
                car[2] = 0
        else:
            car[0].update(A + d * max(0, min(length, t)))
        a, b = car[4]
        d = (STATIONS[b] - STATIONS[a]).normalize()
        car[1] = math.atan2(d.y, d.x)
        self.pos.update(car[0])

    def hurt_remote(self, dmg):
        self.rp["hp"] -= dmg

    def update_extras(self, dt):
        for b in self.built:
            if b[0] == "Костёр" and b[1].distance_to(self.pos) < 170:
                self.hp = min(100, self.hp + 4 * dt)
            elif b[0] == "Турель":
                b[3] -= dt
                if b[3] <= 0:
                    tg = min((e for e in self.enemies if e.p.distance_to(b[1]) < 450),
                             key=lambda e: e.p.distance_to(b[1]), default=None)
                    if tg and all(walkable(b[1].lerp(tg.p, i / 8)) for i in range(9)):
                        d = tg.p - b[1]
                        b[4] = math.atan2(d.y, d.x)
                        self.bullets.append([V(b[1]), V(math.cos(b[4]), math.sin(b[4])) * 1150, 14, 1.1, True, 0, set()])
                        snd("turret", .6)
                        b[3] = .5
        self.update_remote(dt)
        rp = self.rp
        self.others = [{"pos": rp["pos"], "aim": rp["aim"], "name": "Игрок 2"}] if rp and rp["hp"] > 0 else []

    def update_remote(self, dt):
        rp = self.rp
        if not rp:
            return
        if rp["hp"] <= 0:
            rp["dead"] -= dt
            if rp["dead"] <= 0:
                rp.update(hp=100.0, pos=V(STATIONS[HOME]) + V(60, 40), dead=8.0)
            return
        rp["cool"] -= dt
        k = rp["keys"]
        d = V((pygame.KSCAN_D in k) - (pygame.KSCAN_A in k), (pygame.KSCAN_S in k) - (pygame.KSCAN_W in k))
        if d:
            move(rp["pos"], d.normalize() * (340 if pygame.KSCAN_LSHIFT in k else 240) * dt, 16)
        if safe(rp["pos"]):
            rp["hp"] = min(100, rp["hp"] + 9 * dt)
        dmg, delay, mag, spread, pellets, cal = WEAPONS[rp["gun"]][:6]
        if rp["fire"] and rp["cool"] <= 0 and not safe(rp["pos"]):
            rp["cool"] = delay
            if not mag:
                snd("swing", .7)
                for e in self.enemies:
                    to = e.p - rp["pos"]
                    if to.length() < 70 + KINDS[e.kind][4] and abs((math.atan2(to.y, to.x) - rp["aim"] + math.pi) % math.tau - math.pi) < 1.1:
                        self.damage(e, dmg, 0)
                return
            ld = rp["mags"].setdefault(rp["gun"], [0, 0])
            if ld[0]:
                snd(WSND.get(rp["gun"], "pistol"))
                for _ in range(pellets):
                    a = rp["aim"] + random.uniform(-spread, spread)
                    self.bullets.append([V(rp["pos"]), V(math.cos(a), math.sin(a)) * 1150, dmg, 1.1, True, ld[1], set()])
                ld[0] -= 1
            else:
                n = min(mag, self.ammo[(cal, rp["atype"])])
                if n:
                    self.ammo[(cal, rp["atype"])] -= n
                    ld[:] = [n, rp["atype"]]
                    rp["cool"] = 1.2
                    snd("reload")
                else:
                    rp["cool"] = .5

    def burst(self, p, color, n=6, speed=140):
        for _ in range(n):
            v = V(random.uniform(20, speed), 0).rotate(random.randrange(360))
            self.fx.append([V(p), v, random.uniform(.15, .5), color, random.randint(2, 4)])

    def damage(self, e, dmg, t):
        self.burst(e.p, TCOL[t] if t else (170, 20, 30), 5)
        snd("hit", .4)
        armored = KINDS[e.kind][6]
        if t == 1:
            dmg *= .5 if armored else 1.6
        elif armored and t != 3:
            dmg *= .5
        if t == 2:
            e.burn = 3
        e.hp -= dmg

    def hurt(self, dmg):
        snd("hurt", .6)
        blocked = min(self.armor, dmg * .6)
        self.armor -= blocked
        self.hp -= dmg - blocked

    def shoot(self, origin, angle, dmg, friendly, t=0):
        snd(WSND.get(self.gun, "pistol") if friendly else "pistol", 1 if friendly else .3)
        vel = V(math.cos(angle), math.sin(angle)) * (1150 if friendly else 500)
        self.burst(V(origin) + V(30, 0).rotate_rad(angle), (255, 200, 90), 2, 90)
        self.bullets.append([V(origin), vel, dmg, 1.1, friendly, t, set()])

    def drive(self, dt, held):
        car = self.car
        top, size = CARS[car[3]][:2]
        if car[3] == "дрезина":
            self.rail_step(dt, held)
        else:
            gas = (pygame.KSCAN_W in held) - (pygame.KSCAN_S in held)
            car[2] = max(-200, min(top, (car[2] + gas * top * .8 * dt) * (1 - .6 * dt)))
            turn = (pygame.KSCAN_D in held) - (pygame.KSCAN_A in held)
            car[1] += turn * 2.6 * dt * max(-1, min(1, car[2] / 150))
            n = car[0] + V(car[2] * dt, 0).rotate_rad(car[1])
            if outside(n, size * .7):      # на эскалатор и в метро нельзя
                car[0].update(n)
            else:
                car[2] *= -.3
            self.pos.update(car[0])
        for e in self.enemies:
            if abs(car[2]) > 150 and e.p.distance_to(car[0]) < size + KINDS[e.kind][4]:
                e.hp -= 90 if e.boss else 999
                if e.boss:
                    car[2] *= -.7
                elif e.hp <= 0:
                    self.stat["ram"] += 1

    def update(self, dt, held, aim, firing):
        d = V((pygame.KSCAN_D in held) - (pygame.KSCAN_A in held),
              (pygame.KSCAN_S in held) - (pygame.KSCAN_W in held))
        self.cool -= dt
        self.face = aim
        for f in self.fx:
            f[0] += f[1] * dt
            f[2] -= dt
        self.fx = [f for f in self.fx if f[2] > 0]
        self.swing -= dt
        self.msg_t -= dt
        self.clock += dt
        self.gtime += dt * 1.2          # 1440 игровых минут за 1200 реальных секунд
        self.show_time -= dt
        self.stim -= dt
        self.drop_t -= dt
        if self.drop_t <= 0:
            self.drop_t = 120
            if len(self.drops) < 2:
                self.drops.append(random_point(True))
                self.say("Сброс припасов на улице! Он отмечен на карте")
        for d in self.drops[:]:
            if self.pos.distance_to(d) < 45:
                self.drops.remove(d)
                self.stat["drop"] += 1
                for k in random.sample(["металл", "порох", "ткань", "уголь", "жетоны", "отмычки"], 3):
                    self.inv[k] += random.randint(3, 6)
                self.ammo[random.choice(list(self.ammo))] += 20
                self.filters += 1
                self.med += 1
                self.say("Сброс получен: ресурсы, патроны, фильтр и аптечка")
        if self.car:
            self.drive(dt, held)
            firing = False
        elif d:
            move(self.pos, d.normalize() * (340 if pygame.KSCAN_LSHIFT in held else 240) * (1.4 if self.stim > 0 else 1) * dt, 16)
        if outside(self.pos):
            if self.quest == "street":
                self.stat["street"] = self.qstart + 1
            self.filter -= dt * (2 if self.storm() else 1)
            if self.filter <= 0:
                if self.filters:
                    self.filters, self.filter = self.filters - 1, 60
                    self.say("Фильтр заменён")
                    snd("click")
                else:
                    self.filter = 0
                    self.hp -= 7 * dt
                    self.say("Нет фильтров! Вернитесь в метро")
        dmg, delay, mag, spread, pellets, cal = WEAPONS[self.gun][:6]
        loaded = self.guns[self.gun]
        if safe(self.pos):
            firing = False
            self.hp = min(100, self.hp + 9 * dt)
        if self.reload > 0:
            self.reload -= dt
            if self.reload <= 0:
                n = min(mag - loaded[0], self.ammo[(cal, self.atype)])
                loaded[0] += n
                self.ammo[(cal, self.atype)] -= n
        elif firing and self.cool <= 0:
            self.cool = delay
            if not mag:
                self.swing = .15
                snd("swing", .7)
                for e in self.enemies:
                    to = e.p - self.pos
                    if to.length() < 70 + KINDS[e.kind][4]:
                        diff = (math.atan2(to.y, to.x) - aim + math.pi) % math.tau - math.pi
                        if abs(diff) < 1.1:
                            self.damage(e, dmg, 0)
            elif loaded[0]:
                for _ in range(pellets):
                    self.shoot(self.pos, aim + random.uniform(-spread, spread), dmg, True, self.atype)
                loaded[0] -= 1
            elif self.ammo[(cal, self.atype)]:
                self.reload = 1.2
                snd("reload")
            else:
                self.say("Нет патронов этого типа (Q — сменить)")

        self.spawn -= dt
        if self.spawn <= 0 and len(self.enemies) < 90:
            p = random_point()
            if p.distance_to(self.pos) > 800:
                kinds = ["волк", "бандит", "латник", "снежный бродяга"] if outside(p) else \
                    ["мутант", "мутант", "бегун", "громила", "бандит", "крыса", "крыса", "кислотник"]
                self.enemies.append(Enemy(random.choice(kinds), p))
                self.spawn = .7

        for e in self.enemies:
            _, speed, hit, _, r, ranged, _ = KINDS[e.kind]
            if e.burn > 0:
                e.burn -= dt
                e.hp -= 14 * dt
            tgt = self.pos
            if self.rp and self.rp["hp"] > 0 and self.rp["pos"].distance_to(e.p) < self.pos.distance_to(e.p):
                tgt = self.rp["pos"]
            to = tgt - e.p
            dist = to.length()
            e.cd -= dt
            if not (1 < dist < 1500):
                continue
            if dist < 600 and not safe(tgt) and not ESC.collidepoint(tgt) and \
                    all(walkable(e.p.lerp(tgt, i / 12)) for i in range(13)):
                if dist > (260 if ranged else r + 14):
                    move(e.p, to.normalize() * speed * dt, r, True)
                if e.cd <= 0 and ranged:
                    for i in range(-2, 3) if e.boss else (0,):
                        self.shoot(e.p, math.atan2(to.y, to.x) + i * .15 + random.uniform(-.08, .08), hit, False)
                    e.cd = 1.1
                elif e.cd <= 0 and dist < r + 22:
                    if tgt is self.pos:
                        self.hurt(hit)
                    else:
                        self.hurt_remote(hit)
                    e.cd = .9
            elif not e.base and not e.boss:
                old = V(e.p)
                move(e.p, e.dir * 50 * dt, r, True)
                if old == e.p or random.random() < .005:
                    e.dir.rotate_ip(random.randrange(90, 270))

        for b in self.bullets:
            old = V(b[0])
            b[0] += b[1] * dt
            b[3] -= dt
            if not walkable(b[0]) or any(r.collidepoint(b[0]) for r in BLOCKERS):
                b[3] = 0
            elif b[4]:
                for e in self.enemies:
                    if e not in b[6] and e.hp > 0 and seg_dist(e.p, old, b[0]) < KINDS[e.kind][4] + 3:
                        self.damage(e, b[2], b[5])
                        b[6].add(e)
                        if b[5] != 3:      # бронебойные летят насквозь
                            b[3] = 0
                            break
            elif not self.car and seg_dist(self.pos, old, b[0]) < 18:
                self.hurt(b[2])
                b[3] = 0
            elif self.rp and self.rp["hp"] > 0 and seg_dist(self.rp["pos"], old, b[0]) < 18:
                self.hurt_remote(b[2])
                b[3] = 0
        self.bullets = [b for b in self.bullets if b[3] > 0]

        for e in [e for e in self.enemies if e.hp <= 0]:
            self.enemies.remove(e)
            self.burst(e.p, (130, 15, 25), 40 if e.boss else 14, 260)
            snd("boss" if e.boss else "die", .8)
            self.kills += 1
            self.stat["kill"] += 1
            self.inv["жетоны"] += 150 if e.boss else 3
            if e.boss:
                self.stat["boss"] += 1
                self.say(f"Босс повержен: {e.kind}! +150 жетонов")
            self.loot.append(self.make_loot(e.p))
            if e.base and not any(o.base == e.base for o in self.enemies):
                self.captured.add(e.base)
                self.stat["station"] += 1
                self.inv["жетоны"] += 80
                self.say(f"Станция «{e.base}» захвачена! +80 жетонов")
        for item in self.loot[:]:
            if min(self.pos.distance_to(item[0]), self.rp["pos"].distance_to(item[0]) if self.rp else 1e9) < 32:
                self.inv[item[1]] += item[2]
                self.say(f"+{item[2]} {item[1]}")
                snd("pickup", .6)
                self.loot.remove(item)
        if len(self.loot) < 50:
            self.loot.append(self.make_loot(random_point()))
        self.update_extras(dt)


@functools.lru_cache(maxsize=600)
def render(font, s, color):
    return font.render(s, True, color).convert_alpha()


def text(s, pos, color=(230, 230, 220), font=F, center=False):
    img = render(font, s, tuple(color))
    screen.blit(img, img.get_rect(center=pos) if center else pos)


def st_color(g, name):
    return (200, 60, 60) if name in HOSTILE and name not in g.captured else (90, 200, 110)


def draw_map(g, rect, labels):
    pygame.draw.rect(screen, (12, 14, 16), rect)
    k = rect.w / 13300
    pt = lambda p: V(rect.topleft) + V(p) * k
    for zone, col in ((STREET, (130, 150, 170)), (ESC, (220, 200, 80))):
        pygame.draw.rect(screen, col, (*pt(zone.topleft), zone.w * k, max(2, zone.h * k)))
    for a, b in LINKS:
        pygame.draw.line(screen, (90, 90, 80), pt(STATIONS[a]), pt(STATIONS[b]), 3)
    for name, c in STATIONS.items():
        pygame.draw.circle(screen, st_color(g, name), pt(c), max(4, ST_R * k / 2))
        if labels:
            text(name, pt(c) + V(0, -20), center=True)
    for e in g.enemies:
        if e.boss:
            pygame.draw.circle(screen, (255, 0, 0), pt(e.p), 6)
    for d in g.drops:
        pygame.draw.circle(screen, (255, 220, 80), pt(d), 5)
    pygame.draw.circle(screen, (80, 180, 255), pt(g.pos), 5)


_r = random.Random(7)
DECALS = []


def _decal_point():
    if _r.random() < .45:
        return V(_r.randrange(5750, 10950), _r.randrange(600, 5800))
    a, b = _r.choice(LINKS)
    return STATIONS[a].lerp(STATIONS[b], _r.random()) + V(_r.uniform(-120, 120), _r.uniform(-120, 120))


while len(DECALS) < 6000:
    q = _decal_point()
    if walkable(q, 8) and house_at(q) is None:
        DECALS.append((q, _r.randrange(100), _r.randrange(360)))


CHUNK = 500
DECAL_MAP, SLEEPERS = {}, {}
for item in DECALS:
    DECAL_MAP.setdefault((int(item[0].x) // CHUNK, int(item[0].y) // CHUNK), []).append(item)
for _a, _b in LINKS:
    p0, p1 = STATIONS[_a], STATIONS[_b]
    d0 = (p1 - p0).normalize()
    n0 = d0.rotate(90) * 28
    for i in range(0, int(p0.distance_to(p1)), 34):
        q = p0 + d0 * i
        SLEEPERS.setdefault((int(q.x) // CHUNK, int(q.y) // CHUNK), []).append((q - n0, q + n0))


def visible(table, cam, w, h):
    for i in range(int(cam.x - 60) // CHUNK, int(cam.x + w + 60) // CHUNK + 1):
        for j in range(int(cam.y - 60) // CHUNK, int(cam.y + h + 60) // CHUNK + 1):
            yield from table.get((i, j), ())


def pts(c, ang, seq):
    return [c + V(x, y).rotate_rad(ang) for x, y in seq]


@functools.lru_cache(maxsize=64)
def shadow_img(r):
    img = pygame.Surface((r * 3, r * 2), pygame.SRCALPHA)
    pygame.draw.ellipse(img, (0, 0, 0, 80), img.get_rect())
    return img.convert_alpha()


def shadow(p, r):
    screen.blit(shadow_img(int(r)), (p.x - r, p.y - r * .5))


def human(p, ang, body, r, mask=False, gun=30, armored=False):
    k = r / 17
    P = lambda seq: pts(p, ang, [(x * k, y * k) for x, y in seq])
    dark = [c // 2 for c in body]
    pygame.draw.polygon(screen, (60, 52, 35), P([(-20, -10), (-8, -12), (-8, 12), (-20, 10)]))
    pygame.draw.polygon(screen, body, P([(-10, -16), (5, -17), (11, -9), (11, 9), (5, 17), (-10, 16)]))
    for y in (-13, 13):
        a, b = P([(0, y), (17, y * .3)])
        pygame.draw.line(screen, dark, a, b, int(7 * k))
    if gun:
        a, b = P([(10, 3), (10 + gun, 3)])
        pygame.draw.line(screen, (25, 25, 28), a, b, int(6 * k))
    pygame.draw.circle(screen, dark, p, 10 * k)
    pygame.draw.circle(screen, (150, 160, 170) if armored else body, p, 7 * k)
    if mask:
        for c in P([(8, -4), (8, 4)]):
            pygame.draw.circle(screen, (140, 220, 230), c, 3 * k)
        pygame.draw.circle(screen, (45, 45, 45), P([(13, 0)])[0], 4 * k)


def beast(p, ang, color, r, phase, wolf):
    P = lambda seq: pts(p, ang, [(x * r, y * r) for x, y in seq])
    dark = [c // 2 for c in color]
    step = math.sin(phase) * .3
    for x, y, s in ((.5, -1.2, step), (.5, 1.2, -step), (-.7, -1.1, -step), (-.7, 1.1, step)):
        a, b = P([(x * .5, y * .4), (x + s, y)])
        pygame.draw.line(screen, dark, a, b, max(3, r // 4))
        pygame.draw.circle(screen, (220, 215, 200), b, max(2, r // 7))
    if wolf:
        pygame.draw.polygon(screen, dark, P([(-.8, -.2), (-1.8, step), (-.8, .2)]))
    pygame.draw.polygon(screen, color, P([(-1, 0), (-.6, -.7), (.5, -.6), (.9, 0), (.5, .6), (-.6, .7)]))
    for x in (-.6, -.2, .2):
        pygame.draw.polygon(screen, dark, P([(x, -.2), (x - .25, 0), (x, .2)]))
    head = P([(.95, 0)])[0]
    pygame.draw.circle(screen, color, head, r * .48)
    for y in (-1, 1):
        pygame.draw.polygon(screen, dark, P([(.85, .3 * y), (.6, .75 * y), (1.1, .42 * y)]))
        pygame.draw.circle(screen, (255, 220, 60), P([(1.2, .18 * y)])[0], max(2, r // 8))


@functools.lru_cache(maxsize=8)
def tree(v):
    img = pygame.Surface((90, 90), pygame.SRCALPHA)
    c = V(45, 45)
    pygame.draw.circle(img, (0, 0, 0, 70), c + V(12, 12), 22)
    for i in range(7):
        end = c + V(34 if i % 2 else 22, 0).rotate(v * 45 + i * 51)
        pygame.draw.line(img, (70, 52, 42), c, end, 4)
        pygame.draw.circle(img, (245, 248, 255), end, 4)
    pygame.draw.circle(img, (55, 40, 32), c, 8)
    return img.convert_alpha()


@functools.lru_cache(maxsize=2)
def storm_layer(w, h):
    img = pygame.Surface((w, h), pygame.SRCALPHA)
    img.fill((215, 225, 238, 105))
    return img.convert_alpha()


def draw_box(c, kind, looted):
    dim = .55 if looted else 1
    col = {"шкаф": (140, 100, 60), "ящик": (170, 125, 70), "сейф": (80, 85, 95), "аптечка": (235, 235, 235)}[kind]
    col = [int(v * dim) for v in col]
    size = {"шкаф": (46, 70), "ящик": (50, 38), "сейф": (46, 46), "аптечка": (42, 34)}[kind]
    rect = pygame.Rect(0, 0, *size)
    rect.center = (c.x, c.y)
    pygame.draw.rect(screen, (0, 0, 0), rect.move(5, 6))
    pygame.draw.rect(screen, col, rect, border_radius=4)
    pygame.draw.rect(screen, [v // 2 for v in col], rect, 3, border_radius=4)
    if kind == "сейф":
        pygame.draw.circle(screen, (200, 190, 100), rect.center, 9, 3)
    elif kind == "аптечка":
        pygame.draw.rect(screen, (200, 40, 40), (rect.centerx - 3, rect.y + 7, 6, 20))
        pygame.draw.rect(screen, (200, 40, 40), (rect.x + 11, rect.centery - 3, 20, 6))
    elif kind == "ящик":
        pygame.draw.line(screen, [v // 2 for v in col], rect.topleft, rect.bottomright, 3)
    else:
        pygame.draw.line(screen, [v // 2 for v in col], rect.midtop, rect.midbottom, 3)


def scenery(g, cam, w, h):
    for q, kind, a in visible(DECAL_MAP, cam, w, h):
        p = q - cam
        if not (-60 < p.x < w + 60 and -60 < p.y < h + 60):
            continue
        if outside(q):
            if kind < 6:       # мёртвое дерево
                screen.blit(tree(a // 45), (p.x - 45, p.y - 45))
            else:
                pygame.draw.ellipse(screen, (228, 236, 246) if kind % 2 else (185, 196, 212),
                                    (p.x, p.y, 8 + kind % 30, 4 + kind % 9))
        elif kind < 8:         # ящики
            pygame.draw.rect(screen, (112, 82, 48), (p.x, p.y, 24, 24))
            pygame.draw.rect(screen, (60, 42, 25), (p.x, p.y, 24, 24), 3)
            pygame.draw.line(screen, (60, 42, 25), p, p + V(22, 22), 3)
        elif kind < 30:        # трещины
            m = p + V(12, 0).rotate(a)
            pygame.draw.lines(screen, (30, 28, 27), False, [p, m, m + V(10, 0).rotate(a + 55)], 2)
        else:                  # щебень
            pygame.draw.circle(screen, (68 + kind % 24, 64 + kind % 20, 60), p, 1 + kind % 4)
    for c in STATIONS.values():    # колонны и лампы
        for i in range(8):
            p = c - cam + V(ST_R - 28, 0).rotate(i * 45 + 22)
            if -40 < p.x < w + 40 and -40 < p.y < h + 40:
                pygame.draw.circle(screen, (78, 70, 62), p, 17)
                pygame.draw.circle(screen, (112, 102, 90), p - V(3, 3), 12)
                pygame.draw.circle(screen, (255, 210, 120), p - V(3, 3), 4)


def draw_struct(k, c, o, ang, ghost=False, ok=True):
    if k == "Баррикада":
        r = pygame.Rect(0, 0, 90 if o == 0 else 28, 28 if o == 0 else 90)
        r.center = (c.x, c.y)
        pygame.draw.rect(screen, (110, 80, 50), r)
        pygame.draw.rect(screen, (60, 45, 30), r, 3)
    elif k == "Костёр":
        pygame.draw.circle(screen, (70, 70, 70), c, 22, 5)
        pygame.draw.circle(screen, (255, 140, 30), c, 13 + int(3 * math.sin(pygame.time.get_ticks() / 90)))
        pygame.draw.circle(screen, (255, 225, 100), c, 6)
    elif k == "Турель":
        pygame.draw.circle(screen, (70, 75, 85), c, 20)
        pygame.draw.circle(screen, (120, 125, 135), c, 20, 3)
        pygame.draw.line(screen, (30, 30, 35), c, c + V(30, 0).rotate_rad(ang), 8)
    elif k == "Верстак":
        pygame.draw.rect(screen, (140, 95, 55), (c.x - 32, c.y - 18, 64, 36))
        pygame.draw.rect(screen, (80, 55, 30), (c.x - 32, c.y - 18, 64, 36), 3)
        pygame.draw.line(screen, (170, 175, 185), (c.x - 14, c.y - 6), (c.x + 10, c.y + 6), 4)
    else:
        pygame.draw.rect(screen, (90, 100, 150), (c.x - 28, c.y - 16, 56, 32), border_radius=6)
        pygame.draw.rect(screen, (225, 225, 235), (c.x - 28, c.y - 16, 18, 32), border_radius=6)
    if ghost:
        pygame.draw.circle(screen, (90, 230, 120) if ok else (230, 80, 80), c, 46, 3)


def draw(g, aim):
    w, h = screen.get_size()
    cam = g.pos - V(w / 2, h / 2)
    off = (-cam.x, -cam.y)
    now = pygame.time.get_ticks() / 1000
    metro = cam.x < 5850
    if metro or cam.y < STREET.top or cam.x + w > STREET.right or cam.y + h > STREET.bottom:
        screen.fill((14, 12, 11))
    view = pygame.Rect(0, 0, w, h)
    pygame.draw.rect(screen, (205, 215, 228), STREET.move(off))   # снег
    for x in (6700, 7750, 8975, 9875):
        pygame.draw.rect(screen, (130, 138, 150), (x - 130 - cam.x, STREET.top - cam.y, 260, STREET.h))
    for hi, house in enumerate(HOUSES):
        r = house.move(off)
        if not view.colliderect(r.inflate(60, 60)):
            continue
        inside = house.collidepoint(g.pos)
        pygame.draw.rect(screen, (150, 160, 178), r.move(22, 22))
        pygame.draw.rect(screen, (112, 82, 76), r)
        for yy in range(30, r.h - 40, 70):
            for x in (r.x + 6, r.right - 24):
                lit = (yy + house.x) % 3 == 0
                pygame.draw.rect(screen, (250, 205, 110) if lit else (35, 45, 60), (x, r.y + yy, 18, 34))
        inner = INNER[hi].move(off)
        if inside:
            pygame.draw.rect(screen, (118, 90, 64), inner)
            for yy in range(inner.y, inner.bottom, 36):
                pygame.draw.line(screen, (96, 72, 52), (inner.x, yy), (inner.right, yy), 2)
            pygame.draw.rect(screen, (120, 45, 48), inner.inflate(-170, -230).move(0, 20), border_radius=10)
            for pos, kind, bi, bj in BOXES:
                if bi == hi:
                    draw_box(pos - cam, kind, (bi, bj) in g.looted)
        else:
            roof = r.inflate(-70, -50)
            pygame.draw.rect(screen, (232, 238, 248), roof, border_radius=14)
            pygame.draw.line(screen, (180, 192, 210), roof.midtop, roof.midbottom, 8)
            pygame.draw.rect(screen, (90, 70, 66), (roof.x + 40, roof.y + 50, 46, 46))
        door = pygame.Rect(DOORS[hi].x - cam.x, house.bottom - WALL - cam.y, 70, WALL)
        if hi in OPEN:
            pygame.draw.rect(screen, (30, 25, 22), door)
        else:
            pygame.draw.rect(screen, (92, 62, 40), door)
            pygame.draw.rect(screen, (50, 34, 22), door, 3)
            pygame.draw.circle(screen, (230, 200, 80), door.center, 6)
    for extra, color in ((10, (95, 80, 65)), (0, (50, 47, 45))) if metro else ():
        for a, b in LINKS:
            p, q = STATIONS[a] - cam, STATIONS[b] - cam
            side = (q - p).normalize().rotate(90) * (TUN + extra)
            pygame.draw.polygon(screen, color, [p + side, q + side, q - side, p - side])
        for c in STATIONS.values():
            pygame.draw.circle(screen, color, c - cam, ST_R + extra)
    pygame.draw.rect(screen, (80, 75, 65), ESC.move(off))
    for i in range(0, ESC.w, 40):
        x = ESC.x + (i + now * 60) % ESC.w - cam.x
        pygame.draw.line(screen, (160, 150, 110), (x, ESC.y - cam.y), (x, ESC.bottom - cam.y), 5)
    for a, b in visible(SLEEPERS, cam, w, h):
        pygame.draw.line(screen, (84, 58, 38), a - cam, b - cam, 8)
    for a, b in LINKS if metro else ():
        p, q = STATIONS[a], STATIONS[b]
        n = (q - p).normalize().rotate(90) * 18
        for side in (n, -n):
            pygame.draw.line(screen, (145, 140, 135), p + side - cam, q + side - cam, 4)
    scenery(g, cam, w, h)
    for name, c in STATIONS.items():
        pygame.draw.circle(screen, st_color(g, name), c - cam, ST_R, 3)
        text(name.upper(), c - cam + V(0, -190), (240, 200, 120), BIG, True)
    home = STATIONS[HOME] - cam
    text("МИРНАЯ ЗОНА", home + V(0, 180), (130, 230, 150), center=True)
    pygame.draw.rect(screen, (140, 95, 55), (*(home + NPC["bench"] - V(30, 18)), 60, 36))
    human(home + NPC["elder"], 1.57, (200, 165, 80), 19, gun=0)
    human(home + NPC["trader"], 1.57, (70, 140, 190), 19, gun=0)
    for who, label in (("elder", "Староста"), ("bench", "Верстак"), ("trader", "Торговец")):
        text(label + " [E]", home + NPC[who] + V(0, -34), center=True)
    mk = STATIONS["Рынок"] - cam
    text("РЫНОК · МИРНАЯ ЗОНА", mk + V(0, 190), (130, 230, 150), center=True)
    for dx, col in ((-100, (90, 150, 200)), (100, (235, 235, 235))):
        pygame.draw.rect(screen, (140, 95, 55), (mk.x + dx - 45, mk.y - 40, 90, 22))
        human(mk + V(dx, -60), 1.57, col, 19, gun=0)
    text("Торговец [E]", mk + V(-100, -100), center=True)
    text("Врач [E] 10 жетонов", mk + V(100, -100), center=True)
    colors = {"металл": (150, 170, 190), "порох": (220, 120, 50), "ткань": (190, 190, 130),
              "уголь": (20, 20, 20), "жетоны": (250, 210, 40), "отмычки": (200, 200, 90)}
    for p, kind, _ in g.loot:
        c = p - cam
        shadow(c, 10)
        gem = pts(c, pygame.time.get_ticks() / 600, [(11, 0), (0, 11), (-11, 0), (0, -11)])
        pygame.draw.polygon(screen, colors[kind], gem)
        pygame.draw.polygon(screen, (255, 255, 255), gem, 2)
    for b in g.built:
        draw_struct(b[0], b[1] - cam, b[2], b[4])
    for op in g.others:
        c = op["pos"] - cam
        shadow(c + V(6, 6), 18)
        human(c, op["aim"], (210, 150, 60), 18, False, 28)
        text(op["name"], c + V(0, -34), (255, 220, 140), center=True)
    if g.build is not None and g.ghost is not None:
        draw_struct(BUILD_ORDER[g.build], g.ghost - cam, g.orient, 0, True, walkable(g.ghost, 20))
    for d in g.drops:
        c = d - cam
        pygame.draw.circle(screen, (255, 220, 80), c, 38 + 8 * math.sin(now * 4), 3)
        pygame.draw.rect(screen, (0, 0, 0), (c.x - 10, c.y - 9, 28, 28))
        pygame.draw.rect(screen, (190, 60, 50), (c.x - 14, c.y - 14, 28, 28))
        pygame.draw.rect(screen, (250, 230, 200), (c.x - 14, c.y - 14, 28, 28), 3)
        pygame.draw.line(screen, (250, 230, 200), (c.x - 14, c.y), (c.x + 14, c.y), 3)
    for e in g.enemies:
        hp, _, _, col, r, _, armored = KINDS[e.kind]
        p = e.p - cam
        if not (-100 < p.x < screen.get_width() + 100 and -100 < p.y < screen.get_height() + 100):
            continue
        hid = house_at(e.p)
        if hid is not None and not HOUSES[hid].collidepoint(g.pos):
            continue   # жильцов не видно сквозь крышу
        to = g.pos - e.p
        ang = math.atan2(to.y, to.x) if to.length() < 600 else math.radians(e.dir.as_polar()[1])
        shadow(p + V(6, 6), r)
        if KINDS[e.kind][5] or e.kind == "Ледяной великан":
            human(p, ang, col, r, gun=28 if KINDS[e.kind][5] else 0, armored=armored)
        else:
            beast(p, ang, col, r, pygame.time.get_ticks() / 90 + e.p.x, e.kind in ("волк", "Вожак стаи"))
        if e.burn > 0:
            pygame.draw.circle(screen, (255, 140, 30), p, r + 4, 2)
        pygame.draw.rect(screen, (220, 60, 60), (p.x - r, p.y - r - 9, max(0, e.hp) / hp * r * 2, 4))
        if e.boss:
            text(e.kind, p + V(0, -r - 24), (180, 20, 20), center=True)
    for b in g.bullets:
        p = b[0] - cam
        pygame.draw.line(screen, TCOL[b[5]] if b[4] else (255, 70, 60), p, p - b[1] * .015, 3)
    for pos, ang, _, kind, *_x in g.cars:
        _, l, wd, col = CARS[kind]
        def box(a, c, dx=0):
            return [pos - cam + V(x + dx, y).rotate_rad(ang) for x, y in ((a, c), (-a, c), (-a, -c), (a, -c))]
        c = pos - cam
        shadow(c + V(8, 10), l)
        for x in (-l * .6, l * .6):
            for y in (-wd, wd):
                a, b = pts(c, ang, [(x - 9, y), (x + 9, y)])
                pygame.draw.line(screen, (20, 20, 22), a, b, 11)
        pygame.draw.polygon(screen, col, box(l, wd - 3))
        pygame.draw.polygon(screen, (30, 30, 30), box(l, wd - 3), 2)
        pygame.draw.polygon(screen, (80, 130, 160), box(l * .22, wd * .7, l * .2))
        pygame.draw.polygon(screen, [min(255, v + 40) for v in col], box(l * .25, wd * .65, -l * .2))
        for y in (-wd * .6, wd * .6):
            lamp, tail = pts(c, ang, [(l - 3, y), (-l + 3, y)])
            pygame.draw.circle(screen, (255, 245, 180), lamp, 5)
            pygame.draw.circle(screen, (220, 40, 30), tail, 4)
    if not g.car:
        me = V(w / 2, h / 2)
        mag = WEAPONS[g.gun][2]
        shadow(me + V(6, 6), 18)
        long = {"Пистолет": 16, "Револьвер": 20, "Обрез": 20, "Дробовик": 30, "Автомат": 32, "Винтовка": 44, "Арбалет": 30, "ПП": 24}
        human(me, aim, (60, 120, 170), 18, outside(g.pos), long.get(g.gun, 0), g.armor > 0)
        if not mag:
            a = aim + (g.swing * 12 - .9 if g.swing > 0 else .5)
            tip = me + V(46, 0).rotate_rad(a)
            pygame.draw.line(screen, (110, 75, 45) if g.gun == "Топор" else (215, 220, 230), me + V(14, 0).rotate_rad(a), tip, 5)
            if g.gun == "Топор":
                pygame.draw.polygon(screen, (170, 175, 185), pts(tip, a, [(-10, 0), (4, -3), (6, 14), (-12, 12)]))
    for q, _, life, color, size in g.fx:
        pygame.draw.circle(screen, color, q - cam, size * min(1, life * 4))
    if outside(g.pos):
        storm = g.storm()
        if storm:
            screen.blit(storm_layer(w, h), (0, 0))
        for i in range(160 + 260 * storm):
            pos = ((i * 137 + now * (30 + i % 40) - cam.x * .3) % w, (i * 89 + now * (60 + i % 50) - cam.y * .3) % h)
            pygame.draw.circle(screen, (255, 255, 255), pos, 1 + i % 3)


LINE, PANEL = (190, 192, 198), (16, 17, 20)


def layout(W, H):
    return max(34, int(H * .06)), max(54, int(H * .1)), max(120, int(W * .085))


def loc_name(g):
    if g.car and g.car[3] == "дрезина":
        return "Рельсы · дрезина"
    hi = house_at(g.pos)
    if hi is not None and HOUSES[hi].collidepoint(g.pos):
        return f"Дом №{hi + 1}"
    if outside(g.pos):
        return "Улица" + (" · буран" if g.storm() else "")
    if ESC.collidepoint(g.pos):
        return "Эскалатор"
    near = min(STATIONS, key=lambda n: g.pos.distance_squared_to(STATIONS[n]))
    if g.pos.distance_to(STATIONS[near]) < ST_R:
        tag = " · мирная зона" if near in (HOME, "Рынок") else " · захвачена" if near in g.captured else \
            " · вражеская" if near in HOSTILE else ""
        return near + tag
    return "Туннель"


def hud(g, W, H, s):
    top, bot, right = layout(W, H)
    vw, vh = W - right, H - top - bot
    for r in ((0, 0, W, top), (vw, top, right, vh), (0, H - bot, W, bot)):
        pygame.draw.rect(screen, PANEL, r)
        pygame.draw.rect(screen, LINE, r, 2)
    pygame.draw.rect(screen, LINE, (0, top, vw, vh), 2)
    text(loc_name(g), (vw / 2, top / 2), (240, 200, 120), MID, True)
    if g.show_time > 0 and g.has_watch:
        hh, mm = int(g.hour()), int(g.gtime % 60)
        text(f"Время {hh:02d}:{mm:02d} · день {int(g.gtime // 1440) + 1}", (W - 150, top / 2), (200, 230, 255), MID, True)
    if s.net.mode:
        text(("Хост: " if s.net.mode == "host" else "Клиент: ") + ("игрок подключён" if (g.rp or s.net.mode == "client") else "ожидание игрока"),
             (120, top / 2), (140, 230, 160), center=True)
    bw = (right - 30) // 2
    for i, (val, col) in enumerate(((g.hp, (205, 35, 45)), (g.armor, (65, 70, 200)))):
        bar = pygame.Rect(vw + 10 + i * (bw + 10), top + 10, bw, vh - 20)
        pygame.draw.rect(screen, (45, 45, 50), bar)
        fh = int(bar.h * max(0, min(100, val)) / 100)
        pygame.draw.rect(screen, col, (bar.x, bar.bottom - fh, bw, fh))
        pygame.draw.rect(screen, (140, 140, 145), bar, 2)
        text(str(int(max(0, val))), (bar.centerx, bar.bottom - 16), (255, 255, 255), center=True)
    w = WEAPONS[g.gun]
    mag, cal = w[2], w[5]
    ammo_txt = "—" if not mag else "перезарядка" if g.reload > 0 else f"{g.guns[g.gun][0]} / {g.ammo[(cal, g.atype)]}"
    cells = [("Патроны", ammo_txt, TCOL[g.atype] if mag else (200, 200, 200)),
             ("Аптечки", f"{g.med}" + (f"  (+{g.inv['большая аптечка']} больш.)" if g.inv["большая аптечка"] else ""), (235, 100, 100)),
             ("Фильтры", f"{g.filters}   ({int(g.filter)} с)", (120, 210, 230)),
             ("Оружие", f"{g.gun} · {TYPES[g.atype] if mag else 'ближний бой'}", (240, 220, 140))]
    x = 0
    for k, (title, val, col) in enumerate(cells):
        cw = int(W * (43, 38, 38, 47)[k] / 166) if k < 3 else W - x
        cell = pygame.Rect(x, H - bot, cw, bot)
        x += cw
        pygame.draw.rect(screen, LINE, cell, 2)
        text(title, (cell.x + 10, cell.y + 5), (150, 150, 158))
        text(val, (cell.x + 10, cell.y + bot * .42), col, MID)
    # поверх игрового окна
    if g.quest and not s.net.mode:
        name, key, need = QUESTS[g.qnum % len(QUESTS)]
        text(f"Квест: {name} {min(need, g.stat[key] - g.qstart)}/{need}", (14, top + 8), (240, 200, 120))
    hint = g.prompt() if s.net.mode != "client" else ""
    if hint:
        text(hint, (vw / 2, top + vh - 60), (180, 230, 255), center=True)
    if outside(g.pos) and g.storm():
        text("БУРАН: фильтры тратятся вдвое", (vw / 2, top + 30), (230, 240, 255), center=True)
    if g.build is not None:
        row = "   ".join(f"{'[' if i == g.build else ''}{i + 1}:{n}{']' if i == g.build else ''}" for i, n in enumerate(BUILD_ORDER))
        cost = ", ".join(f"{k} {v}" for k, v in BUILD_COST[BUILD_ORDER[g.build]].items())
        text(row, (vw / 2, top + vh - 118), (255, 230, 150), center=True)
        text(f"Стоимость: {cost} · ЛКМ строить · ПКМ разобрать · R повернуть · B выход", (vw / 2, top + vh - 92), (200, 200, 205), center=True)
    if g.msg_t > 0:
        text(g.msg, (vw / 2, top + vh - 34), (255, 220, 100), center=True)
    draw_map(g, pygame.Rect(vw - 190, top + 8, 180, 180), False)
    if s.fps:
        fps = clock.get_fps()
        text(f"FPS: {fps:.0f}", (vw - 100, top + 196), (120, 230, 120) if fps >= 50 else (240, 210, 80) if fps >= 30 else (240, 80, 80))
    if g.hp <= 0:
        text("ВЫ ПОГИБЛИ", (vw / 2, top + vh / 2 - 30), (230, 70, 70), BIG, True)
        text("Возрождение скоро…" if s.net.mode == "client" else "Enter — загрузить сохранение, N — новая игра",
             (vw / 2, top + vh / 2 + 25), (230, 70, 70), center=True)


def draw_inv(g, W, H):
    box = pygame.Rect(0, 0, min(W - 60, 1040), min(H - 60, 620))
    box.center = (W // 2, H // 2)
    pygame.draw.rect(screen, (24, 24, 29), box, border_radius=12)
    pygame.draw.rect(screen, LINE, box, 2, border_radius=12)
    text("ИНВЕНТАРЬ", (box.centerx, box.y + 30), (240, 200, 120), BIG, True)
    x1, x2, x3, y = box.x + 30, box.x + 340, box.x + 700, box.y + 70
    text("Предметы и ресурсы", (x1, y), (150, 150, 158))
    rows = list(g.inv.items()) + [("аптечки", g.med), ("фильтры", g.filters), ("часы", "есть" if g.has_watch else "нет")]
    for n, (k, v) in enumerate(rows):
        text(f"{k}: {v}", (x1, y + 32 + n * 28))
    text("Оружие (цифра — взять в руки)", (x2, y), (150, 150, 158))
    n = 0
    for i, name in enumerate(WEAPONS):
        if name in g.guns:
            cal, ld = WEAPONS[name][5], g.guns[name]
            line = f"{(i + 1) % 10 if i < 10 else '·'}: {name}" + (f"  [{ld[0]}]" if cal else "")
            text(line, (x2, y + 32 + n * 28), (255, 230, 150) if name == g.gun else (225, 225, 220))
            if cal and name == g.gun:
                text("   ".join(f"{TYPES[t][:4]}. {g.ammo[(cal, t)]}" for t in range(4)), (x2 + 20, y + 32 + (n + 1) * 28 - 8), (150, 150, 158))
                n += 1
            n += 1
    text("Постройки (B)", (x3, y), (150, 150, 158))
    for n, k in enumerate(BUILD_ORDER):
        text(f"{k}: " + ", ".join(f"{a} {b}" for a, b in BUILD_COST[k].items()), (x3, y + 32 + n * 28), (200, 210, 225), F)
    text("H аптечка   J большая аптечка   K стимулятор   G сменить фильтр   T часы   I закрыть",
         (box.centerx, box.bottom - 30), (190, 190, 195), center=True)


def esc_items(s):
    if s.sub == "main":
        return ["Продолжить", "Сохранить игру", "Загрузить игру", "Сетевая игра", "Настройки", "Выйти из игры"]
    if s.sub == "net":
        return ["Закрыть сеть" if s.net.mode else "Создать игру (хост)",
                "Подключиться по IP: " + s.ip + ("_" if s.typing else ""), "Назад"]
    return [f"Громкость эффектов: {int(VOL['sfx'] * 100)}%   (←/→)", f"Громкость фона: {int(VOL['amb'] * 100)}%   (←/→)",
            f"Счётчик FPS: {'вкл' if s.fps else 'выкл'}", "Назад"]


def draw_esc(s, W, H):
    veil = pygame.Surface((W, H), pygame.SRCALPHA)
    veil.fill((0, 0, 0, 175))
    screen.blit(veil, (0, 0))
    items = esc_items(s)
    text({"main": "ПАУЗА", "net": "СЕТЕВАЯ ИГРА", "set": "НАСТРОЙКИ"}[s.sub], (W / 2, H * .17), (240, 200, 120), BIG, True)
    s.rects = []
    for i, it in enumerate(items):
        r = pygame.Rect(0, 0, 620, 48)
        r.center = (W // 2, int(H * .27) + i * 58)
        s.rects.append(r)
        pygame.draw.rect(screen, (62, 62, 72) if i == s.sel else (30, 30, 36), r, border_radius=8)
        pygame.draw.rect(screen, LINE, r, 2, border_radius=8)
        text(it, r.center, (255, 255, 255) if i == s.sel else (190, 190, 195), center=True)
    if s.sub == "net":
        y = int(H * .27) + len(items) * 58 + 6
        text(f"Ваш IP в локальной сети: {local_ip()}  ·  порт {PORT} (UDP)", (W / 2, y), (180, 230, 255), center=True)
        text(s.net.status or "Хост создаёт игру, второй игрок вводит его IP. Введите IP и нажмите Enter.", (W / 2, y + 30), (200, 200, 205), center=True)


def draw_lock(g, w, h):
    l = g.lock
    box = pygame.Rect(0, 0, 640, 300)
    box.center = (w // 2, h // 2)
    pygame.draw.rect(screen, (28, 28, 32), box, border_radius=12)
    text("ВЗЛОМ ЗАМКА", (w / 2, box.y + 36), (240, 200, 120), BIG, True)
    text(l["name"], (w / 2, box.y + 76), center=True)
    for i in range(3):
        pygame.draw.circle(screen, (110, 220, 120) if i < l["pin"] else (80, 80, 88), (box.centerx + (i - 1) * 70, box.y + 120), 18)
    bar = pygame.Rect(box.x + 60, box.y + 160, 520, 36)
    pygame.draw.rect(screen, (55, 55, 62), bar, border_radius=8)
    zone = pygame.Rect(bar.x + (l["c"] - l["w"] / 2) * bar.w, bar.y, l["w"] * bar.w, bar.h)
    pygame.draw.rect(screen, (70, 170, 90), zone, border_radius=6)
    pygame.draw.rect(screen, (255, 230, 120), (bar.x + l["pos"] * bar.w - 4, bar.y - 8, 8, bar.h + 16))
    text("Пробел — зафиксировать штифт. Промах ломает отмычку. Esc — отмена", (w / 2, box.y + 232), center=True)
    text(f"Отмычек: {g.inv['отмычки']}", (w / 2, box.y + 262), (200, 200, 90), center=True)


PORT = 50505
MOVEKEYS = (pygame.KSCAN_W, pygame.KSCAN_A, pygame.KSCAN_S, pygame.KSCAN_D, pygame.KSCAN_LSHIFT)


def local_ip():
    sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sk.connect(("10.255.255.255", 1))
        return sk.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sk.close()


def pack(o):
    return zlib.compress(json.dumps(o, separators=(",", ":")).encode())


def unpack(b):
    return json.loads(zlib.decompress(b))


def new_remote():
    return {"pos": V(STATIONS[HOME]) + V(60, 40), "hp": 100.0, "aim": 0.0, "keys": set(), "fire": False,
            "gun": "Пистолет", "mags": {}, "atype": 0, "cool": 0.0, "dead": 8.0, "last_ev": 0}


def remote_event(g, rp, ev):
    cal = WEAPONS[rp["gun"]][5]
    if ev == "H" and g.med and rp["hp"] < 100:
        g.med -= 1
        rp["hp"] = min(100, rp["hp"] + 50)
    elif ev in ("R", "Q") and cal:
        ld = rp["mags"].get(rp["gun"])
        if ld:
            g.ammo[(cal, ld[1])] += ld[0]
            ld[0] = 0
        if ev == "Q":
            rp["atype"] = (rp["atype"] + 1) % 4
    elif ev.startswith("S:") and ev[2:] in g.guns:
        rp["gun"] = ev[2:]


def snapshot(g):
    rp = g.rp
    near = lambda p: p.distance_to(g.pos) < 1700 or p.distance_to(rp["pos"]) < 1700
    w = WEAPONS[rp["gun"]]
    ld = rp["mags"].get(rp["gun"], [0, 0])
    return {"t": "s", "ack": rp["last_ev"], "gt": g.gtime, "ck": g.clock, "cap": list(g.captured), "op": sorted(OPEN),
            "lt": [list(x) for x in g.looted], "dr": [[int(p.x), int(p.y)] for p in g.drops],
            "me": [rp["pos"].x, rp["pos"].y, rp["hp"], 0, g.med, g.filters, g.filter, rp["gun"], rp["atype"], ld[0],
                   g.ammo.get((w[5], rp["atype"]), 0) if w[5] else 0, g.has_watch],
            "gn": list(g.guns), "inv": g.inv, "ho": [g.pos.x, g.pos.y, g.face],
            "en": [[e.kind, int(e.p.x), int(e.p.y), int(e.hp), e.base or ""] for e in g.enemies if near(e.p)],
            "bl": [[int(b[0].x), int(b[0].y), int(b[1].x), int(b[1].y), b[4], b[5]] for b in g.bullets if near(b[0])],
            "lo": [[int(l[0].x), int(l[0].y), l[1], l[2]] for l in g.loot if near(l[0])],
            "ca": [[int(c[0].x), int(c[0].y), round(c[1], 2), c[3]] for c in g.cars],
            "bu": [[b[0], int(b[1].x), int(b[1].y), b[2], round(b[4], 2)] for b in g.built]}


class Net:
    def __init__(self):
        self.mode = self.sock = self.peer = self.tgt = None
        self.last = self.t_send = self.t_in = 0.0
        self.status, self.pending, self.eid, self.first = "", [], 0, True

    def close(self):
        if self.sock:
            self.sock.close()
        self.mode = self.sock = self.peer = self.tgt = None
        self.status, self.pending = "", []

    def start_host(self):
        self.close()
        try:
            sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sk.bind(("", PORT))
            sk.setblocking(False)
        except OSError as e:
            self.status = f"Ошибка: {e}"
            return
        self.sock, self.mode = sk, "host"
        self.status = f"Хост запущен: {local_ip()}:{PORT} — ждём игрока"

    def join(self, ip):
        self.close()
        try:
            sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sk.setblocking(False)
            sk.sendto(pack({"t": "hello"}), (ip, PORT))
        except OSError as e:
            self.status = f"Ошибка: {e}"
            return False
        self.sock, self.mode, self.peer, self.last, self.first = sk, "client", (ip, PORT), time.time(), True
        self.status = f"Подключение к {ip}…"
        return True

    def recv(self):
        out = []
        while self.sock:
            try:
                data, addr = self.sock.recvfrom(65535)
                out.append((unpack(data), addr))
            except (BlockingIOError, InterruptedError):
                break
            except OSError:
                break
            except Exception:
                continue
        return out

    def host_tick(self, g, dt):
        for m, addr in self.recv():
            if m.get("t") in ("hello", "i"):
                if self.peer is None or (addr != self.peer and time.time() - self.last > 5):
                    self.peer, g.rp = addr, new_remote()
                    g.say("Игрок подключился!")
                if addr == self.peer:
                    self.last = time.time()
                    rp = g.rp
                    if m["t"] == "i" and rp:
                        rp["keys"], rp["aim"], rp["fire"] = set(m["k"]), m["a"], m["f"]
                        for eid, ev in m["ev"]:
                            if eid > rp["last_ev"]:
                                rp["last_ev"] = eid
                                remote_event(g, rp, ev)
        if self.peer and time.time() - self.last > 5:
            self.peer, g.rp, g.others = None, None, []
            g.say("Игрок отключился")
        self.t_send += dt
        if self.peer and g.rp and self.t_send >= 1 / 15:
            self.t_send = 0
            try:
                self.sock.sendto(pack(snapshot(g)), self.peer)
            except OSError:
                pass

    def client_tick(self, g, dt, held, aim, firing):
        for m, _ in self.recv():
            if m.get("t") == "s":
                self.last = time.time()
                self.pending = [e for e in self.pending if e[0] > m["ack"]]
                self.apply(g, m)
                self.status = "Подключено"
        self.t_in += dt
        if self.t_in >= 1 / 30:
            self.t_in = 0
            try:
                self.sock.sendto(pack({"t": "i", "k": [k for k in held if k in MOVEKEYS], "a": round(aim, 3),
                                       "f": bool(firing), "ev": self.pending}), self.peer)
            except OSError:
                pass
        if self.tgt is not None:
            g.pos.update(g.pos.lerp(self.tgt, min(1.0, dt * 18)))
        return time.time() - self.last < 5

    def send_event(self, name):
        self.eid += 1
        self.pending.append((self.eid, name))

    def apply(self, g, m):
        me = m["me"]
        self.tgt = V(me[0], me[1])
        if self.first:
            g.pos.update(self.tgt)
            self.first = False
        g.hp, g.armor, g.med, g.filters, g.filter = me[2], me[3], me[4], me[5], me[6]
        g.gun, g.atype, g.has_watch = me[7], me[8], me[11]
        g.guns = {n: g.guns.get(n, [0, 0]) for n in m["gn"]}
        g.guns[g.gun] = [me[9], me[8]]
        if WEAPONS[g.gun][5]:
            g.ammo[(WEAPONS[g.gun][5], g.atype)] = me[10]
        g.inv.update(m["inv"])
        g.gtime, g.clock, g.captured = m["gt"], m["ck"], set(m["cap"])
        OPEN.clear()
        OPEN.update(m["op"])
        g.looted = {tuple(x) for x in m["lt"]}
        g.drops = [V(x, y) for x, y in m["dr"]]
        g.others = [{"pos": V(m["ho"][0], m["ho"][1]), "aim": m["ho"][2], "name": "Хост"}]
        g.enemies = []
        for kind, x, y, hp, base in m["en"]:
            e = Enemy(kind, V(x, y), base or None)
            e.hp = hp
            g.enemies.append(e)
        g.bullets = [[V(a, b), V(c, d), 0, .5, fr, t, set()] for a, b, c, d, fr, t in m["bl"]]
        g.loot = [[V(x, y), k, n] for x, y, k, n in m["lo"]]
        g.cars = [[V(x, y), a, 0.0, k] for x, y, a, k in m["ca"]]
        g.built = [[k, V(x, y), o, 0.0, a] for k, x, y, o, a in m["bu"]]
        set_blockers(g)
        g.car = None


class State:
    pass


def shutdown(s):
    if s.net.mode != "client":
        save_game(s.g)
    s.net.close()


def esc_act(s, i):
    g, net = s.g, s.net
    client = net.mode == "client"
    if s.sub == "main":
        if i == 0:
            s.menu = None
        elif i == 1 and not client:
            save_game(g)
            s.menu = None
        elif i == 2 and not client:
            s.g, s.menu = load_game(), None
        elif i == 3:
            s.sub, s.sel = "net", 0
        elif i == 4:
            s.sub, s.sel = "set", 0
        elif i == 5:
            shutdown(s)
            return True
    elif s.sub == "net":
        if i == 0:
            if net.mode:
                net.close()
                if client:
                    s.g = load_game()
            else:
                net.start_host()
        elif i == 1:
            s.typing = True
        else:
            s.sub, s.sel = "main", 3
    else:
        if i in (0, 1):
            key = "sfx" if i == 0 else "amb"
            VOL[key] = round((VOL[key] + .1) % 1.1, 1)
        elif i == 2:
            s.fps = not s.fps
        else:
            s.sub, s.sel = "main", 4
    snd("click")
    return False


def esc_key(s, k):
    n = len(esc_items(s))
    if k in (pygame.KSCAN_UP, pygame.KSCAN_W):
        s.sel = (s.sel - 1) % n
    elif k in (pygame.KSCAN_DOWN, pygame.KSCAN_S):
        s.sel = (s.sel + 1) % n
    elif s.sub == "set" and k in (pygame.KSCAN_LEFT, pygame.KSCAN_RIGHT) and s.sel < 2:
        key = "sfx" if s.sel == 0 else "amb"
        VOL[key] = round(max(0, min(1, VOL[key] + (.1 if k == pygame.KSCAN_RIGHT else -.1))), 1)
        snd("click")
    elif k in (pygame.KSCAN_RETURN, pygame.KSCAN_SPACE, pygame.KSCAN_KP_ENTER):
        return esc_act(s, s.sel)
    return False


def key_down(s, ev):
    g, k, net = s.g, ev.scancode, s.net
    client = net.mode == "client"
    if s.typing:
        if k == pygame.KSCAN_RETURN:
            s.typing = False
            if net.join(s.ip.strip()):
                s.g, s.menu = Game(), None
        elif k == pygame.KSCAN_ESCAPE:
            s.typing = False
        elif k == pygame.KSCAN_BACKSPACE:
            s.ip = s.ip[:-1]
        elif ev.unicode and ev.unicode in "0123456789." and len(s.ip) < 15:
            s.ip += ev.unicode
        return False
    if k == pygame.KSCAN_F11:
        s.full = not s.full
        set_window(s)
    elif k == pygame.KSCAN_ESCAPE:
        if s.menu == "esc" and s.sub != "main":
            s.sub, s.sel = "main", 0
        elif s.menu:
            s.menu = None
        elif g.build is not None:
            g.build = None
        else:
            s.menu, s.sub, s.sel = "esc", "main", 0
    elif s.menu == "esc":
        return esc_key(s, k)
    elif g.hp <= 0:
        if not client and k == pygame.KSCAN_RETURN:
            s.g, s.menu = load_game(), None
        elif not client and k == pygame.KSCAN_N:
            s.g, s.menu = Game(), None
    elif s.menu == "lock":
        if k == pygame.KSCAN_SPACE:
            g.lock_press()
    elif k == pygame.KSCAN_F3:
        s.fps = not s.fps
    elif k == pygame.KSCAN_F5 and not client:
        save_game(g)
    elif k == pygame.KSCAN_F9 and not client:
        s.g, s.menu = load_game(), None
    elif k == pygame.KSCAN_M and s.menu in (None, "map"):
        s.menu = None if s.menu else "map"
    elif k == pygame.KSCAN_I and s.menu in (None, "inv"):
        s.menu = None if s.menu else "inv"
    elif s.menu in ("bench", "trader"):
        num = k - pygame.KSCAN_1 if pygame.KSCAN_1 <= k <= pygame.KSCAN_0 else None
        if k == pygame.KSCAN_TAB:
            s.page = (s.page + 1) % 3
        elif k == pygame.KSCAN_E:
            s.menu = None
        elif num is not None and num < len(g.items(s.menu, s.page)):
            g.take(g.items(s.menu, s.page)[num])
    elif s.menu in (None, "inv"):
        num = k - pygame.KSCAN_1 if pygame.KSCAN_1 <= k <= pygame.KSCAN_0 else None
        if k == pygame.KSCAN_T:
            g.use_item("time")
        elif g.build is not None and s.menu is None:
            if num is not None and num < len(BUILD_ORDER):
                g.build = num
            elif k == pygame.KSCAN_R:
                g.orient = 1 - g.orient
            elif k == pygame.KSCAN_B:
                g.build = None
        elif k == pygame.KSCAN_E and s.menu is None and not client:
            s.menu, s.page = g.interact(), 0
        elif k == pygame.KSCAN_B and s.menu is None and not client and not g.car:
            g.build = 0
        elif num is not None and num < len(WEAPONS):
            name = list(WEAPONS)[num]
            if client and name in g.guns:
                net.send_event("S:" + name)
            elif not client:
                g.select(name)
        elif k == pygame.KSCAN_Q:
            net.send_event("Q") if client else g.cycle_ammo()
        elif k == pygame.KSCAN_R:
            if client:
                net.send_event("R")
            else:
                w = WEAPONS[g.gun]
                if w[2] and g.reload <= 0 and g.guns[g.gun][0] < w[2] and g.ammo[(w[5], g.atype)]:
                    g.reload = 1.2
                    snd("reload")
        elif k == pygame.KSCAN_H:
            net.send_event("H") if client else g.use_item("med")
        elif not client and k in (pygame.KSCAN_J, pygame.KSCAN_K, pygame.KSCAN_G):
            g.use_item({pygame.KSCAN_J: "big", pygame.KSCAN_K: "stim", pygame.KSCAN_G: "filter"}[k])
    return False


def mouse_down(s, ev, top, vw):
    g = s.g
    if s.menu == "esc" and ev.button == 1:
        for i, r in enumerate(s.rects):
            if r.collidepoint(ev.pos):
                s.sel = i
                return esc_act(s, i)
    elif g.build is not None and not s.menu and s.net.mode != "client" and ev.pos[1] > top and ev.pos[0] < vw and g.ghost:
        if ev.button == 1:
            g.place(g.ghost)
        elif ev.button == 3:
            g.remove_built(g.ghost)
    return False


def set_window(s):
    global screen
    s.win = pygame.display.set_mode((0, 0) if s.full else (1280, 720), pygame.FULLSCREEN if s.full else pygame.RESIZABLE)
    screen = s.win


def main():
    global screen
    s = State()
    s.win, s.g, s.menu, s.page, s.sel, s.sub = screen, load_game(), None, 0, 0, "main"
    s.ip, s.typing, s.fps, s.full, s.net, s.rects = "192.168.", False, True, True, Net(), []
    held, dark, view, timer = set(), None, None, 0
    init_loops()
    while True:
        dt = min(clock.tick(60) / 1000, .033)
        g, net, win = s.g, s.net, s.win
        W, H = win.get_size()
        top, bot, right = layout(W, H)
        vw, vh = W - right, H - top - bot
        client = net.mode == "client"
        mpos = pygame.mouse.get_pos()
        g.ghost = (g.pos - V(vw / 2, vh / 2) + V(mpos[0], mpos[1] - top)) // 10 * 10 if g.build is not None else None
        timer += dt
        if timer > 20 and not client:
            timer = 0
            save_game(g)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                shutdown(s)
                return
            if ev.type == pygame.KEYUP:
                held.discard(ev.scancode)
            elif ev.type == pygame.MOUSEWHEEL and not s.menu and g.hp > 0 and not g.car:
                if g.build is not None:
                    g.build = (g.build - ev.y) % len(BUILD_ORDER)
                else:
                    owned = [n for n in WEAPONS if n in g.guns]
                    name = owned[(owned.index(g.gun) - ev.y) % len(owned)]
                    net.send_event("S:" + name) if client else g.select(name)
            elif ev.type == pygame.MOUSEBUTTONDOWN:
                if mouse_down(s, ev, top, vw):
                    return
            elif ev.type == pygame.KEYDOWN:
                held.add(ev.scancode)
                if key_down(s, ev):
                    return
        g, net, win = s.g, s.net, s.win
        client = net.mode == "client"
        W, H = win.get_size()
        top, bot, right = layout(W, H)
        vw, vh = W - right, H - top - bot
        if s.menu == "esc":
            for i, r in enumerate(s.rects):
                if r.collidepoint(pygame.mouse.get_pos()):
                    s.sel = i
        aim = math.atan2(mpos[1] - top - vh / 2, mpos[0] - vw / 2)
        firing = pygame.mouse.get_pressed()[0] and not s.menu and g.build is None
        if s.menu == "lock":
            if g.lock is None:
                s.menu = None
            else:
                g.lock_tick(dt)
        if net.mode == "host":
            net.host_tick(g, dt)
        if client:
            if not net.client_tick(g, dt, held, aim, firing):
                net.close()
                s.g, s.menu = load_game(), None
                s.g.say("Соединение потеряно")
        elif (not s.menu or (s.menu == "esc" and net.mode)) and g.hp > 0:
            g.update(dt, held if not s.menu else set(), aim, firing)
        update_loops(g)

        if view is None or view.get_size() != (vw, vh):
            view = pygame.Surface((vw, vh))
            dark = pygame.Surface((vw, vh), pygame.SRCALPHA)
            dark.fill((0, 0, 0, 230))
            for r in range(540, 200, -20):
                pygame.draw.circle(dark, (0, 0, 0, int(230 * (r - 220) / 320)), (vw // 2, vh // 2), r)
        screen = view
        draw(g, aim)
        out = outside(g.pos)
        if DARK and not out:
            dark.set_alpha(255)
            view.blit(dark, (0, 0))
        elif out and g.night() > .05:           # ночью на улице темно
            dark.set_alpha(int(225 * g.night()))
            view.blit(dark, (0, 0))
        screen = win
        win.fill(PANEL)
        win.blit(view, (0, top))
        hud(g, W, H, s)
        if s.menu in ("bench", "trader"):
            box = pygame.Rect(0, 0, 700, 540)
            box.center = (W // 2, H // 2)
            pygame.draw.rect(screen, (30, 30, 34), box, border_radius=12)
            text(("ВЕРСТАК" if s.menu == "bench" else "ТОРГОВЕЦ") + ("  ·  " + ("припасы", "оружие", "предметы")[s.page]),
                 (W / 2, box.y + 35), font=BIG, center=True)
            for i, (name, cost, _) in enumerate(g.items(s.menu, s.page)):
                ok = all(g.inv[k] >= v for k, v in cost.items())
                need = ", ".join(f"{k} {v}" for k, v in cost.items())
                text(f"[{(i + 1) % 10}] {name}  —  {need}", (box.x + 40, box.y + 75 + i * 40),
                     (140, 230, 140) if ok else (130, 130, 130))
            text("Tab: припасы / оружие / предметы    E: закрыть", (box.x + 40, box.y + 500))
        elif s.menu == "lock" and g.lock:
            draw_lock(g, W, H)
        elif s.menu == "map":
            sq = min(W, H) - 60
            draw_map(g, pygame.Rect((W - sq) // 2, 30, sq, sq), True)
        elif s.menu == "inv":
            draw_inv(g, W, H)
        elif s.menu == "esc":
            draw_esc(s, W, H)
        pygame.display.flip()


if __name__ == "__main__":
    main()
    pygame.quit()
