"""Obstacles of the town areas that the zones' navmeshes do not have.

The navmeshes (navmeshes/<Zone>.nav) are baked from the zones' collision meshes (ximeshes). Many things
that stand in a town have no collision there: market stall counters and tent posts, tables, crates and
barrels, and every event decoration the server spawns as an NPC (the Starlight Celebration trees,
scripts/events/starlight_celebration.lua). A path on the navmesh goes straight through them, and the town
life people did (user report 2026-12-20: "placed items such as market stalls are not respected for
pathing").

An obstacle here is what stands in the body band of a person on the walkable floor: drawn geometry
between BAND_LOW and BAND_HIGH yalms above the floor under it. It is measured on a grid of CELL yalm
cells from the drawn meshes, the same meshes the client draws:
  - a zone: the zone export of the tools repository (workspace/zones/<Zone>/<Zone>.gltf, written by
    ffxi-zone-export from the zone's DAT);
  - a decoration model: workspace/characters/monsters/m<model>/m<model>.gltf (the same exporter).

Coordinates are game coordinates (x, y, z) with y down: "above the floor" is a smaller y.
"""
import json
import math
import os
import struct

import numpy as np

CELL = 0.5       # yalms: the grid of the obstacle cells (the navmesh bake's cell size, NavMeshConfig::cellSize)
BAND_LOW = 0.6   # yalms above the floor: lower edge of the body band (steps and kerbs stay walkable)
BAND_HIGH = 1.8  # yalms above the floor: upper edge (awnings, canopies and eaves above it stay walkable)
FLOOR_TOL = 0.5  # yalms: a drawn floor this close to the navmesh's height is the floor of that cell (a table top
                 # 0.9 above it is not)
STEP = 0.2       # yalms between two samples of a triangle


def load_gltf_triangles(path):
    """All triangles of a glTF scene in game coordinates, an (N, 3, 3) float array.

    ffxi-zone-export writes y and z negated (node matrices map game to glTF), so a glTF point
    (gx, gy, gz) is the game point (gx, -gy, -gz)."""
    with open(path, encoding="utf-8") as f:
        g = json.load(f)
    base = os.path.dirname(path)
    buffers = []
    for b in g["buffers"]:
        with open(os.path.join(base, b["uri"]), "rb") as f:
            buffers.append(f.read())

    def accessor(i, comps):
        a = g["accessors"][i]
        view = g["bufferViews"][a["bufferView"]]
        dtype = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[a["componentType"]]
        offset = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        count = a["count"] * comps
        stride = view.get("byteStride")
        size = np.dtype(dtype).itemsize
        if stride and stride != size * comps:
            raw = np.frombuffer(buffers[view["buffer"]], dtype=np.uint8, count=stride * a["count"], offset=offset)
            out = np.lib.stride_tricks.as_strided(raw, shape=(a["count"], size * comps), strides=(stride, 1))
            return np.ascontiguousarray(out).view(dtype).reshape(-1, comps)
        return np.frombuffer(buffers[view["buffer"]], dtype=dtype, count=count, offset=offset).reshape(-1, comps)

    def matrix_of(node):
        if "matrix" in node:
            return np.array(node["matrix"], dtype=np.float64).reshape(4, 4).T
        m = np.eye(4)
        if "scale" in node:
            m = m @ np.diag(list(node["scale"]) + [1.0])
        if "rotation" in node:
            x, y, z, w = node["rotation"]
            r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 0],
                          [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 0],
                          [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), 0],
                          [0, 0, 0, 1]])
            m = r @ m
        if "translation" in node:
            t = np.eye(4)
            t[:3, 3] = node["translation"]
            m = t @ m
        return m

    tris = []

    def walk(index, parent):
        node = g["nodes"][index]
        m = parent @ matrix_of(node)
        if "mesh" in node:
            for prim in g["meshes"][node["mesh"]]["primitives"]:
                if prim.get("mode", 4) != 4:
                    continue
                pos = accessor(prim["attributes"]["POSITION"], 3).astype(np.float64)
                idx = accessor(prim["indices"], 1).reshape(-1) if "indices" in prim else np.arange(len(pos))
                world = pos @ m[:3, :3].T + m[:3, 3]
                world[:, 1] *= -1.0
                world[:, 2] *= -1.0
                tris.append(world[idx.reshape(-1, 3)])
        for child in node.get("children", []):
            walk(child, m)

    scene = g["scenes"][g.get("scene", 0)]
    for root in scene["nodes"]:
        walk(root, np.eye(4))
    return np.concatenate(tris) if tris else np.zeros((0, 3, 3))


def sample_triangles(tris, step=STEP):
    """Points on the triangles, no two neighbours further apart than about `step`: an (M, 3) array."""
    if len(tris) == 0:
        return np.zeros((0, 3))
    edges = np.stack([tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 1], tris[:, 0] - tris[:, 2]], axis=1)
    longest = np.linalg.norm(edges, axis=2).max(axis=1)
    ks = np.clip(np.ceil(longest / step).astype(int), 1, 400)
    out = []
    for k in np.unique(ks):
        group = tris[ks == k]
        ii, jj = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing="ij")
        keep = ii + jj <= k
        a = (ii[keep] / k)[:, None]
        b = (jj[keep] / k)[:, None]
        c = 1.0 - a - b
        for start in range(0, len(group), max(1, 2_000_000 // len(a))):
            chunk = group[start:start + max(1, 2_000_000 // len(a))]
            pts = chunk[:, None, 0, :] * c + chunk[:, None, 1, :] * a + chunk[:, None, 2, :] * b
            out.append(pts.reshape(-1, 3))
    return np.concatenate(out)


def cell_of(x, z):
    return int(math.floor(x / CELL)), int(math.floor(z / CELL))


def cell_centre(ix, iz):
    return (ix + 0.5) * CELL, (iz + 0.5) * CELL


class FloorGrid:
    """The navmesh's walkable cells and their floor heights (game y; a cell can have several floors)."""

    def __init__(self, navmesh):
        self.floors = {}
        for tris, _mn, _mx in navmesh.polys:
            for tri in tris:
                # detour space (x, -y, -z) -> game
                pts = [(v[0], -v[1], -v[2]) for v in tri]
                xs = [p[0] for p in pts]
                zs = [p[2] for p in pts]
                for ix in range(int(math.floor(min(xs) / CELL)), int(math.floor(max(xs) / CELL)) + 1):
                    for iz in range(int(math.floor(min(zs) / CELL)), int(math.floor(max(zs) / CELL)) + 1):
                        cx, cz = cell_centre(ix, iz)
                        h = _tri_height(pts, cx, cz)
                        if h is None:
                            continue
                        lst = self.floors.setdefault((ix, iz), [])
                        if all(abs(h - o) > 0.5 for o in lst):
                            lst.append(h)

    def walkable(self, x, y, z, tol=2.5):
        lst = self.floors.get(cell_of(x, z))
        return lst is not None and any(abs(h - y) <= tol for h in lst)


def _tri_height(pts, x, z):
    (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = pts
    d = (z1 - z2) * (x0 - x2) + (x2 - x1) * (z0 - z2)
    if abs(d) < 1e-9:
        return None
    a = ((z1 - z2) * (x - x2) + (x2 - x1) * (z - z2)) / d
    b = ((z2 - z0) * (x - x2) + (x0 - x2) * (z - z2)) / d
    c = 1 - a - b
    if a >= -1e-5 and b >= -1e-5 and c >= -1e-5:
        return a * y0 + b * y1 + c * y2
    return None


def drawn_floors(tris, grid):
    """{cell: [game y]}: the drawn upward-facing surfaces at the walkable cells' centres, near a navmesh floor.

    The navmesh's detail heights may be off by up to a yalm (detailSampleMaxError), so the band is measured
    from the drawn floor where there is one."""
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    length = np.linalg.norm(n, axis=1) + 1e-12
    up = (-n[:, 1] / length) > 0.7  # game y is down: an upward face has a negative y normal (either winding)
    up |= (n[:, 1] / length) > 0.7
    out = {}
    for tri in tris[up]:
        pts = [tuple(v) for v in tri]
        xs = [p[0] for p in pts]
        zs = [p[2] for p in pts]
        for ix in range(int(math.floor(min(xs) / CELL)), int(math.floor(max(xs) / CELL)) + 1):
            for iz in range(int(math.floor(min(zs) / CELL)), int(math.floor(max(zs) / CELL)) + 1):
                navs = grid.floors.get((ix, iz))
                if not navs:
                    continue
                cx, cz = cell_centre(ix, iz)
                h = _tri_height(pts, cx, cz)
                if h is not None and any(abs(h - f) <= FLOOR_TOL for f in navs):
                    out.setdefault((ix, iz), []).append(h)
    return out


def band_cells(points, grid, floors=None):
    """{(ix, iz, floor y)}: walkable cells with drawn geometry in their body band."""
    out = set()
    if len(points) == 0:
        return out
    ix = np.floor(points[:, 0] / CELL).astype(np.int64)
    iz = np.floor(points[:, 2] / CELL).astype(np.int64)
    ys = points[:, 1]
    keys = {}
    for k, (a, b) in enumerate(zip(ix.tolist(), iz.tolist())):
        if (a, b) in grid.floors:
            keys.setdefault((a, b), []).append(k)
    for cell, idx in keys.items():
        ycell = ys[idx]
        for nav_floor in grid.floors[cell]:
            # only cells away from the navmesh's edge: a wall that has collision is already an edge of the
            # navmesh, and its drawn face there is no obstacle the navmesh lacks
            if not all(any(abs(f - nav_floor) <= FLOOR_TOL for f in grid.floors.get((cell[0] + dx, cell[1] + dz), []))
                       for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                continue
            floor = nav_floor
            if floors and cell in floors:
                near = [h for h in floors[cell] if abs(h - nav_floor) <= FLOOR_TOL]
                if near:
                    floor = max(near)  # the lowest drawn surface: y is down
            above = floor - ycell  # y is down
            if np.any((above >= BAND_LOW) & (above <= BAND_HIGH)):
                out.add((cell[0], cell[1], round(floor, 2)))
    return out


def dilate(cells, grid):
    """The blocked cells and their eight neighbours that are walkable on the same floor: closes the gaps
    between the samples of thin parts (posts, legs) and keeps a person's body (about half a yalm wide)
    out of the obstacle, not only its centre."""
    out = set(cells)
    for ix, iz, y in cells:
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                for f in grid.floors.get((ix + dx, iz + dz), []):
                    if abs(f - y) <= FLOOR_TOL:
                        out.add((ix + dx, iz + dz, y))
    return out


def merge_boxes(cells):
    """Blocked cells -> boxes { x1, z1, x2, z2, y }: runs along x, then runs of equal runs along z.
    y is the floor the box stands on (the box covers the body band above it)."""
    by_floor = {}
    for ix, iz, y in cells:
        by_floor.setdefault(round(y * 2) / 2, set()).add((ix, iz))
    boxes = []
    for y, cs in sorted(by_floor.items()):
        runs = {}
        for iz in sorted({c[1] for c in cs}):
            xs = sorted(c[0] for c in cs if c[1] == iz)
            start = prev = xs[0]
            for x in xs[1:] + [None]:
                if x is not None and x == prev + 1:
                    prev = x
                    continue
                runs.setdefault((start, prev), []).append(iz)
                if x is not None:
                    start = prev = x
        for (x0, x1), izs in sorted(runs.items()):
            zstart = zprev = izs[0]
            for iz in izs[1:] + [None]:
                if iz is not None and iz == zprev + 1:
                    zprev = iz
                    continue
                boxes.append((x0 * CELL, zstart * CELL, (x1 + 1) * CELL, (zprev + 1) * CELL, y))
                if iz is not None:
                    zstart = zprev = iz
    return boxes


def model_footprint(path):
    """Boxes { x1, z1, x2, z2 } (model frame, base at y 0) of a decoration model's body band."""
    tris = load_gltf_triangles(path)
    pts = sample_triangles(tris)
    # load_gltf_triangles negates y: the model's base is at game y 0 and up is negative
    above = -pts[:, 1]
    sel = pts[(above >= BAND_LOW) & (above <= BAND_HIGH)]
    cells = {(int(math.floor(p[0] / CELL)), int(math.floor(p[2] / CELL))) for p in sel}
    # the same closing as dilate(): a cell around every sampled one
    cells = {(ix + dx, iz + dz, 0.0) for ix, iz in cells for dx in (-1, 0, 1) for dz in (-1, 0, 1)}
    return [(b[0], b[1], b[2], b[3]) for b in merge_boxes(cells)]


def place(boxes, x, y, z, rot):
    """A model's footprint boxes placed at (x, y, z) facing rot (0-255): world-axis boxes around each
    turned box. The engine (engine.lua obstacleBoxes) turns them the same way."""
    a = rot / 256.0 * 2.0 * math.pi
    ca, sa = math.cos(a), math.sin(a)
    out = []
    for x1, z1, x2, z2 in boxes:
        xs, zs = [], []
        for px, pz in ((x1, z1), (x2, z1), (x1, z2), (x2, z2)):
            xs.append(x + px * ca + pz * sa)
            zs.append(z - px * sa + pz * ca)
        out.append((min(xs), min(zs), max(xs), max(zs), y))
    return out


def inside(boxes, x, y, z, margin=0.0):
    """True when the point is in the body band column of a box (on its floor, within a yalm and a half)."""
    for x1, z1, x2, z2, by in boxes:
        if x1 - margin <= x <= x2 + margin and z1 - margin <= z <= z2 + margin and abs(y - by) <= 1.5:
            return True
    return False


def read_lua_decorations(text, zone_ids):
    """The decorations of scripts/events/*.lua data tables: {zone id: [(rot, x, y, z, model)]}.
    An entry is { rot, x, y, z, '0x0000<model, low byte first>...' } under [xi.zone.<NAME>]."""
    import re
    names = {230: "SOUTHERN_SAN_DORIA", 231: "NORTHERN_SAN_DORIA", 232: "PORT_SAN_DORIA"}
    out = {}
    for zid in zone_ids:
        m = re.search(r"\[xi\.zone\.%s\]\s*=\s*\{(.*?)\n    \}," % names[zid], text, re.S)
        if not m:
            continue
        for e in re.finditer(r"\{\s*(-?\d+),\s*(-?[\d.]+),\s*(-?[\d.]+)\s*(?:\+ verticalOffset)?,\s*(-?[\d.]+),\s*'0x0000([0-9A-Fa-f]{4})", m.group(1)):
            raw = e.group(5)
            model = int(raw[2:4] + raw[0:2], 16)
            out.setdefault(zid, []).append((int(e.group(1)), float(e.group(2)), float(e.group(3)), float(e.group(4)), model))
    return out
