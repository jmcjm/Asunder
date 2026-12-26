"""Shared parts of the OTG 1.12 -> OpenTerrainGenerator 0.6 (Minecraft 26.4.1) preset conversion.

Every rule here comes from the source of OTG 1.12.2 v5 (February 2018) on one side and of OTG 0.6 on the other.
Nothing is written into the source preset. Changes that are more than a new spelling are collected with note().
"""
import gzip
import json
import os
import re
import struct
from collections import OrderedDict, defaultdict

import client112
import materials as M

notes = defaultdict(list)


def note(cat, text):
    notes[cat].append(text)


def write_notes(path):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        for cat, lines in sorted(notes.items()):
            f.write(f'## {cat} ({len(lines)})\n')
            seen = OrderedDict()
            for l in lines:
                seen[l] = seen.get(l, 0) + 1
            for l, n in seen.items():
                f.write(l + (f'  (x{n})' if n > 1 else '') + '\n')
            f.write('\n')


# ------------------------------------------------------------------ reading

def split_args(s):
    out, depth, cur = [], 0, ''
    for c in s:
        depth += (c in '([') - (c in ')]')
        if c == ',' and depth == 0:
            out.append(cur.strip())
            cur = ''
        else:
            cur += c
    out.append(cur.strip())
    while out and out[-1] == '':
        out.pop()
    return out


def read_config(path):
    settings, funcs = OrderedDict(), []
    for raw in open(path, encoding='latin-1'):
        s = raw.strip()
        if not s or s[0] == '#':
            continue
        m = re.match(r'^([A-Za-z]\w*)\((.*)\)\s*$', s)
        if m:
            funcs.append((m.group(1), split_args(m.group(2)), s))
        elif ':' in s:
            k, v = s.split(':', 1)
            settings.setdefault(k.strip(), v.strip())
        else:
            note('dropped-lines', f'{os.path.basename(path)}: {s[:100]} -- neither a setting nor a function')
    return settings, funcs


def fmt(x):
    if isinstance(x, float):
        x = round(x, 6)
        return str(int(x)) + '.0' if x == int(x) else repr(x)
    return str(x)


def color(v):
    return '0x%06X' % client112.color(v)


def snow_line_temperature(t):
    """Keeps the 1.12 snow line. 1.12 lost 0.05 per 30 blocks above Y 64, 26.4 loses 0.05 per 40 above Y 80; snow is below 0.15."""
    line = 64 + (t - 0.15) * 600
    return t if t <= 0.15 or line > 255 else 0.15 + max(line - 80, 1) / 800


def legacy_factor(v):
    """1.12 stored volatility and fracture as an offset from 1: v+1, or 1/(|v|+1) below zero."""
    v = float(v)
    return 1.0 / (abs(v) + 1.0) if v < 0 else v + 1.0


# ------------------------------------------------------------------ mobs

MOB_IDS = {'entityhorse': 'horse', 'pigzombie': 'zombified_piglin', 'zombie_pigman': 'zombified_piglin',
           'mushroomcow': 'mooshroom', 'ozelot': 'ocelot', 'lavaslime': 'magma_cube', 'cavespider': 'cave_spider',
           'polarbear': 'polar_bear', 'witherskeleton': 'wither_skeleton', 'zombievillager': 'zombie_villager'}
MOB_KEYS = ('SpawnMonsters', 'SpawnCreatures', 'SpawnWaterCreatures', 'SpawnAmbientCreatures')
ALL_MOB_KEYS = MOB_KEYS + ('SpawnMiscCreatures', 'SpawnAxolotls', 'SpawnUndergroundWaterCreatures',
                           'SpawnWaterAmbientCreatures')


def mob_id(name):
    n = name.strip().lower()
    n = n.split(':', 1)[1] if ':' in n else n
    return 'minecraft:' + MOB_IDS.get(n, n)


def e(mob, w, lo, hi):
    return {'mob': 'minecraft:' + mob, 'weight': w, 'min': lo, 'max': hi}


# Spawn lists of the Minecraft 1.12.2 biome classes. Inheriting from the 26.4.1 biome instead would bring mobs
# that 1.12 did not have.
_FARM = [e('sheep', 12, 4, 4), e('pig', 10, 4, 4), e('chicken', 10, 4, 4), e('cow', 8, 4, 4)]
_MON = [e('spider', 100, 4, 4), e('zombie', 95, 4, 4), e('zombie_villager', 5, 1, 1), e('skeleton', 100, 4, 4),
        e('creeper', 100, 4, 4), e('slime', 100, 4, 4), e('enderman', 10, 1, 4), e('witch', 5, 1, 1)]
_DESERT = [x for x in _MON if 'zombie' not in x['mob']] + [e('zombie', 19, 4, 4), e('zombie_villager', 1, 1, 1),
                                                          e('husk', 80, 4, 4)]
_SNOW = [x for x in _MON if x['mob'] != 'minecraft:skeleton'] + [e('skeleton', 20, 4, 4), e('stray', 80, 4, 4)]
_WOLF, _RABBIT = e('wolf', 5, 4, 4), e('rabbit', 4, 2, 3)


def _v(creatures, monsters=_MON, water=(e('squid', 10, 4, 4),)):
    return {'SpawnMonsters': monsters, 'SpawnCreatures': creatures,
            'SpawnWaterCreatures': water, 'SpawnAmbientCreatures': [e('bat', 10, 8, 8)]}


_KINDS = {
    'plains': _v(_FARM + [e('horse', 5, 2, 6), e('donkey', 1, 1, 3)]),
    'desert': _v([_RABBIT], _DESERT),
    'hills': _v(_FARM + [e('llama', 5, 4, 6)]),
    'forest': _v(_FARM + [_WOLF]),
    'flower': _v(_FARM + [_RABBIT]),
    'woods': _v(_FARM),
    'taiga': _v(_FARM + [e('wolf', 8, 4, 4), _RABBIT]),
    'savanna': _v(_FARM + [e('horse', 1, 2, 6), e('donkey', 1, 1, 1)]),
    'savanna_plateau': _v(_FARM + [e('horse', 1, 2, 6), e('donkey', 1, 1, 1), e('llama', 8, 4, 4)]),
    'swamp': _v(_FARM, _MON + [e('slime', 1, 1, 1)]),
    'jungle': _v(_FARM + [e('parrot', 40, 1, 2), e('chicken', 10, 4, 4)], _MON + [e('ocelot', 2, 1, 1)]),
    'jungle_edge': _v(_FARM + [e('parrot', 40, 1, 2), e('chicken', 10, 4, 4)]),
    'snow': _v([e('rabbit', 10, 2, 3), e('polar_bear', 1, 1, 2)], _SNOW),
    'mushroom': _v([e('mooshroom', 8, 4, 8)], [], []),
    'bare': _v([]),
    'hell': {'SpawnMonsters': [e('ghast', 50, 4, 4), e('zombified_piglin', 100, 4, 4), e('magma_cube', 2, 4, 4),
                               e('enderman', 1, 4, 4)]},
    'end': {'SpawnMonsters': [e('enderman', 10, 4, 4)]},
    'void': {},
}
VANILLA_KIND = {}
for kind, names in {
    'plains': 'Plains,Sunflower Plains', 'desert': 'Desert,DesertHills,Desert M',
    'hills': 'Extreme Hills,Extreme Hills Edge,Extreme Hills+,Extreme Hills M,Extreme Hills+ M',
    'forest': 'Forest,ForestHills',
    'woods': 'Birch Forest,Birch Forest Hills,Birch Forest M,Birch Forest Hills M,Roofed Forest,Roofed Forest M',
    'flower': 'Flower Forest',
    'taiga': 'Taiga,TaigaHills,Taiga M,Cold Taiga,Cold Taiga Hills,Cold Taiga M,Mega Taiga,Mega Taiga Hills,'
             'Mega Spruce Taiga,Redwood Taiga Hills M',
    'savanna': 'Savanna,Savanna M,Savanna Plateau M', 'savanna_plateau': 'Savanna Plateau',
    'swamp': 'Swampland,Swampland M', 'jungle': 'Jungle,JungleHills,Jungle M', 'jungle_edge': 'JungleEdge,JungleEdge M',
    'snow': 'Ice Plains,Ice Mountains,Ice Plains Spikes', 'mushroom': 'MushroomIsland,MushroomIslandShore',
    'bare': 'Ocean,Deep Ocean,FrozenOcean,River,FrozenRiver,Beach,Stone Beach,Cold Beach,Mesa,Mesa Plateau,'
            'Mesa Plateau F,Mesa (Bryce),Mesa Plateau M,Mesa Plateau F M',
    # OTG looked the vanilla biome up by name, and 1.12.2 calls Mega Spruce Taiga Hills "Redwood Taiga Hills M".
    'hell': 'Hell', 'end': 'Sky', 'void': 'The Void,Mega Spruce Taiga Hills'}.items():
    for _n in names.split(','):
        VANILLA_KIND[_n] = kind


class Preset:
    def __init__(self, src, bottom):
        """bottom: True continues ores, lakes and springs below Y 0 (world from Y -64)."""
        self.src, self.bottom = src, bottom
        self.world, self.world_funcs = read_config(os.path.join(src, 'WorldConfig.ini'))
        self.biomes = OrderedDict()
        self.min_y, self.max_y = (-64, 319) if bottom else (0, 255)
        d = os.path.join(src, 'WorldBiomes')
        for f in sorted(os.listdir(d)):
            if f.endswith('.bc'):
                self.biomes[f[:-3]] = read_config(os.path.join(d, f))
        self.client = client112.Client112({n: {k.lower(): v for k, v in s.items()} for n, (s, _) in self.biomes.items()})
        self.objects = {}

    def names(self, owner, key, value):
        out, low = [], {n.lower(): n for n in self.biomes}
        for n in value.split(','):
            n = n.strip()
            if n and n.lower() not in low:
                note('unknown-biome-names', f'{owner}: {key}: "{n}" is no biome of this preset; dropped (1.12 ignored it)')
            elif n and low[n.lower()] not in out:
                out.append(low[n.lower()])
        return ', '.join(out)

    def target(self, name):
        """The biome whose id 1.12 saved in the chunk: ReplaceToBiomeName, followed to its end."""
        seen = {name}
        while True:
            t = self.biomes[name][0].get('ReplaceToBiomeName', '')
            if t not in self.biomes or t in seen:
                return name
            seen.add(t)
            name = t

    # -------------------------------------------------------------- mobs

    def mobs(self, name, seen=()):
        s = self.biomes[name][0]
        out = {k: [] for k in MOB_KEYS}
        for k in MOB_KEYS:
            for m in json.loads(s.get(k) or '[]'):
                out[k].append({'mob': mob_id(m['mob']), 'weight': m['weight'], 'min': m['min'], 'max': m['max']})
        # Without the line OTG took its default: a biome with a vanilla name inherited the vanilla list.
        parent = s.get('InheritMobsBiomeName', name if name in VANILLA_KIND else '')
        if parent and name not in seen:
            if parent in self.biomes and parent != name:
                base = self.mobs(parent, seen + (name,))
            else:
                base = _KINDS[VANILLA_KIND[parent]]
            vanilla = parent == name or parent not in self.biomes
            for k in MOB_KEYS:
                have = {m['mob'] for m in out[k]}
                # The names were compared as written, and Forge 1.12 called the horse "Horse": it is there twice.
                if vanilla and '"EntityHorse"' in s.get(k, ''):
                    have.discard('minecraft:horse')
                out[k] = out[k] + [m for m in base.get(k, []) if m['mob'] not in have]
        return out

    # -------------------------------------------------------------- ReplacedBlocks

    def replaced(self, name):
        """{26.4 block id: [state or None per Y 0..255]}: what 1.12 left in the chunk.

        1.12 v5 looked the block up by id only (data ignored), the last entry for a block and height won, and an entry
        whose target has the same id did nothing. It ran over a chunk once for each of the four populations that touch
        it, so chains (A to B, B to C) ran to their end."""
        if name in self._rb:
            return self._rb[name]
        table = {}
        for x in re.findall(r'\(([^()]*)\)', self.biomes[name][0].get('ReplacedBlocks', '')):
            a = [y.strip() for y in x.split(',')]
            fb, _ = M.parse(a[0])
            to = M.packed_of(*M.parse(a[1]))
            lo, hi = (int(a[2]), int(a[3])) if len(a) == 4 else (0, 255)
            for y in range(lo, min(hi, 255) + 1):
                table.setdefault(fb, {})[y] = to
        out = {}
        for fb, per_y in table.items():
            for y, to in per_y.items():
                bid, res = fb, None
                for _ in range(4):
                    nxt = table.get(bid, {}).get(y)
                    if nxt is None or nxt >> 4 == bid:
                        break
                    res, bid = nxt, nxt >> 4
                if res is None:
                    continue
                for meta in range(16):
                    st = M.FLAT.get((fb << 4) | meta)
                    if st is None or (st.startswith('minecraft:air') and fb):
                        continue
                    out.setdefault(st.split('[')[0], [None] * 256)[y] = M.state_of(res)
            if all(to >> 4 == fb for to in per_y.values()):
                note('replaced-blocks', f'{name}: ReplacedBlocks of block {fb} by another data value of itself did nothing in 1.12; dropped')
        for k in list(out):
            if not any(v is not None and v.split('[')[0] != k for v in out[k]):
                del out[k]
        self._rb[name] = out
        return out

    _rb = {}

    def replaced_text(self, name):
        runs = []
        for f, per_y in self.replaced(name).items():
            y = 0
            while y < 256:
                z = y
                while z + 1 < 256 and per_y[z + 1] == per_y[y]:
                    z += 1
                if per_y[y] is not None:
                    lo, hi, to = y, self.max_y if z == 255 else z, per_y[y]
                    if y == 0 and self.bottom:
                        lo = self.min_y
                    runs.append((f, to, lo, hi))
                y = z + 1
        # 0.6 takes the first matching entry, but a later entry rewrites the target of an earlier one. The results
        # above are final, so each entry has to stand after the entries that produce the block it replaces.
        order, left = [], runs
        while left:
            for r in left:
                if not any(q is not r and q[0] == r[1].split('[')[0] and q[2] <= r[3] and r[2] <= q[3] for q in left):
                    break
            else:
                raise SystemExit(f'{name}: ReplacedBlocks cannot be ordered: {left}')
            left = [q for q in left if q is not r]
            order.insert(0, r)
        order.reverse()
        for i, r in enumerate(order):
            for q in order[i + 1:]:
                assert not (r[1].split('[')[0] == q[0] and q[2] <= r[3] and r[2] <= q[3]), (name, order)
        return ','.join(f'({f},{t},{lo},{hi})' for f, t, lo, hi in order) or 'None'

    def with_replaced(self, name, ids, lo=0, hi=255):
        """Source list plus the blocks its entries have become. In 1.12 the replacement ran after the resources, in 0.6
        objects and terrain arrive already replaced, so a resource has to accept both."""
        rb, out = self.replaced(name), list(ids)
        for s in ids:
            for st in rb.get(s, [None] * 256)[max(lo, 0):min(hi, 255) + 1]:
                if st is not None and st.split('[')[0] not in out and st != 'minecraft:air':
                    out.append(st.split('[')[0])
        return out

    # -------------------------------------------------------------- resources

    PLANTS = {'allium', 'azurebluet', 'blueorchid', 'brownmushroom', 'dandelion', 'deadbush', 'doubletallgrass', 'fern',
              'largefern', 'lilac', 'orangetulip', 'oxeyedaisy', 'peony', 'pinktulip', 'poppy', 'redmushroom',
              'redtulip', 'rosebush', 'sunflower', 'tallgrass', 'whitetulip'}
    DEEP = {f'minecraft:{o}_ore': f'minecraft:deepslate_{o}_ore'
            for o in ('coal', 'iron', 'gold', 'redstone', 'diamond', 'lapis', 'emerald')}
    REACHED_BOTTOM = 12

    def top(self, hi):
        return self.max_y if int(hi) >= 255 else int(hi)

    def attempts(self, freq, rar, share):
        """Frequency and rarity for share times as many attempts."""
        want = freq * rar / 100.0 * share
        f = max(1, int(-(-want // 1)))
        return f, want / f * 100.0

    def resources(self, name):
        out = []
        for fname, a, raw in self.biomes[name][1]:
            try:
                out += self.resource(name, fname, a, raw)
            except (M.MaterialError, ValueError, IndexError) as ex:
                note('dropped-lines', f'{name}: {raw[:150]} -- {ex}')
        # OTG 1.12 laid snow and ice itself, below 0.15 at the surface; it lost up to 0.32 on the way to Y 255.
        # The pass of OTG 0.6 places nothing, so the vanilla feature does it.
        if float(self.biomes[name][0]['BiomeTemperature']) < 0.47:
            out.append('Registry(minecraft:freeze_top_layer,TOP_LAYER_MODIFICATION)')
        return out

    def plant(self, t):
        return t if t.lower() in self.PLANTS else M.persistent_leaves(M.block(t))

    def resource(self, name, fn, a, raw):
        src = lambda toks, lo=0, hi=255: ','.join(self.with_replaced(name, M.source_list(toks), int(lo), int(hi)))
        deep_lo = lambda lo: int(lo) - 64
        goes_down = lambda lo: self.bottom and int(lo) <= self.REACHED_BOTTOM
        if fn == 'Ore':
            b, size, freq, rar, lo, hi = M.block(a[0]), a[1], int(a[2]), float(a[3]), int(a[4]), int(a[5])
            out = []
            hi = min(hi, 255)
            rep = self.replaced(name).get(b.split('[')[0])
            if rep is None or not any(rep[lo:hi + 1]):
                out.append(f'Ore({b},{size},{freq},{fmt(rar)},{lo},{self.top(hi)},{src(a[6:], lo, hi)})')
            else:
                y = lo
                while y <= hi:
                    z = y
                    while z + 1 <= hi and rep[z + 1] == rep[y]:
                        z += 1
                    f, r = self.attempts(freq, rar, (z - y + 1) / (hi - lo + 1))
                    if rep[y] != 'minecraft:air':
                        out.append(f'Ore({rep[y] or b},{size},{f},{fmt(r)},{y},{self.top(z)},{src(a[6:], y, z)})')
                    y = z + 1
                note('replaced-blocks', f'{name}: {raw} split by height, ReplacedBlocks changes the ore itself')
            srcs = M.source_list(a[6:])
            if goes_down(lo) and ('minecraft:stone' in srcs):
                f, r = self.attempts(freq, rar, (8 - deep_lo(lo) + 1) / (hi - lo + 1))
                out.append(f'Ore({self.DEEP.get(b, b)},{size},{f},{fmt(r)},{deep_lo(lo)},8,minecraft:deepslate)')
            return out
        if fn == 'Vein':
            return [f'Vein({M.block(a[0])},{",".join(a[1:7])},{a[7]},{self.top(a[8])},{src(a[9:], a[7], a[8])})']
        if fn == 'UnderWaterOre':
            # 1.12: disk radius rand(Size). 0.6: rand(Size)+2. Same radii as far as they exist, and the rarity keeps the area.
            size, rar = int(a[1]), float(a[3])
            area = lambda r: sum(x * x + z * z <= r * r for x in range(-r, r + 1) for z in range(-r, r + 1))
            new = max(1, size - 2)
            old_mean = sum(area(r) for r in range(size)) / size
            new_mean = sum(area(r + 2) for r in range(new)) / new
            return [f'UnderWaterOre({M.block(a[0])},{new},{a[2]},{fmt(rar * old_mean / new_mean)},{src(a[4:])})']
        if fn == 'Liquid':
            b, freq, rar, lo, hi = M.block(a[0]), int(a[1]), float(a[2]), int(a[3]), int(a[4])
            rep = self.replaced(name).get(b, [None] * 256)
            out, y = [], lo
            while y <= min(hi, 255):
                z = y
                while z + 1 <= min(hi, 255) and rep[z + 1] == rep[y]:
                    z += 1
                if rep[y] is None:
                    f, r = (freq, rar) if (y, z) == (lo, min(hi, 255)) else self.attempts(freq, rar, (z - y + 1) / (hi - lo + 1))
                    out.append(f'Liquid({b},{f},{fmt(r)},{y},{self.top(z)},{src(a[5:], y, z)})')
                y = z + 1
            if goes_down(lo) and 'minecraft:stone' in M.source_list(a[5:]):
                f, r = self.attempts(freq, rar, (-1 - deep_lo(lo) + 1) / (hi - lo + 1))
                out.append(f'Liquid({b},{f},{fmt(r)},{deep_lo(lo)},-1,minecraft:deepslate)')
            return out
        if fn == 'SmallLake':
            b, freq, rar, lo, hi = M.block(a[0]), int(a[1]), float(a[2]), int(a[3]), int(a[4])
            out = [f'SmallLake({b},{freq},{fmt(rar)},{lo},{self.top(hi)})']
            if goes_down(lo):
                f, r = self.attempts(freq, rar, (-1 - deep_lo(lo) + 1) / (hi - lo + 1))
                out.append(f'SmallLake({b},{f},{fmt(r)},{deep_lo(lo)},-1)')
            return out
        if fn == 'UnderGroundLake':
            lo, hi = int(a[4]), int(a[5])
            # 0.6 caps the size at 25 blocks (1.12: 100).
            out = [f'UnderGroundLake({a[0]},{a[1]},{a[2]},{a[3]},{lo},{hi})']
            if goes_down(lo):
                f, r = self.attempts(int(a[2]), float(a[3]), 64 / (hi - lo + 1))
                out.append(f'UnderGroundLake({a[0]},{a[1]},{f},{fmt(r)},{deep_lo(lo)},-1)')
            return out
        if fn == 'Dungeon':
            lo, hi = int(a[2]), int(a[3])
            out = [f'Dungeon({",".join(a)})']
            if goes_down(lo):
                f, r = self.attempts(int(a[0]), float(a[1]), 64 / (hi - lo + 1))
                out.append(f'Dungeon({f},{fmt(r)},{deep_lo(lo)},-1)')
            return out
        if fn in ('Reed', 'Cactus', 'Boulder'):
            return [f'{fn}({M.block(a[0])},{a[1]},{a[2]},{a[3]},{self.top(a[4])},{src(a[5:], a[3], a[4])})']
        if fn == 'AboveWaterRes':
            return [f'AboveWaterRes({M.block(a[0])},{a[1]},{a[2]})']
        if fn == 'SurfacePatch':
            return [f'SurfacePatch({M.block(a[0])},{self.plant(a[1])},{a[2]},{self.top(a[3])},{src(a[4:], a[2], a[3])})']
        if fn == 'Well':
            b = ','.join(M.block(x) for x in a[:3])
            return [f'Well({b},{a[3]},{a[4]},{a[5]},{self.top(a[6])},{src(a[7:], a[5], a[6])})']
        if fn == 'IceSpike':
            return [f'IceSpike({M.block(a[0])},{",".join(a[1:5])},{self.top(a[5])},{src(a[6:], a[4], a[5])})']
        if fn == 'Grass':
            return [f'Grass({self.plant(a[0])},{a[1]},{a[2]},{a[3]},{src(a[4:])})']
        if fn == 'Plant':
            return [f'Plant({self.plant(a[0])},{a[1]},{a[2]},{a[3]},{self.top(a[4])},{src(a[5:], a[3], a[4])})']
        if fn == 'Vines':
            return [f'Vines({a[0]},{a[1]},{a[2]},{self.top(a[3])})']
        if fn == 'Fossil':
            return [raw]
        if fn == 'CustomObject':
            if [x.lower() for x in a] == ['useworld']:
                note('dropped-lines', 'CustomObject(UseWorld): every object says ExcludedBiomes: All, so it placed nothing')
                return []
            keep = [x for x in a if x.lower() in self.objects]
            for x in a:
                if x not in keep:
                    note('missing-objects', f'{name}: CustomObject names {x}, which the preset does not have; dropped')
            return [f'CustomObject({",".join(keep)})'] if keep else []
        if fn in ('CustomStructure', 'Tree'):
            return [raw]
        raise ValueError('unknown resource')

    # -------------------------------------------------------------- biome file

    def surface_control(self, v):
        out = []
        for p in (x.strip() for x in v.split(',') if x.strip()):
            out.append(p if re.fullmatch(r'-?\d+(\.\d+)?', p) or p in ('Mesa', 'MesaForest', 'MesaBryce') else M.block(p))
        return ', '.join(out)

    def chc(self, v):
        vals = [float(x) for x in v.split(',') if x.strip()]
        vals = (vals + [vals[-1]] * 33)[:33]
        if self.bottom:
            vals = [vals[0]] * 8 + vals + [vals[-1]] * 8
        return ', '.join(fmt(x) for x in vals)

    def visuals(self, name):
        s = self.biomes[name][0]
        low = {k.lower(): v for k, v in s.items()}
        temp, wet = float(s['BiomeTemperature']), float(s['BiomeWetness'])
        cold = snow_line_temperature(temp)
        out = {'BiomeTemperature': fmt(round(cold, 5)), 'BiomeWetness': fmt(wet)}
        cols = {}
        for k in ('SkyColor', 'WaterColor', 'GrassColor', 'FoliageColor'):
            cols[k] = client112.color(s[k])
        for k, m in (('GrassColor', 'grass'), ('FoliageColor', 'foliage')):
            if low.get(k.lower() + 'ismultiplier', '').lower() == 'true' and cols[k] != client112.WHITE:
                cols[k] = client112.multiplied(client112.colormap(m, temp, wet), cols[k])
        kind, tgt, view = self.client.view(name)
        cols.update({k: v for k, v in view.items() if isinstance(v, int)})
        drawn, rain = self.client.precipitation(name)
        if drawn == 'none' and wet > 0.0001:
            wet2 = 0.0
        elif drawn != 'none' and wet <= 0.0001:
            wet2 = rain if rain > 0.0001 else 0.5
        else:
            wet2 = wet
        if wet2 != wet or cold != temp:
            for k, m in (('GrassColor', 'grass'), ('FoliageColor', 'foliage')):
                if cols[k] == client112.WHITE:
                    cols[k] = client112.colormap(m, temp, wet)
        if wet2 != wet:
            out['BiomeWetness'] = fmt(round(wet2, 4))
            note('rain', f'{name}: BiomeWetness {fmt(wet)} -> {fmt(round(wet2, 4))}, the 1.12 client drew {drawn} there ({kind}: {tgt})')
        if kind in ('vanilla', 'otg') and tgt != name:
            note('colours', f'{name}: colours of {tgt}, the biome the 1.12 client saw')
        for k, v in cols.items():
            out[k] = '0x%06X' % v
        out['GrassColorModifier'] = view.get('GrassColorModifier') or 'None'
        return out

    def placed_as(self, name, world_key, key):
        """1.12 placed a biome as isle or border only if WorldConfig.ini listed it too; 0.6 looks at the biome alone."""
        value = self.names(name, key, self.biomes[name][0].get(key, ''))
        if value and name not in [x.strip() for x in self.world[world_key].split(',')]:
            note('no-isle-or-border', f'{name}: {key} ({value}) emptied, the biome is not in {world_key}')
            return ''
        return value

    def biome_text(self, name, extra):
        s = self.biomes[name][0]
        before = self.world['BiomeMode'] == 'BeforeGroups'
        w = OrderedDict()
        w['ConfigVersion'] = 3
        w['BiomeSize'] = s['BiomeSize']
        w['BiomeRarity'] = s['BiomeRarity']
        w['BiomeMapColor'] = color(s['BiomeColor'])
        w['IsleInBiomes'] = self.placed_as(name, 'IsleBiomes', 'IsleInBiome')
        # BiomeMode BeforeGroups used BiomeSize and BiomeRarity for isles and borders too.
        w['BiomeSizeWhenIsle'] = s['BiomeSize'] if before else s['BiomeSizeWhenIsle']
        w['BiomeRarityWhenIsle'] = s['BiomeRarity'] if before else s['BiomeRarityWhenIsle']
        w['BorderInBiomes'] = self.placed_as(name, 'BorderBiomes', 'BiomeIsBorder')
        w['NotBorderNear'] = self.names(name, 'NotBorderNear', s.get('NotBorderNear', ''))
        w['BiomeSizeWhenBorder'] = s['BiomeSize'] if before else s['BiomeSizeWhenBorder']
        w['RiverBiome'] = ''
        w['BiomeHeight'] = s['BiomeHeight']
        w['BiomeVolatility'] = s['BiomeVolatility']
        w['SmoothRadius'] = s['SmoothRadius']
        w['CustomHeightControlSmoothRadius'] = 0
        w['PeakFactor'] = fmt(float(s['MaxAverageHeight']) + 1.0)
        w['ValleyFactor'] = fmt(float(s['MaxAverageDepth']) + 1.0)
        w['Volatility1'] = fmt(legacy_factor(s['Volatility1']))
        w['Volatility2'] = fmt(legacy_factor(s['Volatility2']))
        w['VolatilityWeight1'] = fmt((float(s['VolatilityWeight1']) - 0.5) * 24.0)
        w['VolatilityWeight2'] = fmt((0.5 - float(s['VolatilityWeight2'])) * 24.0)
        w['DisableBiomeHeight'] = s['DisableBiomeHeight']
        w['CustomHeightControl'] = self.chc(s['CustomHeightControl'])
        for k in ('StoneBlock', 'SurfaceBlock', 'GroundBlock'):
            w[k] = M.block(s[k])
        w['SurfaceAndGroundControl'] = self.surface_control(s.get('SurfaceAndGroundControl', ''))
        w['ReplacedBlocks'] = self.replaced_text(name)
        w['UseWorldWaterLevel'] = 'true'
        # With UseWorldWaterLevel 1.12 took the liquids from WorldConfig.ini as well; 0.6 takes them from the biome.
        liquids = self.world if s.get('UseWorldWaterLevel', '').lower() == 'true' else s
        for k in ('WaterBlock', 'IceBlock', 'CooledLavaBlock'):
            w[k] = M.block(liquids[k])
        w.update(self.visuals(name))
        for k in ('StrongholdsEnabled', 'OceanMonumentsEnabled', 'NetherFortressesEnabled', 'VillageType', 'MineshaftType',
                  'RareBuildingType'):
            w[k] = s[k]
        w['WoodlandMansionsEnabled'] = s.get('WoodLandMansionsEnabled', 'false')
        # Until 2019 mobs spawned by the biome saved in the chunk, but the animals of a new chunk by the biome itself.
        mobs = dict(self.mobs(self.target(name)), SpawnCreatures=self.mobs(name)['SpawnCreatures'])
        for k in ALL_MOB_KEYS:
            w[k] = json.dumps(mobs.get(k, []))
        w['InheritMobsBiomeName'] = ''
        w['BiomeTags'] = s.get('BiomeDictId', '')
        w['BiomeType'] = 'OVERWORLD'
        w.update(extra(name, s))
        res = self.resources(name)
        return '\n'.join([f'{k}: {v}'.rstrip() for k, v in w.items()] + res) + '\n'

    def write_biomes(self, out, extra):
        os.makedirs(os.path.join(out, 'Biomes'), exist_ok=True)
        for name in self.biomes:
            with open(os.path.join(out, 'Biomes', name + '.bc'), 'w', encoding='utf-8', newline='\n') as f:
                f.write(self.biome_text(name, extra))


def write_ini(path, w, groups):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        for k, v in w.items():
            f.write(f'{k}: {v}'.rstrip() + '\n')
            if k == 'OldLandRarity':
                f.write(''.join(g + '\n' for g in groups))


# ------------------------------------------------------------------ objects

PIG_SPAWNER = os.path.join('Structures', 'nbt', 'Spawner', 'Pig.nbt')
DOORS = {64, 71, 193, 194, 195, 196, 197}
WALL = {2: 'north', 3: 'south', 4: 'west', 5: 'east'}
SIDES = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
POTS = {(6, 0): 'oak_sapling', (6, 1): 'spruce_sapling', (6, 2): 'birch_sapling', (6, 3): 'jungle_sapling',
        (6, 4): 'acacia_sapling', (6, 5): 'dark_oak_sapling', (31, 2): 'fern', (32, 0): 'dead_bush', (37, 0): 'dandelion',
        (38, 0): 'poppy', (38, 1): 'blue_orchid', (38, 2): 'allium', (38, 3): 'azure_bluet', (38, 4): 'red_tulip',
        (38, 5): 'orange_tulip', (38, 6): 'white_tulip', (38, 7): 'pink_tulip', (38, 8): 'oxeye_daisy',
        (39, 0): 'brown_mushroom', (40, 0): 'red_mushroom', (81, 0): 'cactus'}
# Blocks whose underside is no full face, so 1.12 drew no top face on a vine below them.
NO_FACE = re.compile(r'(air|vine|water|lava|grass|fern|bush|sapling|flower|tulip|orchid|allium|bluet|daisy|poppy|dandelion|'
                     r'lilac|peony|torch|ladder|button|lever|sign|carpet|pressure_plate|rail|cocoa|sugar_cane|cactus|cobweb|'
                     r'fence|fence_gate|wall|pane|bars|door|trapdoor|snow|lily_pad|wire|tripwire|skull|head|pot|banner|bed|'
                     r'chest|anvil|rod|stand|cauldron|hopper|table|detector|repeater|comparator|fire|wheat|carrots|potatoes|'
                     r'_mushroom|hook|cake|egg)$')


def props(state):
    if '[' not in state:
        return state, {}
    n, p = state[:-1].split('[', 1)
    return n, dict(x.split('=', 1) for x in p.split(','))


def with_props(n, p):
    return n + '[' + ','.join(f'{k}={p[k]}' for k in sorted(p)) + ']'


def spawner_nbt(mob):
    """Tile entity of a 26.4.1 spawner. Delays and ranges left out have the same defaults as in 1.12."""
    text = lambda s: struct.pack('>H', len(s)) + s.encode()
    string = lambda k, v: b'\x08' + text(k) + text(v)
    data = b'\x0a' + text('') + string('id', 'minecraft:mob_spawner') + b'\x0a' + text('SpawnData')
    data += b'\x0a' + text('entity') + string('id', mob) + b'\0\0\0'
    return gzip.compress(data, mtime=0)


def read_nbt(path):
    raw = open(path, 'rb').read()
    raw = gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw
    pos = [0]

    def take(f):
        n = struct.calcsize('>' + f)
        v = struct.unpack('>' + f, raw[pos[0]:pos[0] + n])[0]
        pos[0] += n
        return v

    def text():
        n = take('H')
        v = raw[pos[0]:pos[0] + n].decode('utf-8', 'replace')
        pos[0] += n
        return v

    def payload(t):
        if t <= 6:
            return take(' bhiqfd'[t])
        if t == 7:
            return [take('b') for _ in range(take('i'))]
        if t == 8:
            return text()
        if t == 9:
            et, n = take('b'), take('i')
            return [payload(et) for _ in range(n)]
        if t == 10:
            d = {}
            while True:
                tt = take('b')
                if tt == 0:
                    return d
                k = text()
                d[k] = payload(tt)
        return [take('i') for _ in range(take('i'))]
    t = take('b')
    text()
    return payload(t)


class Objects:
    def __init__(self, src, nbt=None):
        """nbt: folder with the converted tile entities, same paths as in src."""
        self.src, self.nbt = src, nbt
        self.files = {}
        # 1.12 kept the first file of a name; NTFS lists a folder in upper-case order.
        def walk(d):
            for n in sorted(os.listdir(os.path.join(src, d)), key=str.upper):
                rel = os.path.join(d, n)
                if os.path.isdir(os.path.join(src, rel)):
                    walk(rel)
                elif n.lower().endswith(('.bo3', '.bo2')):
                    key = n[:-4].lower()
                    if key in self.files:
                        note('duplicate-objects', f'{rel}: same name as {self.files[key]}, which 1.12 loaded; left out')
                    else:
                        self.files[key] = rel
        walk('')
        self.used_nbt = set()
        self.made_nbt = {}
        self.extend = {}     # object name -> function(list of block ids) -> list, see Preset replaced checks

    def tile(self, rel, ref):
        p = os.path.normpath(os.path.join(os.path.dirname(rel), ref))
        return p

    def place(self, tok, rel, ref=None):
        """(26.4.1 state, attached file or None) of one placed block; neighbours come later."""
        bid, meta = M.parse(tok)
        path = self.tile(rel, ref) if ref else None
        if ref and not os.path.isfile(os.path.join(self.src, path)):
            note('missing-objects', f'{rel}: tile entity {ref} does not exist; dropped')
            ref = path = None
        if bid in (18, 161) and meta is not None:
            meta &= 15
        if bid == 144:
            meta = 2 if meta is None else meta & 7
            kinds = ['skeleton_skull', 'wither_skeleton_skull', 'zombie_head', 'player_head', 'creeper_head', 'dragon_head']
            t = read_nbt(os.path.join(self.src, path)) if path else {}
            t = t if 'SkullType' in t or 'Rot' in t else next((v for v in t.values() if isinstance(v, dict)), {})
            k = kinds[t.get('SkullType', 0)]
            if meta in WALL:
                return f'minecraft:{k.replace("_skull", "_wall_skull").replace("_head", "_wall_head")}[facing={WALL[meta]}]', None
            return f'minecraft:{k}[rotation={t.get("Rot", 0) & 15}]', None
        if bid == 140:
            t = read_nbt(os.path.join(self.src, path)) if path else {}
            item = t.get('Item', 0)
            if isinstance(item, str):
                item = M.REG.get(item.replace('minecraft:', ''), 0) if item else 0
            plant = POTS.get((item, t.get('Data', 0) if item in (6, 31, 38) else 0))
            return ('minecraft:potted_' + plant if plant else 'minecraft:flower_pot'), None
        st = M.state_of(M.packed_of(bid, meta))
        if st is None:
            raise M.MaterialError('no 26.4.1 block for ' + tok)
        if ref:
            if not self.nbt or not os.path.isfile(os.path.join(self.nbt, path)):
                note('tile-entities', f'{rel}: {ref} on {st}: that block has no tile entity in 26.4.1')
                return st, None
            self.used_nbt.add(path)
        elif bid == 52:
            # A 1.12 spawner without data made pigs; in 26.4.1 it is empty.
            self.made_nbt[PIG_SPAWNER] = spawner_nbt('minecraft:pig')
            ref = os.path.relpath(PIG_SPAWNER, os.path.dirname(rel))
        return st, ref

    def neighbours(self, rel, states, kinds):
        """Properties that 1.12 worked out from the neighbours and 26.4.1 stores."""
        for (x, y, z), st in list(states.items()):
            up = states.get((x, y + 1, z))
            if kinds[(x, y, z)] in DOORS and up and kinds[(x, y + 1, z)] == kinds[(x, y, z)]:
                n, lo = props(st)
                _, hi = props(up)
                if lo.get('half') == 'lower' and hi.get('half') == 'upper':
                    both = dict(lo, hinge=hi['hinge'], powered=hi['powered'])
                    states[(x, y, z)] = with_props(n, dict(both, half='lower'))
                    states[(x, y + 1, z)] = with_props(n, dict(both, half='upper'))
            if kinds[(x, y, z)] == 175 and up and kinds[(x, y + 1, z)] == 175 and 'half=lower' in st and 'half=upper' in up:
                states[(x, y + 1, z)] = st.replace('half=lower', 'half=upper')
        reached = {p for p, st in states.items() if re.search(r'_(log|wood)(\[|$)', st)}
        front = set(reached)
        for _ in range(6):
            front = {q for x, y, z in front for q in ((x + a, y + b, z + c) for a, b, c in SIDES)
                     if q not in reached and '_leaves' in states.get(q, '')}
            reached |= front
        far = [p for p, st in states.items() if M.is_decayable_leaves(st) and p not in reached]
        for p in far:
            states[p] = M.persistent_leaves(states[p])
        if far:
            note('leaves', f'{rel}: {len(far)} leaves more than 6 blocks from a log made persistent (1.12 leaves stayed)')
        for (x, y, z), st in list(states.items()):
            if st.startswith('minecraft:vine['):
                n, p = props(st)
                above = states.get((x, y + 1, z))
                full = above is not None and not NO_FACE.search(props(above)[0]) and not (
                    ('_slab' in above and 'type=top' in above) or ('_stairs' in above and 'half=top' in above))
                states[(x, y, z)] = with_props(n, dict(p, up='true' if full else 'false'))

    def blocks_list(self, key, toks):
        good = []
        for t in toks:
            try:
                good += [x for x in M.source(t) if x not in good]
            except M.MaterialError as ex:
                note('dropped-lines', f'{key}: "{t.strip()}" in a block list -- {ex}')
        more = self.extend.get(key)
        return more(good) if more else good

    def bo3(self, rel):
        key = os.path.basename(rel)[:-4].lower()
        lines, states, kinds, where = [], {}, {}, {}
        for raw in open(os.path.join(self.src, rel), encoding='latin-1'):
            s = raw.strip()
            if not s or s[0] == '#':
                continue
            m = re.match(r'^(\w+)\((.*)\)$', s)
            if m and m.group(1) == 'Block':
                a = split_args(m.group(2))
                pos = tuple(int(v) for v in a[:3])
                ref = a[4] if len(a) > 4 else None
                try:
                    st, ref = self.place(a[3], rel, ref)
                except M.MaterialError as ex:
                    note('dropped-lines', f'{rel}: {s[:100]} -- {ex}')
                    continue
                if pos in where:
                    lines[where[pos]] = ('T', f'Block({pos[0]},{pos[1]},{pos[2]},{states[pos]})')
                states[pos], kinds[pos], where[pos] = st, M.parse(a[3])[0], len(lines)
                lines.append(('B', pos, ref))
            elif m and m.group(1) == 'RandomBlock':
                a, out, i, ok = split_args(m.group(2)), [], 3, True
                while i < len(a):
                    ref = a[i + 1] if i + 1 < len(a) and a[i + 1].lower().endswith('.nbt') else None
                    j = i + (2 if ref else 1)
                    if j >= len(a):
                        ok = False
                        break
                    try:
                        st, ref = self.place(a[i], rel, ref)
                    except M.MaterialError as ex:
                        note('dropped-lines', f'{rel}: {s[:100]} -- {ex}')
                        ok = False
                        break
                    out += [M.persistent_leaves(st)] + ([ref] if ref else []) + [a[j]]
                    i = j + 1
                if ok and out:
                    lines.append(('T', f'RandomBlock({",".join(a[:3] + out)})'))
                elif not ok:
                    note('dropped-lines', f'{rel}: {s[:100]} -- broken RandomBlock')
            elif m and m.group(1) in ('BlockCheck', 'BlockCheckNot'):
                a = split_args(m.group(2))
                ids = self.blocks_list(key, a[3:])
                if ids:
                    lines.append(('T', f'{m.group(1)}({",".join(a[:3] + ids)})'))
            elif m and m.group(1).lower() in ('weightedbranch', 'branch', 'lightcheck'):
                fn = {'weightedbranch': 'WeightedBranch', 'branch': 'Branch', 'lightcheck': 'LightCheck'}[m.group(1).lower()]
                lines.append(('T', f'{fn}({m.group(2)})'))
            elif re.match(r'^[A-Za-z]\w*\s*:', s):
                k, v = (x.strip() for x in s.split(':', 1))
                if k in ('SourceBlocks', 'ExtrudeThroughBlocks'):
                    ids = self.blocks_list(key if k == 'SourceBlocks' else '', [t for t in v.split(',') if t.strip()])
                    if not ids:
                        continue
                    v = ','.join(ids)
                elif k == 'SettingsMode':
                    v = 'WriteDisable'
                lines.append(('T', f'{k}: {v}'.rstrip()))
            else:
                note('dropped-lines', f'{rel}: {s[:100]} -- no complete line; 1.12 could not read it')
        self.neighbours(rel, states, kinds)
        out = []
        for l in lines:
            if l[0] == 'T':
                out.append(l[1])
            else:
                x, y, z = l[1]
                out.append(f'Block({x},{y},{z},{states[l[1]]}{"," + l[2] if l[2] else ""})')
        return out

    def bo2(self, rel):
        key = os.path.basename(rel)[:-4].lower()
        head, states, kinds, tail, data = [], {}, {}, {}, False
        for raw in open(os.path.join(self.src, rel), encoding='latin-1'):
            s = raw.strip()
            if not s or s[0] == '#':
                continue
            if s.startswith('['):
                data = s == '[DATA]'
                if not data:
                    head.append(s)
                continue
            if not data:
                k, v = s.split('=', 1)
                if k in ('spawnOnBlockType', 'collisionBlockType'):
                    v = ','.join(self.blocks_list(key, v.split(',')))
                head.append(f'{k}={v}')
                continue
            c, tok = s.split(':', 1)
            tok, _, branch = tok.partition('#')
            x, z, y = (int(v) for v in c.split(','))
            try:
                states[(x, y, z)], _ = self.place(tok, rel)
                kinds[(x, y, z)] = M.parse(tok)[0]
                tail[(x, y, z)] = '#' + branch if branch else ''
            except M.MaterialError as ex:
                note('dropped-lines', f'{rel}: {s[:100]} -- {ex}')
        self.neighbours(rel, states, kinds)
        return head + ['[DATA]'] + [f'{x},{z},{y}:{st}{tail[(x, y, z)]}' for (x, y, z), st in states.items()]

    def write(self, out):
        for rel in self.files.values():
            lines = self.bo3(rel) if rel.lower().endswith('.bo3') else self.bo2(rel)
            p = os.path.join(out, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'w', encoding='utf-8', newline='\n') as f:
                f.write('\n'.join(lines) + '\n')
        for rel in sorted(self.used_nbt):
            p = os.path.join(out, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(os.path.join(self.nbt, rel), 'rb') as f, open(p, 'wb') as g:
                g.write(f.read())
        for rel, data in self.made_nbt.items():
            p = os.path.join(out, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'wb') as f:
                f.write(data)
