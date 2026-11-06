"""Rotation-only camera solve ("nodal pan") from the 2D tracks — for a phone that mostly turns in place.

    C:/Users/noaba/.venvs/dragon-post/Scripts/python.exe tools/solve_rotation.py IMG_6732_25p

Blender's full solve can't settle on this shot (the phone barely moves, so depth is undefined). Here
every frame gets only a rotation: each track is a direction in the world, and each frame's rotation is
the one that best maps what it sees onto those directions (RANSAC, so her and other movers are left
out), refined back and forth a few times. The focal length is the one with the smallest error.

Reads solve/<plate>_tracks.json (tools/export_tracks.py), writes solve/<plate>_world.json:
  metres, Z up (the phone's average up), the phone fixed at CAM_HEIGHT above an assumed floor (z = 0),
  frame 0 looking along +Y; cams[f] = {C, R (columns = camera right / up / back), filled, err};
  points = the track directions, placed POINT_DIST m out (for the director's overlay).
"""
import json, os, sys, time
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Post Production Route/
CAM_HEIGHT = 1.35       # m — the floor is assumed this far under the phone
POINT_DIST = 8.0        # m — where the overlay draws the track directions
INLIER_PX = 3.0
MIN_OBS = 6
rng = np.random.default_rng(7)


def kabsch(b, L):
    """R with R @ b_i ≈ L_i (rows are unit vectors)."""
    U, _, Vt = np.linalg.svd(b.T @ L)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    return Vt.T @ np.diag([1, 1, d]) @ U.T


def ransac_rotation(bb, LL, thr, iters=60):
    """R with R @ bb ≈ LL for the largest agreeing subset (angles < thr). None if too few agree."""
    best, best_in = None, None
    for _ in range(iters):
        s = rng.choice(len(bb), 3, replace=False)
        Rc = kabsch(bb[s], LL[s])
        inl = np.linalg.norm(bb @ Rc.T - LL, axis=1) < thr
        if best_in is None or inl.sum() > best_in.sum():
            best, best_in = Rc, inl
    if best_in.sum() < MIN_OBS:
        return None, None
    Rc = kabsch(bb[best_in], LL[best_in])
    return Rc, np.linalg.norm(bb @ Rc.T - LL, axis=1) < thr


def chain(obs, R, N, f, cx, cy):
    """Frames the solve lost: walk on from the nearest solved frame, frame to frame (rotation that most
    tracks shared by the two frames agree on). Drifts, but follows whip pans. Returns the frames it set."""
    pos = {fr: dict(zip(ids, xy)) for fr, (ids, xy) in obs.items()}

    def step(prev, fr):
        a, b = pos.get(prev, {}), pos.get(fr, {})
        common = [t for t in b if t in a]
        if len(common) >= MIN_OBS:
            bp = bearings(np.array([a[t] for t in common]), f, cx, cy)
            bf = bearings(np.array([b[t] for t in common]), f, cx, cy)
            dR, _ = ransac_rotation(bf, bp, 4.0 / f, iters=100)   # bp ≈ dR @ bf
            if dR is not None:
                return R[prev] @ dR
        return R[prev]                                            # nothing to go on: hold

    done = set()
    for fr in range(1, N):                 # on from each solved stretch
        if R[fr] is None and R[fr - 1] is not None:
            R[fr] = step(fr - 1, fr)
            done.add(fr)
    for fr in range(N - 2, -1, -1):        # and back, before the first one
        if R[fr] is None and R[fr + 1] is not None:
            R[fr] = step(fr + 1, fr)
            done.add(fr)
    return done


def bearings(xy, f, cx, cy):
    v = np.stack([(xy[:, 0] - cx) / f, -(xy[:, 1] - cy) / f, -np.ones(len(xy))], 1)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def reproj_px(R, L, xy, f, cx, cy):
    pc = L @ R                      # = (R^T L_i)^T
    z = np.maximum(-pc[:, 2], 1e-6)
    return np.hypot(cx + f * pc[:, 0] / z - xy[:, 0], cy - f * pc[:, 1] / z - xy[:, 1])


def solve(obs, N, f, cx, cy, iters=4, verbose=False):
    """obs[frame] = (track ids, xy).  Returns rotations, track directions, per-frame median error."""
    B = {fr: (ids, bearings(xy, f, cx, cy), xy) for fr, (ids, xy) in obs.items()}
    order = sorted(B, key=lambda fr: -len(B[fr][0]))
    start = min(fr for fr in B if len(B[fr][0]) >= 3 * MIN_OBS)
    R = [None] * N
    R[start] = np.eye(3)
    acc = {}
    for t, v in zip(B[start][0], B[start][1]):
        acc[t] = v.copy()
    thr = INLIER_PX / f
    bad = set()

    def fit_frame(fr, L_of):
        ids, b, xy = B[fr]
        keep = [i for i, t in enumerate(ids) if t in L_of and t not in bad]
        if len(keep) < MIN_OBS:
            return None, []
        bb = b[keep]
        LL = np.array([L_of[ids[i]] for i in keep])
        Rc, inl = ransac_rotation(bb, LL, thr)
        if Rc is None:
            return None, []
        return Rc, [ids[keep[i]] for i in np.nonzero(inl)[0]]

    # first pass: walk out from the start frame both ways, growing the set of directions
    for seq in (range(start + 1, N), range(start - 1, -1, -1)):
        for fr in seq:
            if fr not in B:
                continue
            L_of = {t: v / np.linalg.norm(v) for t, v in acc.items()}
            Rc, inl = fit_frame(fr, L_of)
            if Rc is None:
                continue
            R[fr] = Rc
            inl = set(inl)
            ids, b, _ = B[fr]
            for t, v in zip(ids, b):
                w = Rc @ v
                if t not in acc:
                    acc[t] = w.copy()
                elif t in inl:
                    acc[t] += w
    # refine: directions from all frames, drop tracks that don't sit still, re-fit every frame
    for it in range(iters):
        acc = {}
        for fr, (ids, b, _) in B.items():
            if R[fr] is None:
                continue
            for t, v in zip(ids, b):
                acc.setdefault(t, []).append(R[fr] @ v)
        L_of = {t: np.mean(vs, 0) / np.linalg.norm(np.mean(vs, 0)) for t, vs in acc.items() if len(vs) >= 2}
        res = {}
        for fr, (ids, b, xy) in B.items():
            if R[fr] is None:
                continue
            k = [i for i, t in enumerate(ids) if t in L_of]
            if not k:
                continue
            e = reproj_px(R[fr], np.array([L_of[ids[i]] for i in k]), xy[k], f, cx, cy)
            for i, ee in zip(k, e):
                res.setdefault(ids[i], []).append(ee)
        bad = {t for t, e in res.items() if np.median(e) > 2 * INLIER_PX}
        for fr in B:
            Rc, _ = fit_frame(fr, L_of)
            R[fr] = Rc
    # final per-frame error on the tracks that were kept
    err = [None] * N
    allres = []
    for fr, (ids, b, xy) in B.items():
        if R[fr] is None:
            continue
        k = [i for i, t in enumerate(ids) if t in L_of and t not in bad]
        if len(k) < MIN_OBS:
            continue
        e = reproj_px(R[fr], np.array([L_of[ids[i]] for i in k]), xy[k], f, cx, cy)
        e = np.sort(e)[: max(MIN_OBS, int(0.8 * len(e)))]   # the frame's own inliers
        err[fr] = float(np.median(e))
        allres.extend(e)
    score = float(np.median(allres)) if allres else 1e9
    if verbose:
        print(f'  f={f:.0f}: {sum(r is not None for r in R)}/{N} frames, {len(L_of) - len(bad)} still tracks '
              f'({len(bad)} movers), median {score:.3f}px')
    return R, L_of, bad, err, score


def quat(R):
    w = np.sqrt(max(0.0, 1 + np.trace(R))) / 2
    v = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    if w > 1e-6:
        q = np.array([w, *(v / (4 * w))])
    else:  # 180° — rare here
        i = np.argmax(np.diag(R))
        q = np.zeros(4)
        q[i + 1] = 1
    return q / np.linalg.norm(q)


def R_of(q):
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def slerp(a, b, t):
    d = np.dot(a, b)
    if d < 0:
        b, d = -b, -d
    if d > 0.9995:
        q = a + (b - a) * t
        return q / np.linalg.norm(q)
    th = np.arccos(d)
    return (np.sin((1 - t) * th) * a + np.sin(t * th) * b) / np.sin(th)


def main(plate):
    t0 = time.time()
    with open(os.path.join(ROOT, 'solve', plate + '_tracks.json'), encoding='utf-8') as fh:
        tr = json.load(fh)
    W, H, N = tr['width'], tr['height'], tr['frames']
    cx, cy = W / 2, H / 2
    per = {}
    for tid, track in enumerate(tr['tracks']):
        for fr, x, y in track:
            if 0 <= fr < N:
                per.setdefault(fr, ([], []))
                per[fr][0].append(tid)
                per[fr][1].append((x, y))
    obs = {fr: (ids, np.array(xy)) for fr, (ids, xy) in per.items()}
    print(f'{len(tr["tracks"])} tracks over {len(obs)} frames')

    # focal: coarse grid, then finer around the best
    scores = {}
    for f in range(1100, 2301, 200):
        scores[f] = solve(obs, N, f, cx, cy, iters=2, verbose=True)[-1]
    best = min(scores, key=scores.get)
    for step in (100, 50, 25):
        for f in (best - step, best + step):
            if f not in scores:
                scores[f] = solve(obs, N, f, cx, cy, iters=2, verbose=True)[-1]
        best = min(scores, key=scores.get)
    f = float(best)
    R, L, bad, err, score = solve(obs, N, f, cx, cy, iters=5, verbose=True)
    print(f'focal {f:.0f}px (iPhone 1× ≈ 1450–1650 expected), median error {score:.3f}px, {time.time() - t0:.0f}s')

    # world: up = the phone's average up; frame 0's view, levelled, along +Y
    solved = {fr for fr in range(N) if R[fr] is not None}
    up = np.mean([R[fr][:, 1] for fr in solved], 0)
    chained = chain(obs, R, N, f, cx, cy)
    print(f'{len(solved)} frames solved, {len(chained)} chained frame to frame (approximate)')
    known = [fr for fr in range(N) if R[fr] is not None]
    up /= np.linalg.norm(up)
    r0 = R[known[0]]
    fwd = -r0[:, 2] - up * (-r0[:, 2] @ up)
    fwd /= np.linalg.norm(fwd)
    A = np.stack([np.cross(fwd, up), fwd, up])     # rows: world X, Y, Z in solve coordinates
    C = np.array([0.0, 0.0, CAM_HEIGHT])
    cams = []
    for fr in range(N):
        if R[fr] is not None:
            Rw, filled = A @ R[fr], False
        else:
            a = max([k for k in known if k < fr], default=None)
            b = min([k for k in known if k > fr], default=None)
            if a is None or b is None:
                Rw = A @ R[a if b is None else b]
            else:
                Rw = A @ R_of(slerp(quat(R[a]), quat(R[b]), (fr - a) / (b - a)))
            filled = True
        cams.append({'f': fr, 'C': list(C), 'R': [[round(v, 6) for v in row] for row in Rw],
                     'filled': filled or fr in chained,
                     'quality': 'filled' if filled else 'chained' if fr in chained else 'solved',
                     'err': None if err[fr] is None or fr in chained else round(err[fr], 2)})
    pts = [[round(v, 3) for v in C + POINT_DIST * (A @ d)] for t, d in L.items() if t not in bad]
    out = {
        'plate': plate, 'width': W, 'height': H, 'frames': N, 'fps': 25,
        'model': 'rotation', 'focal_px': f, 'principal_px': [cx, cy],
        'units': 'metres', 'up': 'Z (the phone\'s average up)', 'cam_height_m': CAM_HEIGHT, 'floor_found': False,
        'reproj_median_px': score, 'solved_frames': len(solved), 'chained_frames': len(chained),
        'cams': cams, 'points': pts,
    }
    path = os.path.join(ROOT, 'solve', plate + '_world.json')
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(out, fh)
    # how much the phone turns: angle of each frame's view from frame 0's
    v0 = -cams[0]['R'][0][2], -cams[0]['R'][1][2], -cams[0]['R'][2][2]
    ang = [np.degrees(np.arccos(np.clip(np.dot(v0, [-c['R'][0][2], -c['R'][1][2], -c['R'][2][2]]), -1, 1))) for c in cams]
    print('view angle from frame 0 (every 50 frames):', ' '.join(f'{fr}:{ang[fr]:.0f}°' for fr in range(0, N, 50)))
    print('error px (every 50 frames):', ' '.join(f'{fr}:{cams[fr]["err"]}' for fr in range(0, N, 50)))
    gaps = [fr for fr in range(N) if R[fr] is None]
    if gaps:
        runs, s = [], gaps[0]
        for a, b in zip(gaps, gaps[1:] + [None]):
            if b != a + 1:
                runs.append(f'{s}-{a}' if s != a else str(s))
                s = b
        print('filled in (no rotation found):', ', '.join(runs))
    print('->', os.path.relpath(path, ROOT))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'IMG_6732_25p')
