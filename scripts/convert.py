#!/usr/bin/env python3
"""Converts Asunder (OTG 1.12) to OpenTerrainGenerator 0.6 / Minecraft 26.4.1.

Usage: MC1122_JAR=<1.12.2 client jar> convert.py <checkout of master> <converted tile entities> <output repository>
The tile entities come from ConvertTileEntities.java in this folder, run with the libraries of a 26.4.1 server.
"""
import os
import re
import sys
from collections import OrderedDict, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common_ini as C  # noqa: E402
import materials as M  # noqa: E402
from otgport import Objects, Preset, note, read_config, split_args, write_ini, write_notes  # noqa: E402

SRC, NBT, REPO = sys.argv[1:4]
OUT = os.path.join(REPO, 'DimensionPresets', 'Asunder')


def world(p):
    s = p.world
    w = C.head('Asunder', s['Author'], s['Description'], 'asunder')
    C.layout(w, s)
    # BiomeMode BeforeGroups as groups of BiomeMode Normal. There, biomes were drawn from both lists depth by depth
    # without groups, and LayerIce turned 1 of 101-85 cells at depth 4 into ice before any biome of size 5 was placed.
    groups = {a[0]: a for f, a, _ in p.world_funcs if f == 'BiomeGroup'}
    normal, ice = groups['NormalBiomes'], groups['IceBiomes']
    early = [b for b in normal[3:] if int(p.biomes[b][0]['BiomeSize']) <= int(ice[1])]
    assert early == ['DioriteCliffs'] and p.biomes[early[0]][0]['BiomeSize'] == '2'
    rarity = lambda bs: sum(int(p.biomes[b][0]['BiomeRarity']) for b in bs)
    rest = [b for b in normal[3:] if b not in early]
    # DioriteCliffs (size 2) came before the land layer of depth 3, whose fuzzy zoom doubles the map once more. With the
    # land at depth 0 it has the same size at depth 1. Every cell was land anyway (LandRarity 100).
    w['OldGroupRarity'] = 'false'
    w['OldLandRarity'] = 'true'
    share = 101 - int(ice[2])
    first, all_ = rarity(early), rarity(normal[3:])
    # Rarities are 1..100: DioriteCliffs has 70 of 7342 draws, the others share the rest 15 : 1.
    one = 100 // (share - 1)
    total = one * share
    diorite = max(1, round(total * first / (all_ - first)))
    text = [f'BiomeGroup(DioriteCliffs, 1, {diorite}, DioriteCliffs)',
            f'BiomeGroup(NormalBiomes, {ice[1]}, {one * (share - 1)}, {", ".join(rest)})',
            f'BiomeGroup(IceBiomes, {ice[1]}, {one}, {", ".join(ice[3:])})']
    p.biomes['DioriteCliffs'][0]['BiomeSize'] = '1'
    for k in ('IsleBiomes', 'BorderBiomes'):
        w[k] = p.names('DimensionPresetConfig.ini', k, s[k])
    w['LandRarity'] = s['LandRarity']
    w['LandSize'] = 0
    w['LandFuzzy'] = 0
    w['ForceLandAtSpawn'] = 'false'
    C.oceans(w, 'Ocean', 'FrozenOcean', 'Deep Ocean')
    w['FrozenOcean'] = 'false'
    w['RiversEnabled'] = 'false'
    C.terrain(w, s)
    C.blocks(w, s)
    w['DefaultStoneBlock'] = 'minecraft:stone'
    w['WaterLevelMax'] = 0
    w['WaterLevelMin'] = 0
    for k in ('Villages', 'Mineshafts', 'Strongholds', 'RareBuildings', 'WoodlandsMansions', 'OceanMonuments',
              'NetherFortresses'):
        w[k + 'Enabled'] = 'false'
    w['CustomStructureType'] = 'BO3'
    w['UseOldBO3StructureRarity'] = 'true'
    w['MaximumCustomStructureRadius'] = s['MaximumCustomStructureRadius']
    w['DecorationBoundsCheck'] = s['PopulationBoundsCheck']
    w.update(C.NOT_IN_112)
    w['CavesEnabled'] = 'false'
    w['RavinesEnabled'] = 'false'
    C.height(w, 0, 256)
    return w, text


def users(p, objs):
    """Object name -> biomes that place it, branches included."""
    children = {}
    for name, rel in objs.files.items():
        kids = set()
        if rel.lower().endswith('.bo3'):
            for l in open(os.path.join(SRC, 'WorldObjects', rel), encoding='latin-1'):
                m = re.match(r'^(?:weighted)?branch\((.*)\)', l.strip(), re.I)
                if m:
                    kids |= {x.lower() for x in split_args(m.group(1))[3:-1:3]}
        children[name] = kids
    out = defaultdict(set)
    for b, (_, funcs) in p.biomes.items():
        todo = []
        for f, a, _ in funcs:
            todo += a if f == 'CustomObject' else a[0::2] if f == 'CustomStructure' else a[1::2] if f == 'Tree' else []
        seen, todo = set(), [t.lower() for t in todo]
        while todo:
            t = todo.pop()
            if t not in seen:
                seen.add(t)
                todo += children.get(t, ())
        for t in seen:
            out[t].add(b)
    return out


def widen_checks(p, objs):
    """Objects look at the ground (SourceBlocks, BlockCheck). In 1.12 they saw it before ReplacedBlocks ran, in 0.6 the
    islands are already replaced. A list gets the replacement of its entries, unless the object also stands in a biome
    where that block is there for another reason."""
    island = {'minecraft:stone', 'minecraft:dirt', 'minecraft:grass_block'}
    made = {}       # biome -> blocks that its resources place
    for b, (_, funcs) in p.biomes.items():
        made[b] = set()
        for f, a, _ in funcs:
            if f in ('Ore', 'Vein', 'SurfacePatch', 'UnderWaterOre', 'Boulder', 'IceSpike', 'Plant'):
                try:
                    made[b].add(M.block(a[0]).split('[')[0])
                except M.MaterialError:
                    pass
    maps = {}       # biome -> {from: targets that cover at least 20 heights}
    for b in p.biomes:
        maps[b] = {}
        for f, per_y in p.replaced(b).items():
            for st in {x for x in per_y if x}:
                if sum(x == st for x in per_y) >= 20 and st != 'minecraft:air' and st.split('[')[0] != f:
                    maps[b].setdefault(f, set()).add(st.split('[')[0])
    where = users(p, objs)
    for name in objs.files:
        def widen(ids, name=name):
            if 'All' in ids or 'Solid' in ids:
                return ids
            out = list(ids)
            for b in sorted(where.get(name, ())):
                for f in ids:
                    for t in maps[b].get(f, ()):
                        if t in ids or t in out:
                            continue
                        other = [o for o in where[name] if t not in maps[o].get(f, ())
                                 and (t in island or t in made[o] or any(t in v for v in maps[o].values()))]
                        if other:
                            note('object-checks-left', f'{name}: {f} is {t} in {b}; the object looks for {f} only, '
                                                       f'because {t} is something else in {len(other)} other biomes')
                        else:
                            out.append(t)
                            note('object-checks-widened', f'{name}: {f} also as {t} ({b})')
            return out
        objs.extend[name] = widen


def main():
    p = Preset(SRC, bottom=False)
    objs = Objects(os.path.join(SRC, 'WorldObjects'), NBT)
    p.objects = objs.files
    os.makedirs(OUT, exist_ok=True)
    w, groups = world(p)
    write_ini(os.path.join(OUT, 'DimensionPresetConfig.ini'), w, groups)
    p.write_biomes(OUT, lambda name, s: {})
    widen_checks(p, objs)
    objs.write(os.path.join(OUT, 'Objects'))
    write_notes(os.path.join(REPO, 'conversion-notes.txt'))


main()
