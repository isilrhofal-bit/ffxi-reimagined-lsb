#!/usr/bin/env python3
"""Compare every zone's mob and NPC ids with the names the client's NPC name DAT gives them.

The client names a zone-static entity by its id from the zone's NPC name DAT (file id
6720 + zone below zone 256, 86235 + zone from 256 on; 32-byte records: 28-byte name, then
the entity id). When retail inserts an entity, every later id of the zone moves up, and a
server that keeps the old ids sends each entity under the name of a neighbour.

For each zone this prints how many named spawns (mobs.yaml) and named NPCs (npcs.yaml
display_name) the DAT confirms, how many it names differently, and how many of those
carry the name the DAT gives a nearby id (a shift). It exits 1 when a zone in SHIFT_FIXED
has any shifted name left.

Run: python3 -I tools/entity_ids/check_entity_names.py [--zone NAME] [--install DIR]
The install defaults to $FFXI_DAT_PATH, else kuluu's default install
(~/.local/share/kuluu/installs/<default>/SquareEnix/FINAL FANTASY XI).
"""
import argparse
import os
import re
import struct
import sys

try:
    import yaml
except ImportError:
    sys.exit('needs PyYAML')

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))

# Zones whose ids were renumbered to the 2026-12 client (commit message of this file's commit).
SHIFT_FIXED = {
    'batallia_downs', 'beaucedine_glacier', 'buburimu_peninsula', 'ceizak_battlegrounds',
    'cirdas_caverns', 'dho_gates', 'east_ronfaure', 'east_sarutabaruta', 'eastern_altepa_desert',
    'foret_de_hennetiel', 'jugner_forest', 'kamihr_drifts', 'konschtat_highlands',
    'la_theine_plateau', 'marjami_ravine', 'meriphataud_mountains', 'moh_gates',
    'morimar_basalt_fields', 'north_gustaberg', 'pashhow_marshlands', 'qufim_island',
    'rala_waterways', 'rolanberry_fields', 'rulude_gardens', 'sauromugue_champaign', 'sih_gates',
    'south_gustaberg', 'tahrongi_canyon', 'the_sanctuary_of_zitah', 'valkurm_dunes',
    'west_ronfaure', 'west_sarutabaruta', 'western_adoulin', 'western_altepa_desert', 'woh_gates',
    'xarcabard', 'yahse_hunting_grounds', 'yhoator_jungle', 'yorcia_weald', 'yuhtunga_jungle',
}
SHIFTS = (1, -1, 2, -2, 3, -3, 4, -4)


def default_install():
    env = os.environ.get('FFXI_DAT_PATH')
    if env:
        return env
    reg = os.path.expanduser('~/.local/share/kuluu/installs')
    try:
        name = open(os.path.join(reg, 'default')).read().strip()
    except OSError:
        return None
    return os.path.join(reg, name, 'SquareEnix', 'FINAL FANTASY XI')


class Dats:
    def __init__(self, root):
        self.root = root
        self.tables = []
        for n in range(1, 22):
            d = 'ROM' if n == 1 else f'ROM{n}'
            v = os.path.join(root, 'VTABLE.DAT' if n == 1 else os.path.join(d, f'VTABLE{n}.DAT'))
            f = os.path.join(root, 'FTABLE.DAT' if n == 1 else os.path.join(d, f'FTABLE{n}.DAT'))
            if os.path.exists(v) and os.path.exists(f):
                self.tables.append((n, d, open(v, 'rb').read(), open(f, 'rb').read()))
        if not self.tables:
            sys.exit(f'no FFXI install at {root}')

    def path(self, file_id):
        # The highest ROM claiming a file id owns it.
        for n, d, vt, ft in reversed(self.tables):
            if file_id < len(vt) and vt[file_id] == n:
                x = struct.unpack_from('<H', ft, file_id * 2)[0]
                return os.path.join(self.root, d, str(x >> 7), f'{x & 0x7F}.DAT')
        return None

    def npc_names(self, zone):
        p = self.path((6720 if zone < 256 else 86235) + zone)
        if not p or not os.path.exists(p):
            return None
        b = open(p, 'rb').read()
        out = {}
        for i in range(len(b) // 32):
            raw = b[i * 32:i * 32 + 28].split(b'\0')[0]
            eid = struct.unpack_from('<I', b, i * 32 + 28)[0]
            if eid == 0:
                continue
            name = ''.join(chr(c) for c in raw if 0x20 <= c <= 0x7E)
            if eid not in out or (not out[eid] and name):
                out[eid] = name
        return out


def norm(s):
    return re.sub(r'[^a-z0-9]', '', (s or '').lower())


def variants(name):
    # Template keys carry a job or zone suffix (Enchanted_Bones_war, Fly_Agaric_GM).
    parts = name.split('_')
    out = {norm(name)}
    for k in (1, 2):
        if len(parts) > k:
            out.add(norm('_'.join(parts[:-k])))
    return out


def matches(names, dat_name):
    if dat_name and dat_name in names:
        return True  # '???' and other names without letters or digits
    d = norm(dat_name)
    return bool(d) and any(d in variants(n) for n in names)


def load(path):
    if not os.path.exists(path):
        return {}
    return yaml.load(open(path), Loader=getattr(yaml, 'CSafeLoader', yaml.SafeLoader)) or {}


def named_entities(zone_dir):
    ents = {}
    mobs = load(os.path.join(zone_dir, 'mobs.yaml'))
    templates = mobs.get('templates') or {}
    for i, s in (mobs.get('spawns') or {}).items():
        t = s.get('template')
        tt = templates.get(t, {}) if t else {}
        names = [x for x in (tt.get('display_name'), t, s.get('script')) if x]
        if names:
            ents[int(i)] = names
    for i, s in (load(os.path.join(zone_dir, 'npcs.yaml')).get('npcs') or {}).items():
        if s.get('display_name') is not None:
            ents[int(i)] = [x for x in (s.get('display_name'), s.get('script')) if x]
    return ents


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--install', default=default_install())
    ap.add_argument('--zone')
    ap.add_argument('--list', action='store_true', help='print each shifted name')
    args = ap.parse_args()
    if not args.install:
        sys.exit('no install: set FFXI_DAT_PATH or pass --install')
    dats = Dats(args.install)
    zone_ids = load(os.path.join(REPO, 'data', 'enums', 'zone.yaml'))['values']
    failed = []
    print(f'{"zone":32} {"id":>4} {"ok":>5} {"differ":>6} {"shifted":>7}')
    for zname in sorted(os.listdir(os.path.join(REPO, 'data', 'zones'))):
        if args.zone and zname != args.zone:
            continue
        zid = zone_ids.get(zname)
        if zid is None:
            continue
        dat = dats.npc_names(zid)
        if dat is None:
            continue
        ok = differ = 0
        shifted = []
        for i, names in sorted(named_entities(os.path.join(REPO, 'data', 'zones', zname)).items()):
            if i not in dat:
                continue
            if matches(names, dat[i]):
                ok += 1
                continue
            differ += 1
            if not norm(dat[i]) and not any(norm(n) for n in names[:1]):
                continue  # '???' against an unnamed record: no name to place
            for k in SHIFTS:
                if norm(dat.get(i + k)) and matches(names, dat.get(i + k)):
                    shifted.append((i, names[0], dat[i], k))
                    break
        if differ or args.zone:
            mark = ' FIXED-ZONE' if zname in SHIFT_FIXED else ''
            print(f'{zname:32} {zid:>4} {ok:>5} {differ:>6} {len(shifted):>7}{mark}')
        if args.list:
            for i, name, dname, k in shifted:
                print(f'    {i} {name!r}: DAT {dname!r}, its name is at {k:+d}')
        if zname in SHIFT_FIXED and shifted:
            failed.append((zname, shifted))
    for zname, shifted in failed:
        print(f'FAIL {zname}: {len(shifted)} names sit at a shifted id, first {shifted[:3]}')
    if not failed:
        print(f'PASS: no shifted names in the {len(SHIFT_FIXED)} renumbered zones')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
