#!/usr/bin/env python3
"""Checks every place of the town life data against the zones' navmeshes.

Run from the repository root:
    python3 -I tools/town_life/check_town_life_nav.py <navmesh dir> [--list]

The navmeshes (navmeshes/<Zone>.nav) are not in git; the map server's image has them. The check
reads, for each town area of modules/local/lua/town_life/towns.lua:
  - the crowd spots (spots_<town>.lua): on walkable floor, 0.8 yalms clear around;
  - the zone line inner spots of gates.lua (px, py, pz) the module walks to and arrives at;
  - every place of the town plan (towns.lua): play areas, stroll places, work places.
A point is good when the navmesh has floor under it within 2.5 yalms of its height. It prints
the count per area and kind and exits 1 when a place of the town plan or a gate spot is off the
navmesh (crowd spots off it are only counted: the module drops them at run time).

The navmesh reader is adapted from XI: Forever Offline by Hurami89
(https://github.com/Hurami89/xi-forever-offline, commit e98d297e71, crowds/navcheck.py), GPL-3.0.
"""
import argparse
import math
import os
import re
import struct
import sys

SET_MAGIC = ord('M') << 24 | ord('S') << 16 | ord('E') << 8 | ord('T')
NAV_NAMES = {230: "Southern_San_dOria", 231: "Northern_San_dOria", 232: "Port_San_dOria"}
DATA = os.path.join("modules", "local", "lua", "town_life")


class NavMesh:
    """A LandSandBoat Detour navmesh set (.nav, 32-bit poly refs). Detour stores (x, -y, -z)."""

    def __init__(self, path):
        with open(path, "rb") as f:
            data = f.read()
        magic, _version, ntiles = struct.unpack_from("<iii", data, 0)
        if magic != SET_MAGIC:
            raise ValueError("not a navmesh set file: " + path)
        off = 12 + 28
        self.polys = []
        for _ in range(ntiles):
            _ref, size = struct.unpack_from("<Ii", data, off)
            off += 8
            self._tile(data[off:off + size])
            off += size

    def _tile(self, t):
        h = struct.unpack_from("<4s i 13i 10f", t, 0)
        if h[0] not in (b"DNAV", b"VAND"):
            raise ValueError("bad tile")
        pc, vc, ml, dm, dv, dt, bv, om = h[6:14]
        expected = 100 + vc * 12 + pc * 32 + ml * 12 + dm * 12 + dv * 12 + dt * 4 + bv * 16 + om * 36
        if expected != len(t):
            raise ValueError("unexpected tile layout (64-bit poly refs?)")
        off = 100
        verts = [struct.unpack_from("<3f", t, off + i * 12) for i in range(vc)]
        off += vc * 12
        polys = [struct.unpack_from("<I6H6HHBB", t, off + i * 32) for i in range(pc)]
        off += pc * 32 + ml * 12
        details = [struct.unpack_from("<IIBB", t, off + i * 12) for i in range(dm)]
        off += dm * 12
        dverts = [struct.unpack_from("<3f", t, off + i * 12) for i in range(dv)]
        off += dv * 12
        dtris = [struct.unpack_from("<4B", t, off + i * 4) for i in range(dt)]
        for i, p in enumerate(polys):
            nv = p[14]
            if (p[15] >> 6) != 0 or i >= dm:
                continue  # off-mesh connection
            pv = [verts[p[1 + k]] for k in range(nv)]
            vbase, tbase, _dvc, tcount = details[i]

            def vert(idx, pv=pv, nv=nv, vbase=vbase):
                return pv[idx] if idx < nv else dverts[vbase + idx - nv]
            tris = [(vert(a), vert(b), vert(c)) for a, b, c, _f in dtris[tbase:tbase + tcount]]
            xs = [v[0] for v in pv]
            zs = [v[2] for v in pv]
            self.polys.append((tris, (min(xs), min(zs)), (max(xs), max(zs))))

    @staticmethod
    def _tri_height(tri, x, z):
        (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = tri
        d = (z1 - z2) * (x0 - x2) + (x2 - x1) * (z0 - z2)
        if abs(d) < 1e-9:
            return None
        a = ((z1 - z2) * (x - x2) + (x2 - x1) * (z - z2)) / d
        b = ((z2 - z0) * (x - x2) + (x0 - x2) * (z - z2)) / d
        c = 1 - a - b
        if a >= -1e-5 and b >= -1e-5 and c >= -1e-5:
            return a * y0 + b * y1 + c * y2
        return None

    def height(self, x, y, z, tol=2.5):
        """Game (x, y, z) -> the walkable game y there closest to y, or None."""
        dx, dy, dz = x, -y, -z
        best = None
        for tris, mn, mx in self.polys:
            if not (mn[0] - 1e-3 <= dx <= mx[0] + 1e-3 and mn[1] - 1e-3 <= dz <= mx[1] + 1e-3):
                continue
            for tri in tris:
                hy = self._tri_height(tri, dx, dz)
                if hy is not None and abs(hy - dy) <= tol and (best is None or abs(hy - dy) < abs(best - dy)):
                    best = hy
        return None if best is None else -best

    def clear(self, x, y, z, radius=0.8):
        """Walkable here and on 8 points around it. The height, or None."""
        h = self.height(x, y, z)
        if h is None:
            return None
        for k in range(8):
            a = k * math.pi / 4
            if self.height(x + radius * math.cos(a), h, z + radius * math.sin(a), tol=0.6) is None:
                return None
        return h


POINT = re.compile(r"x = (-?[\d.]+), y = (-?[\d.]+), z = (-?[\d.]+)")
INNER = re.compile(r"px = (-?[\d.]+), py = (-?[\d.]+), pz = (-?[\d.]+)")


def zone_blocks(text, table):
    """{zone id: block text} for `<table>[<id>] = ... ` blocks of a data file."""
    out = {}
    parts = re.split(r"^%s\[(\d+)\]" % re.escape(table), text, flags=re.M)
    for i in range(1, len(parts), 2):
        out[int(parts[i])] = parts[i + 1]
    return out


def points(block, pattern):
    for line in block.splitlines():
        code = line.split("--", 1)[0]
        for m in pattern.finditer(code):
            yield tuple(float(v) for v in m.groups()), line.strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("nav_dir")
    ap.add_argument("--list", action="store_true", help="print every point that is off the navmesh")
    a = ap.parse_args()

    def read(name):
        with open(os.path.join(DATA, name), encoding="utf-8") as f:
            return f.read()

    towns = zone_blocks(read("towns.lua"), "towns")
    spots = zone_blocks(read("spots_sandoria.lua"), "spots")
    gates = zone_blocks(read("gates.lua"), "gates")
    bad_plan = 0
    for zid in sorted(towns):
        nav = NavMesh(os.path.join(a.nav_dir, NAV_NAMES[zid] + ".nav"))
        checks = [("plan", points(towns[zid], POINT), nav.height),
                  ("gate", points(gates.get(zid, ""), INNER), nav.height),
                  ("crowd spot", points(spots.get(zid, ""), POINT), nav.clear)]
        for kind, pts, test in checks:
            good, off = 0, []
            for (x, y, z), line in pts:
                if test(x, y, z) is None:
                    off.append(line)
                else:
                    good += 1
            print("%d %s: %s %d on the navmesh, %d off" % (zid, NAV_NAMES[zid], kind, good, len(off)))
            if kind != "crowd spot":
                bad_plan += len(off)
            if a.list or kind != "crowd spot":
                for line in off:
                    print("    off: " + line)
    return 1 if bad_plan else 0


if __name__ == "__main__":
    sys.exit(main())
