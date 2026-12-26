"""OTG 1.12 material strings -> Minecraft 26.4.1 block states.

Resolution follows OTG 1.12 (ForgeMaterialData.ofString):
  1. the whole string as a 1.12 registry name (case-insensitive, "minecraft:" optional), default state;
  2. otherwise split at the last ':' (or '.') into name and data;
  3. the name as a 1.12 registry name, then as an OTG DefaultMaterial name, then as a numeric id.
Bare stairs/dispenser/portal get data 0 (OTG 1.12 did that on purpose); other bare names get the
block's 1.12 default state. The (id, data) pair then goes through vanilla's own flattening table and
DataFixers (data/flat.tsv, produced by Flatten.java against the 26.4.1 server jar).

In 1.12 a source-list entry without data matched every data value of the block (MaterialSet
hashCodeWithoutBlockData), so source lists expand a bare name to every block it covered.
"""
import os
import re

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')

FLAT = {}       # packed (id<<4|meta) -> canonical 26.4.1 state string
for line in open(os.path.join(DATA, 'flat.tsv')):
    p, canon, _old, _full = line.rstrip('\n').split('\t')
    FLAT[int(p)] = None if canon.startswith('INVALID') else canon

REG = {}        # 1.12 registry path -> block id
for line in open(os.path.join(DATA, 'oldnames.tsv')):
    n, p = line.rstrip('\n').split('\t')
    REG[n.split(':', 1)[1].lower()] = int(p) >> 4

DEFMAT = {}     # OTG 1.12 DefaultMaterial name -> block id
for line in open(os.path.join(DATA, 'defaultmaterial.tsv')):
    n, i = line.split()
    DEFMAT[n.lower()] = int(i)

# 1.12 getDefaultState() metadata of every block where it is not 0, from the 1.12.2 jar.
DEFAULT_META = {i: meta for meta, ids in {
    1: [90, 198, *range(219, 235)],           # portal, end rod, shulker boxes
    2: [23, 26, 29, 33, 34, 36, 54, 61, 62, 65, 68, 86, 91, 93, 94, 107, 120, 127, 130, 131, 137, 144, 145, 146, 149, 150,
        158, 177, 183, 184, 185, 186, 187, 210, 211, *range(235, 251)],      # blocks that face north
    3: [53, 64, 67, 71, 108, 109, 114, 128, 134, 135, 136, 156, 163, 164, 180, 193, 194, 195, 196, 197, 203, 218],
    4: [69, 77, 143, 202, 216],               # lever, buttons; purpur pillar and bone block lie along x
    5: [50, 75, 76],                          # torches stand
    8: [18, 161],                             # leaves: check_decay (same 26.4 state as 0)
    14: [99, 100],                            # huge mushroom blocks: cap on every side
}.items() for i in ids}
# Stairs, dispenser and portal: OTG 1.12 parsed a bare name as data 0.
FORCED_ZERO = {53, 67, 108, 109, 114, 128, 134, 135, 136, 156, 163, 164, 180, 203, 23, 90}

KEYWORDS = {'all': 'All', 'solid': 'Solid', 'nonsolid': 'NonSolid'}


class MaterialError(Exception):
    pass


def _lookup_name(name):
    n = name.lower()
    if n.startswith('minecraft:'):
        n = n[len('minecraft:'):]
    if n in REG:
        return REG[n]
    if n in DEFMAT:
        return DEFMAT[n]
    if re.fullmatch(r'\d+', n):
        i = int(n)
        if 0 <= i < 256:
            return i
    return None


def legacy_alias(t):
    """OTG 1.12 MaterialHelper.readMaterial rewrote these names before any lookup (Spigot/TC heritage)."""
    low = t.lower()
    if low == 'snow':
        return 'SNOW_LAYER:0'
    if low.startswith('snow:'):
        return t.upper().replace('SNOW:', 'SNOW_LAYER:')
    if low == 'water':
        return 'FLOWING_WATER'
    if low == 'lava':
        return 'FLOWING_LAVA'
    return t


def parse(token):
    """Return (block id, meta or None) as OTG 1.12 read the string."""
    t = legacy_alias(token.strip())
    if not t:
        raise MaterialError('empty material')
    whole = t.lower()
    if whole.startswith('minecraft:'):
        whole = whole[len('minecraft:'):]
    if whole in REG:
        return REG[whole], None
    idx = t.rfind(':')
    if idx == -1:
        idx = t.rfind('.')
    name, data = t, None
    if idx != -1:
        try:
            data = int(t[idx + 1:])
            name = t[:idx]
        except ValueError:
            name, data = t, None
    bid = _lookup_name(name)
    if bid is None:
        raise MaterialError('unknown 1.12 block: ' + token)
    return bid, data


def packed_of(bid, meta):
    if meta is None:
        meta = 0 if bid in FORCED_ZERO else DEFAULT_META.get(bid, 0)
    if not 0 <= meta < 16:
        raise MaterialError('data out of range')
    return (bid << 4) | meta


WALL_NO_SIDES = re.compile(r'^(minecraft:[a-z_]*_wall)\[east=none,north=none,south=none,up=false,waterlogged=false,west=none\]$')


def state_of(packed):
    """The 26.4.1 state for a packed 1.12 (id, meta), or None."""
    s = FLAT.get(packed)
    if s is None:
        return None
    # The flattening table writes 1.12 walls with no post and no sides, which draws nothing in 26.4;
    # 1.12 computed the post and sides from the neighbours. The bare id is 26.4's default (post on).
    m = WALL_NO_SIDES.match(s)
    return m.group(1) if m else s


def block(token):
    """A material that is placed: one 26.4.1 state string."""
    if token.strip().lower() in KEYWORDS:
        raise MaterialError('keyword where a block is needed: ' + token)
    bid, meta = parse(token)
    s = state_of(packed_of(bid, meta))
    if s is None:
        raise MaterialError('no 26.4.1 block for ' + token)
    return s


LEAVES_BARE = re.compile(r'^(minecraft:[a-z_]+_leaves)$')


def persistent_leaves(state):
    """Decayable 1.12 leaves as persistent 26.4 leaves (unchanged for any other state)."""
    m = LEAVES_BARE.match(state)
    return m.group(1) + '[distance=7,persistent=true,waterlogged=false]' if m else state


def is_decayable_leaves(state):
    return LEAVES_BARE.match(state) is not None


def source(token):
    """A material in a source or check list: every 26.4.1 block id the 1.12 entry matched."""
    k = token.strip().lower()
    if k in KEYWORDS:
        return [KEYWORDS[k]]
    bid, meta = parse(token)
    if meta is not None:
        s = FLAT.get(packed_of(bid, meta))
        if s is None:
            raise MaterialError('no 26.4.1 block for ' + token)
        return [s.split('[')[0]]
    out = []
    for m in range(16):
        s = FLAT.get((bid << 4) | m)
        if s is None:
            continue
        n = s.split('[')[0]
        if n == 'minecraft:air' and bid != 0:
            continue
        if n not in out:
            out.append(n)
    if not out:
        raise MaterialError('no 26.4.1 block for ' + token)
    return out


def source_list(tokens):
    out = []
    for t in tokens:
        for n in source(t):
            if n not in out:
                out.append(n)
    return out
