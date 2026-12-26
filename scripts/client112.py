"""What the OTG 1.12 client drew for a biome's colours, written as 26.4 settings.

These presets were made with OTG of 2017 and early 2018 (up to v6, source dde990927). A biome with ReplaceToBiomeName was
saved under the id of its target (ServerConfigProvider.indexSettings), so the client only ever saw the target. OTG
registered its own biome under every id, the vanilla ones too, so a biome with a vanilla name was drawn with the
colours, temperature and wetness of its own config (BiomeColorsListener). Only Hell, Sky and The Void stayed the biomes
of the game. Since v7 (2019) a biome with a vanilla name is the biome of the game; that rule does not apply here.

settings: {biome name: {lower-case key: value text}} of the 1.12 source.
"""
import os
import struct
import subprocess
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
WHITE = 0xFFFFFF


def _table(name):
    with open(os.path.join(DATA, name), encoding='utf-8') as f:
        return [l.rstrip('\n').split('\t') for l in f if l.strip() and not l.startswith('#')]


DEFAULTS = {r[0]: r[1] for r in _table('default-biomes-1.12.tsv')}     # case-sensitive switch in 1.12
# registry name -> (temperature, rainfall, water multiplier, rain enabled, snow enabled), from the 1.12.2 jar
VANILLA = {r[1]: (float(r[2]), float(r[3]), int(r[4], 16) if r[4] else WHITE, 'norain' not in r[5], 'snow' in r[5])
           for r in _table('vanilla-biomes-1.12.2.tsv')}
COLORMAPS = {}
# OTG gave these two names the swamp colours of the game, whatever the config says.
SWAMP = {'Swampland', 'Swampland M'}
GAME_BIOMES = {'Hell', 'Sky', 'The Void'}
# 1.12 multiplied the blue water texture by WaterColor; 26.4 tints a grey texture with an absolute colour and draws
# 0xFFFFFF as 0x3F76E4. So a 1.12 multiplier M becomes 0x3F76E4 scaled per channel by M.
WATER_DEFAULT = 0x3F76E4
SWAMP_GRASS_FOLIAGE = 0x6A7039


def f32(x):
    return struct.unpack('f', struct.pack('f', x))[0]


def color(text):
    t = text.strip()
    if t.startswith('#'):
        return int(t[1:], 16)
    if t.lower().startswith('0x'):
        return int(t[2:], 16)
    return int(t)


def water264(mult):
    out = 0
    for sh in (16, 8, 0):
        out |= ((WATER_DEFAULT >> sh & 255) * (mult >> sh & 255) // 255) << sh
    return out


def colormap(kind, temp, rain):
    """ColorizerGrass/ColorizerFoliage: temperature and rainfall clamped to 0..1, rainfall times temperature."""
    if kind not in COLORMAPS:
        # Mojang's textures are not kept here; they are read from a 1.12.2 client jar and decoded by ImageMagick.
        jar = os.environ.get('MC1122_JAR') or 'missing: set MC1122_JAR to a Minecraft 1.12.2 client jar'
        with zipfile.ZipFile(jar) as z:
            png = z.read(f'assets/minecraft/textures/colormap/{kind}.png')
        COLORMAPS[kind] = subprocess.run(['magick', 'png:-', '-depth', '8', 'rgb:-'], input=png, capture_output=True, check=True).stdout
    t = f32(min(max(temp, 0.0), 1.0))
    h = f32(min(max(rain, 0.0), 1.0)) * t
    k = (int((1.0 - h) * 255.0) << 8 | int((1.0 - t) * 255.0)) * 3
    px = COLORMAPS[kind][k:k + 3]
    return px[0] << 16 | px[1] << 8 | px[2]


def multiplied(vanilla, col):
    """BiomeColorsListener: (vanilla + colour) / 2 on the packed int; the 1.12 colormap held alpha 0xFF."""
    total = (vanilla | 0xFF000000) - (1 << 32) + col
    return (-((-total) // 2) if total < 0 else total // 2) & 0xFFFFFF


def hsv_to_rgb(hue, sat, val):
    """MathHelper.hsvToRGB of 1.12, in float as Java does it."""
    hue, sat, val = f32(hue), f32(sat), f32(val)
    i = int(f32(hue * 6.0)) % 6
    f = f32(f32(hue * 6.0) - int(f32(hue * 6.0)))
    p = f32(val * f32(1.0 - sat))
    q = f32(val * f32(1.0 - f32(f * sat)))
    t = f32(val * f32(1.0 - f32(f32(1.0 - f) * sat)))
    r, g, b = [(val, t, p), (q, val, p), (p, val, t), (p, q, val), (t, p, val), (val, p, q)][i]
    c = lambda x: min(max(int(f32(x * 255.0)), 0), 255)
    return c(r) << 16 | c(g) << 8 | c(b)


def vanilla_sky(temp):
    f = min(max(f32(f32(temp) / 3.0), -1.0), 1.0)
    return hsv_to_rgb(f32(0.62222224 - f32(f * 0.05)), f32(0.5 + f32(f * 0.1)), 1.0)


def otg_temperature(s):
    t = f32(float(s.get('biometemperature', '0.5')))
    return 0.1 if 0.1 <= t <= 0.2 else t        # BiomePropertiesCustom keeps clear of 0.1..0.2


class Client112:
    def __init__(self, settings):
        self.settings = settings

    def target(self, name):
        """The biome the chunk carried. OTG read no ReplaceToBiomeName for a vanilla name (BiomeConfig)."""
        rt = '' if name in DEFAULTS else (self.settings[name].get('replacetobiomename') or '').strip()
        if not rt:
            return name
        if rt not in self.settings or self.target(rt) != rt:
            raise ValueError(f'{name}: OTG 1.12 rejects ReplaceToBiomeName "{rt}"')
        return rt

    def view(self, name):
        """(biome the client saw, {26.4 key: value}). Colours are ints, GrassColorModifier is a name. A colour is white
        where 26.4 draws the same one from the colormap at the biome's own temperature and wetness."""
        tgt = self.target(name)
        s, own = self.settings[tgt], self.settings[name]
        if tgt in GAME_BIOMES:
            temp, rain = VANILLA[DEFAULTS[tgt]][:2]
            sky = vanilla_sky(temp)
        else:
            temp, rain = otg_temperature(s), f32(float(s.get('biomewetness', '0.5')))
            sky = color(s.get('skycolor', '#7BA5FF'))
        out = {'SkyColor': sky, 'WaterColor': water264(color(s.get('watercolor', '#FFFFFF'))), 'GrassColorModifier': 'None'}
        if tgt in SWAMP:
            out['GrassColor'] = out['FoliageColor'] = SWAMP_GRASS_FOLIAGE
            out['GrassColorModifier'] = 'Swamp'
            return tgt, out
        own_t, own_w = f32(float(own.get('biometemperature', '0.5'))), f32(float(own.get('biomewetness', '0.5')))
        for key, cmap in (('GrassColor', 'grass'), ('FoliageColor', 'foliage')):
            c = color(s.get(key.lower(), '#FFFFFF'))
            mult = s.get(key.lower() + 'ismultiplier', 'true').strip().lower() == 'true'
            if c == WHITE and (mult or key == 'FoliageColor'):
                drawn = colormap(cmap, temp, rain)
                out[key] = WHITE if drawn == colormap(cmap, own_t, own_w) else drawn
            else:
                out[key] = multiplied(colormap(cmap, temp, rain), c) if mult else c
        return tgt, out

    def precipitation(self, name):
        """(drawn, rainfall): what the 1.12 client drew at sea level for the biome the chunk carried ('none', 'rain'
        or 'snow'), and that biome's rainfall. OTG: rain enabled by wetness above 0.0001, snow enabled by a raw
        temperature up to 0.15 (BiomePropertiesCustom), the kind by the snapped one."""
        tgt = self.target(name)
        if tgt in GAME_BIOMES:
            temp, rain, _, rain_on, snow_on = VANILLA[DEFAULTS[tgt]]
            return precip(temp, rain_on, snow_on), rain
        ts = self.settings[tgt]
        raw_t = f32(float(ts.get('biometemperature', '0.5')))
        wet = f32(float(ts.get('biomewetness', '0.5')))
        return precip(otg_temperature(ts), wet > 0.0001, raw_t <= f32(0.15)), wet


def precip(temp, rain_on, snow_on):
    """1.12 EntityRenderer.renderRainSnow at sea level."""
    if not (rain_on or snow_on):
        return 'none'
    return 'rain' if f32(temp) >= f32(0.15) else 'snow'


def precip264(temp, wet):
    """26.4 with the dry-biome fix (no VanillaBiome): wetness up to 0.0001 is dry, else snow below 0.15."""
    if f32(wet) <= f32(0.0001):
        return 'none'
    return 'snow' if f32(temp) < f32(0.15) else 'rain'


def colormap264(kind, temp, wet):
    """What 26.4 draws for a 0xFFFFFF grass or foliage colour: the colormap at the biome's temperature and
    downfall (Biome.getGrassColorFromTexture, GrassColor.get, in double maths)."""
    colormap(kind, 0.5, 0.5)
    t = min(max(f32(temp), 0.0), 1.0)
    d = min(max(f32(wet), 0.0), 1.0) * t
    k = (int((1.0 - d) * 255.0) << 8 | int((1.0 - t) * 255.0)) * 3
    px = COLORMAPS[kind][k:k + 3]
    return px[0] << 16 | px[1] << 8 | px[2]
