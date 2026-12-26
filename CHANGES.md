# Asunder for OpenTerrainGenerator 0.6 (Minecraft 26.4.1)

A port of Asunder v1.2 by EmptyStar, made from Biome Bundle by MC_Pitman, from OTG 1.12. It adds no biomes, mobs, ores or structures. The original files are in the history (`master`).

**Install:** copy `DimensionPresets/Asunder` and `WorldPresets/Asunder World.yaml` into the same folders in `config/OpenTerrainGenerator/`, then create a world with the type *Asunder World*.

**Needs a fix in the mod.** OTG 0.6 does not see blocks that objects placed before, and all land in Asunder is placed by objects. With 0.6 itself the islands have no trees and no rocks, and no `Ore()` above Y 63. The preset is written for the corrected behaviour and needs no change afterwards.

## World
- **Height 0 to 255**, as in the original, and not -64 to 319. There is no ground below the islands, so a deeper world would only be a longer fall.
- **Biome layout.** `BiomeMode: BeforeGroups` no longer exists. Three biome groups give the same shares: DioriteCliffs 1 %, ice biomes 1 in 16 of the rest. In that mode `BiomeSize` and `BiomeRarity` also applied to isles and borders, so they are copied to those settings.
- JungleEdge M and TundraMountains no longer name a biome to be an isle in. 1.12 placed isles and borders only if `WorldConfig.ini` listed them, and these two were not listed. OTG 0.6 ignores that list.
- Eight biomes name ice as their `WaterBlock`. 1.12 ignored that, because `UseWorldWaterLevel` took the liquids from `WorldConfig.ini`; they now say water.
- Caves, rivers, structures and bedrock stay off, as in the original.

## Blocks
- All blocks were translated with Minecraft's own conversion tables, with the meaning they had in 1.12. A name without a data value means the block's 1.12 default state: `PUMPKIN` faces north, `HUGE_MUSHROOM_1` has its cap on every side.
- **`ReplacedBlocks`** is written out the way 1.12 applied it: the last entry for a block and height wins, and chains run to their end. Entries that swap a block for another colour or kind of itself (`STONE` to `STONE:5`) did nothing in 1.12 and are gone.
- 1.12 replaced blocks after ores and plants were placed, OTG 0.6 while the islands are placed. Ores, plants and lakes therefore also accept the replaced block, and ores that were replaced themselves are split by height.
- **Leaves** more than six blocks from a log in their object are persistent. In 1.12 they stayed, in 26.4.1 they would rot.
- Doors, vines, skulls, flower pots, chests, spawners, signs and jukeboxes carry their 1.12 content. Nine spawners without data made pigs in 1.12; they now name the pig, because an empty spawner stays empty in 26.4.1.
- The dispenser of the stone shrines names an item 1.12 did not know, which left the slot empty. That entry is gone; the bones are still there.
- `UnderWaterOre` patches are 1 to 2 blocks smaller in the file, because OTG 0.6 adds 2 to the radius. The rarity is lowered so that the area stays the same.

## Look
- Grass, leaves, water and sky have the colours the 1.12 client drew. It showed the biome named in `ReplaceToBiomeName`, and rain followed that biome too. Rain or dryness changed in 39 biomes for that reason. A biome with a vanilla name has the colours and rain of its own file: OTG of 2017 put its own biome in the place of the vanilla one. Only the swamp grass and leaves of Swampland and Swampland M, and Hell, Sky and The Void, are those of the game. Version 0.1 used the game's colours for all vanilla names, as OTG does since 2019.
- In 13 biomes the weather differs from the original: it snows in 12 snowy cliff, canyon and mountain biomes where 1.12 drew rain, and rains in ArcticEdge where it drew snow. 1.12 laid the snow by the biome's own temperature and drew the weather by that of the other biome. 26.4.1 has one temperature for both, and the port keeps the laid snow.
- **Mobs.** Monsters, bats and squid are those of the biome in `ReplaceToBiomeName` and animals those of the biome itself, because OTG of 2017 asked the saved biome for natural spawning and the real one for the animals of new land. Biomes with a vanilla name also have the vanilla mobs of 1.12.2 that their file does not name, such as husks and parrots; OTG added them where `InheritMobsBiomeName` is missing.
- **Snow and ice.** The mod's own snow pass places nothing in OTG 0.6. Biomes where 1.12 could show snow (116 of 428) have the line `Registry(minecraft:freeze_top_layer,TOP_LAYER_MODIFICATION)`, which lets Minecraft do it. `BiomeTemperature` between 0.15 and 0.47 is lowered a little (0.2 to 0.1675, for example), because Minecraft now counts the cold of height from Y 80 instead of 64 and more slowly. That keeps the snow line where 1.12 had it, Y 94 in this example. Grass and leaves that take their colour from the temperature have the colour of the original temperature written out (Highlands and the three Uplands biomes).

## Left out
- 29 objects whose name another object already had. 1.12 loaded only the first one it found, and that order depended on the file system. The port follows the order of Windows (NTFS). 20 of the 29 are identical to the object that stayed; the others are six hanging rocks, `volcano1`, `volcano2` and `PathCENTRE`.
- Names of 13 objects the preset never had, and 10 broken lines in objects that 1.12 could not read.

## Known difference
- In 42 biomes, some objects look for grass, dirt or stone that `ReplacedBlocks` has already turned into something else. Where the new block could be accepted without side effects in other biomes, it is. Elsewhere trees and rocks are missing at those heights; ForestLarch between Y 65 and 115 and JungleAncient above Y 83 are the clearest cases.

## Converting again
`scripts/convert.py` makes everything in `DimensionPresets/Asunder` from a checkout of `master`; its header has the usage. `ConvertTileEntities.java` runs first.
