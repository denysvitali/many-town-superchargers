"""Cut stamped panel joints into the shared painted shell."""

import numpy as np
import shapely as g


def _triangles(cuts):
    # GEOS returns empty geometries as well as multipolygons where the cut
    # bisects a face. Retain the owning triangle for interpolation.
    pieces, ids = g.get_parts(cuts, return_index=True)
    tris, parents = g.get_parts(g.constrained_delaunay_triangles(pieces), return_index=True)
    xy = g.get_coordinates(tris).reshape(-1, 4, 2)[:, :3]
    return xy, ids[parents]


def _unit(a):
    return a / np.maximum(1e-12, np.linalg.norm(a, axis=-1, keepdims=True))


def recess(m, paths, axis, region, width=0.0029, roll=0.00145):
    """Cut projected curves in one continuous panel, then roll the two lips inward."""
    basis = np.asarray(axis, dtype=float)
    _, materials = m.nodes["Body"]
    points, normals, index = materials["paint"]

    # Transform positions and normals into the author's axes.
    def car(v):
        return np.asarray(v)[:, [2, 0, 1]] * (-1, -1, 1)

    p, n, faces = car(points), car(normals), np.asarray(index, dtype=int).reshape(-1, 3)
    xy = p @ basis.T
    paths = [np.array(path) @ basis.T for path in paths]
    guide = g.simplify(g.MultiLineString(paths), 0.00014)
    lip = width * 0.5
    inner = g.buffer(guide, lip, quad_segs=2, join_style="mitre")
    outer = g.buffer(guide, lip + roll, quad_segs=2, join_style="mitre")
    g.prepare(outer)
    a, b = np.array(outer.bounds).reshape(2, 2)
    cand = np.flatnonzero(
        region(*p[faces].mean(axis=1).T)
        & (xy[faces].min(1) < b).all(1)
        & (xy[faces].max(1) > a).all(1)
    )
    diff = xy[faces[cand, 1:]] - xy[faces[cand, :1]]
    small = abs(np.linalg.det(diff)) < 1e-10
    cand = cand[~small]
    triangles = g.polygons(xy[faces[cand]])
    hit = g.intersects(outer, triangles)
    ids = cand[hit]
    triangles = triangles[hit]
    idx = faces[ids]
    kept = np.delete(faces, ids, axis=0)
    corners = xy[idx]
    transform = np.linalg.inv(corners[:, 1:] - corners[:, :1])
    ring = g.difference(outer, inner)

    def make(cuts, mat, style):
        sites, owner = _triangles(cuts)
        # Match winding in the projection plane even on mirrored body panels.
        diff = sites[:, 1:] - sites[:, :1]
        flip = (np.linalg.det(diff) * np.linalg.det(transform[owner])) < 0
        sites[flip] = sites[flip, ::-1, :]
        coords = sites.reshape(-1, 2)
        face = np.repeat(owner, 3)
        dv = coords - corners[face, 0]
        b = np.einsum("ij,ijk->ik", dv, transform[face])
        w = np.column_stack((1 - b.sum(1), b))
        sel = idx[face]
        point = np.einsum("ij,ijk->ik", w, p[sel])
        normal = _unit(np.einsum("ij,ijk->ik", w, n[sel]))
        if style == "lip":
            nearest = g.get_coordinates(g.shortest_line(guide, g.points(coords))).reshape(-1, 2, 2)[
                :, 0
            ]
            inward = nearest - coords
            near = np.clip(1 - (np.linalg.norm(inward, axis=1, keepdims=True) - lip) / roll, 0, 1)
            away = inward @ basis
            away = _unit(away - (away * normal).sum(1, keepdims=True) * normal)
            theta = near * 1.16
            point -= normal * roll * (1 - np.cos(theta))
            normal = normal * np.cos(theta) + away * np.sin(theta)
        elif style == "well":
            point -= normal * roll * (1 - np.cos(1.16))
        store(materials.setdefault(mat, ([], [], [])), point, normal)

    index[:] = kept.reshape(-1).tolist()
    make(g.difference(triangles, outer), "paint", "body")
    make(g.intersection(triangles, ring), "paint", "lip")
    make(g.intersection(triangles, inner), "gap", "well")


def store(mesh, p, n):
    pos, norm, indices = mesh
    p = np.asarray(p[:, [1, 2, 0]] * (-1, 1, -1), dtype="f")
    n = np.asarray(n[:, [1, 2, 0]] * (-1, 1, -1), dtype="f")
    a, b, c = p.reshape(-1, 3, 3).transpose(1, 0, 2)
    keep = np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-12
    idx = np.repeat(keep, 3)
    vs = np.column_stack([p[idx], n[idx]])
    _, first, key = np.unique(vs, axis=0, return_index=True, return_inverse=True)
    indices.extend((key + len(pos)).reshape(-1).tolist())
    pos.extend(map(tuple, vs[first, :3].tolist()))
    norm.extend(map(tuple, vs[first, 3:].tolist()))
