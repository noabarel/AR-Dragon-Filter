"""Track the phone's screen (the camera app's viewfinder rectangle) through a plate, for screen replacement.

    C:/Users/noaba/.venvs/dragon-post/Scripts/python.exe tools/screen_track.py A001_C581_25p 505,375 805,380 795,920 495,920

The four points are the viewfinder's corners in frame 0 (plate px, TL TR BR BL), rough is fine.

Each frame, starting from where the screen should be (last frame + its velocity):
  1. every side is searched across its line for the screen's edge: a dark→bright step whose outside
     is really dark (the black border), so a white bar inside the picture doesn't count;
  2. all four sides are fitted together as one rectangle seen at an angle (an affine map of the unit
     square, robust: edge points that don't fit — a thumb, hair, the picture — drop out; where a side
     isn't seen, the prediction holds it);
  3. each side that is clearly seen gets its own straight line (the screen's slight perspective), as
     long as it stays within a few px of the joint fit;
then a light smoothing over ±2 frames.

Writes screen/<plate>_quad_edges.json ({frames, quad: [[TL, TR, BR, BL] per frame], seen: [sides seen]});
tools/screen_track_ui.py then locks it onto the app's red buttons.
"""
import json, os, sys
import numpy as np, cv2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Post Production Route/
SAMPLES = 48          # points along each side
SEARCH = (32, 72)     # px across the side: normal, then wider if the screen isn't found (fast pans)
MIN_STEP = 10.0       # grey levels across the edge
DARK = 55.0           # the border just outside the edge is darker than this…
RATIO = 0.6           # …and darker than this share of just inside
CORNERS = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float)   # TL TR BR BL in the unit square
SIDES = [(0, 1, 'v', 0.0), (1, 2, 'u', 1.0), (2, 3, 'v', 1.0), (3, 0, 'u', 0.0)]  # top right bottom left


def side_edges(gray, A, B, centre, search):
    d = B - A
    n = np.array([-d[1], d[0]]) / np.linalg.norm(d)
    if np.dot(centre - (A + B) / 2, n) < 0:
        n = -n                                        # n points into the screen
    t = np.linspace(0.06, 0.94, SAMPLES)[:, None]
    s = np.arange(-search - 8, search + 9)[None, :]
    P = A + t * d
    X = (P[:, 0:1] + s * n[0]).astype(np.float32)
    Y = (P[:, 1:2] + s * n[1]).astype(np.float32)
    prof = cv2.remap(gray, X, Y, cv2.INTER_LINEAR)     # (S, ·): outside → inside
    best_pts = []
    for row, p in zip(prof, P):
        out = np.convolve(row, np.ones(5) / 5, mode='same')
        cand = []
        for k in range(8, len(row) - 8):
            o, i = out[k - 4], out[k + 4]
            if i - o > MIN_STEP and o < DARK and o < RATIO * i:
                cand.append((row[k + 1] - row[k - 1], k))
        if cand:
            g, k = max(cand)
            best_pts.append(p + (k - 8 - search) * n)
        else:
            best_pts.append(None)
    return best_pts


def fit_affine(pts_by_side, pred, w_prior):
    """Unit square → image, through the side edge points (robust) and the predicted corners (weak)."""
    rows_u, rhs_u, w_u, rows_v, rhs_v, w_v, tags = [], [], [], [], [], [], []
    for (i, j, axis, val), pts in zip(SIDES, pts_by_side):
        for p in pts:
            if p is None:
                continue
            r = [p[0], p[1], 1.0]
            (rows_u if axis == 'u' else rows_v).append(r)
            (rhs_u if axis == 'u' else rhs_v).append(val)
            (w_u if axis == 'u' else w_v).append(1.0)
    for c, uv in zip(pred, CORNERS):                  # the prediction holds what isn't seen
        rows_u.append([c[0], c[1], 1.0]); rhs_u.append(uv[0]); w_u.append(w_prior)
        rows_v.append([c[0], c[1], 1.0]); rhs_v.append(uv[1]); w_v.append(w_prior)
    sol = []
    for rows, rhs, w in ((rows_u, rhs_u, w_u), (rows_v, rhs_v, w_v)):
        R, y, w = np.array(rows), np.array(rhs), np.array(w)
        for _ in range(6):                            # reweighted: far points count less, then not at all
            sw = np.sqrt(w)
            x = np.linalg.lstsq(R * sw[:, None], y * sw, rcond=None)[0]
            res = np.abs(R @ x - y)
            scale = 1 / max(np.hypot(x[0], x[1]), 1e-9)   # canonical units → px
            px = res * scale
            w = np.where(w == w_prior, w_prior, np.where(px < 2.5, 1.0, np.where(px < 6, 0.3, 0.0)))
        sol.append(x)
    M = np.array([sol[0], sol[1], [0, 0, 1]])        # image → unit square
    A = np.linalg.inv(M)
    quad = (A @ np.c_[CORNERS, np.ones(4)].T).T[:, :2]
    return quad, M


def refine_sides(quad, M, pts_by_side):
    """Each side seen well enough gets its own line (perspective), if it stays near the joint fit."""
    lines, seen = [], 0
    for (i, j, axis, val), pts in zip(SIDES, pts_by_side):
        A, B = quad[i], quad[j]
        d = (B - A) / np.linalg.norm(B - A)
        P = np.array([p for p in pts if p is not None]) if any(p is not None for p in pts) else np.zeros((0, 2))
        line = (A, d)
        if len(P) >= 0.45 * SAMPLES:
            dist = np.abs((P - A) @ np.array([-d[1], d[0]]))
            inl = P[dist < 4]
            if len(inl) >= 0.45 * SAMPLES:
                vx, vy, x0, y0 = cv2.fitLine(inl.astype(np.float32), cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
                q, e = np.array([x0, y0]), np.array([vx, vy])
                nrm = np.array([-e[1], e[0]])
                if max(abs((A - q) @ nrm), abs((B - q) @ nrm)) < 5:
                    line = (q, e)
                seen += 1
        lines.append(line)
    out = []
    for k in range(4):
        (p, d), (q, e) = lines[(k - 1) % 4], lines[k]
        Mx = np.array([d, -e]).T
        if abs(np.linalg.det(Mx)) < 1e-6:
            return quad, seen
        a = np.linalg.solve(Mx, q - p)[0]
        out.append(p + a * d)
    return np.array(out), seen


def plausible(quad, prev):
    area = lambda q: 0.5 * abs(np.dot(q[:, 0], np.roll(q[:, 1], 1)) - np.dot(q[:, 1], np.roll(q[:, 0], 1)))
    return cv2.isContourConvex(quad.astype(np.float32)) and 0.85 < area(quad) / area(prev) < 1.18


def track_frame(gray, pred, prev):
    for search in SEARCH:
        q = pred.copy()
        for _ in range(3):                            # find edges near q, refit, again from the refit
            centre = q.mean(0)
            pts = [side_edges(gray, q[i], q[j], centre, search) for i, j, _, _ in SIDES]
            n_pts = sum(p is not None for side in pts for p in side)
            q_aff, M = fit_affine(pts, pred, w_prior=4.0)
            q, seen = refine_sides(q_aff, M, pts)
            search = SEARCH[0]
        if seen >= 2 and plausible(q, prev):
            return q, seen
    return pred, 0                                    # nothing to go on: the prediction


def run(grays, frames, start_quad):
    """Track through `frames` (in that order) from start_quad at the first one."""
    quads, seen = {}, {}
    hist = []
    for f in frames:
        gray = cv2.GaussianBlur(grays[f].astype(np.float32), (0, 0), 1.2)
        if not hist:
            pred = prev = start_quad
        else:
            prev = hist[-1][0]
            vel = hist[-1][0] - hist[-2][0] if len(hist) >= 2 and hist[-1][1] >= 2 and hist[-2][1] >= 2 else 0
            pred = prev + 0.8 * vel
        q, s = track_frame(gray, pred, prev)
        if not hist and s < 2:
            q = start_quad                            # a key the edges don't confirm: trust the key
        hist.append((q, s))
        quads[f], seen[f] = q, s
    return quads, seen


def main(plate, seed):
    cap = cv2.VideoCapture(os.path.join(ROOT, 'plates', plate + '.mov'))
    N = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    grays = []
    for f in range(N):
        ok, im = cap.read()
        if not ok:
            break
        grays.append(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY))
    N = len(grays)
    # keys: corners set by hand where tracking alone can't hold (whip pans, hair); else the seed at 0
    keys_path = os.path.join(ROOT, 'screen', plate + '_keys.json')
    keys = {0: np.array(seed, float)} if seed else {}
    if os.path.exists(keys_path):
        with open(keys_path, encoding='utf-8') as fh:
            keys.update({int(k): np.array(v, float) for k, v in json.load(fh).items() if not k.startswith('_')})
    kf = sorted(keys)
    print(f'{N} frames, keys at {kf}')
    # each stretch between two keys is tracked forward from the first and backward from the second
    fw_q, fw_s, bw_q, bw_s = {}, {}, {}, {}
    for a, b in zip(kf, kf[1:] + [N - 1]):
        q, s = run(grays, range(a, b + 1), keys[a]); fw_q.update(q); fw_s.update(s)
        if b in keys and b != a:
            q, s = run(grays, range(b, a - 1, -1), keys[b]); bw_q.update(q); bw_s.update(s)
    quads, seen = [None] * N, [0] * N
    for f in range(N):
        cands = [(fw_q[f], fw_s[f])] if f in fw_q else []
        if f in bw_q:
            cands.append((bw_q[f], bw_s[f]))
        good = [(q, s) for q, s in cands if s >= 2]
        if len(good) == 2:
            a = max(k for k in kf if k <= f); b = min([k for k in kf if k >= f] + [N - 1])
            t = 0.5 if b == a else (f - a) / (b - a)  # trust the nearer key's run more
            if np.abs(good[0][0] - good[1][0]).max() < 10:
                quads[f], seen[f] = good[0][0] * (1 - t) + good[1][0] * t, max(good[0][1], good[1][1])
            else:                                     # they disagree: the one seeing more sides
                quads[f], seen[f] = max(good, key=lambda g: g[1])
        elif good:
            quads[f], seen[f] = good[0]
        if f in keys and seen[f] < 2:
            quads[f], seen[f] = keys[f], 1           # the key itself
    # what nothing saw: in between the nearest frames that were seen (or keyed)
    have = [f for f in range(N) if quads[f] is not None]
    for f in range(N):
        if quads[f] is None:
            a = max([h for h in have if h < f], default=None); b = min([h for h in have if h > f], default=None)
            if a is None or b is None:
                quads[f] = quads[a if b is None else b]
            else:
                t = (f - a) / (b - a)
                quads[f] = quads[a] * (1 - t) + quads[b] * t
    for f in range(0, N, 100):
        print(f'frame {f}: {seen[f]}/4 sides, quad {np.round(quads[f]).astype(int).tolist()}')
    Q = np.array(quads)
    k = np.array([1, 2, 3, 2, 1], float) / 9
    Qs = Q.copy()
    for c in range(4):
        for a in range(2):
            Qs[:, c, a] = np.convolve(np.pad(Q[:, c, a], 2, mode='edge'), k, mode='valid')
    out_dir = os.path.join(ROOT, 'screen')
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, plate + '_quad_edges.json'), 'w', encoding='utf-8') as fh:
        json.dump({'plate': plate, 'width': W, 'height': H, 'frames': len(Qs), 'order': 'TL TR BR BL',
                   'quad': np.round(Qs, 2).tolist(), 'seen': seen}, fh)
    print(f'{len(Qs)} frames; sides seen: 4 in {seen.count(4)}, 3 in {seen.count(3)}, 2 in {seen.count(2)}, '
          f'none (held) in {seen.count(0) + seen.count(1)}')


if __name__ == '__main__':
    main(sys.argv[1], [[float(v) for v in a.split(',')] for a in sys.argv[2:6]])
