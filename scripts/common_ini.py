"""Keys of DimensionPresetConfig.ini that all presets of this conversion write, from a 1.12 WorldConfig.ini."""
from collections import OrderedDict

import materials as M
from otgport import color, fmt, legacy_factor


def head(display, author, description, registry):
    w = OrderedDict()
    w['ConfigVersion'] = 3
    w['SettingsMode'] = 'WriteDisable'
    w['DisplayName'] = display
    w['Author'] = author
    w['Description'] = description
    w['MajorVersion'] = 0
    w['MinorVersion'] = 3
    w['RegistryName'] = registry
    w['SelectableInWorldCreation'] = 'false'     # the WorldPreset is the entry players choose
    return w


# Generation that Minecraft 1.12 did not have, switched off.
NOT_IN_112 = OrderedDict([
    ('UseModernCaves', 'false'), ('NoiseCavesEnabled', 'false'), ('AquifersEnabled', 'false'),
    ('NoiseCaveAquifersEnabled', 'false'), ('NoiseCaveAquifers', 'None'), ('OreVeinsEnabled', 'false'),
    ('NoiseCaveVeinsEnabled', 'false'), ('NoiseCaveVanillaCarvers', 'false'), ('BuriedTreasureEnabled', 'false'),
    ('OceanRuinsEnabled', 'false'), ('PillagerOutpostsEnabled', 'false'), ('RuinedPortalsEnabled', 'false'),
    ('ShipwrecksEnabled', 'false'), ('BastionRemnantsEnabled', 'false'), ('NetherFossilsEnabled', 'false'),
    ('EndCitiesEnabled', 'false')])

GAME_RULES = ('DoFireTick', 'MobGriefing', 'KeepInventory', 'DoMobSpawning', 'DoMobLoot', 'DoTileDrops', 'DoEntityDrops',
              'CommandBlockOutput', 'NaturalRegeneration', 'DoDaylightCycle', 'LogAdminCommands', 'ShowDeathMessages',
              'RandomTickSpeed', 'SendCommandFeedback', 'SpectatorsGenerateChunks', 'SpawnRadius',
              'DisableElytraMovementCheck', 'MaxEntityCramming', 'DoWeatherCycle', 'ReducedDebugInfo')


def layout(w, s):
    w['WorldFog'] = color(s['WorldFog'])
    w['BiomeMode'] = 'Normal'
    w['GenerationDepth'] = s['GenerationDepth']
    w['BiomeRarityScale'] = s['BiomeRarityScale']


def oceans(w, ocean, frozen, deep):
    for k in ('DefaultOceanBiome', 'DefaultWarmOceanBiome', 'DefaultLukewarmOceanBiome', 'DefaultColdOceanBiome'):
        w[k] = ocean
    w['DefaultFrozenOceanBiome'] = frozen
    w['DefaultDeepOceanBiome'] = deep
    for k in ('Warm', 'Lukewarm', 'Cold', 'Frozen'):
        w[f'DefaultDeep{k}OceanBiome'] = ''
    w['OceanTemperatureOnUngroupedLand'] = 'false'


def terrain(w, s):
    w['WorldHeightScaleBits'] = s['WorldHeightScaleBits']
    w['WorldHeightCapBits'] = s['WorldHeightCapBits']
    w['FractureHorizontal'] = fmt(legacy_factor(s['FractureHorizontal']))
    w['FractureVertical'] = fmt(legacy_factor(s['FractureVertical']))
    w['ContinentalCurve'] = 'Legacy'


def blocks(w, s):
    w['RemoveSurfaceStone'] = s['RemoveSurfaceStone']
    w['BedrockBlock'] = M.block(s['BedrockobBlock'])
    for k in ('DisableBedrock', 'CeilingBedrock', 'FlatBedrock'):
        w[k] = s[k]
    w['WaterBlock'] = M.block(s['WaterBlock'])
    w['IceBlock'] = M.block(s['IceBlock'])
    w['CooledLavaBlock'] = M.block(s['CooledLavaBlock'])
    w['BetterSnowFall'] = s['BetterSnowFall']


def height(w, lo, count):
    w['MinY'] = lo
    w['Height'] = count
    w['LogicalHeight'] = count
