"""Lock the screen track onto the camera app's red buttons (stage 2 after tools/screen_track.py).

    C:/Users/noaba/.venvs/dragon-post/Scripts/python.exe tools/screen_track_ui.py A001_C581_25p

The app draws small red buttons at fixed places on the screen (the timer at the top, an icon in each
corner, the record button). They are pink-red with green ≈ blue, which skin, the basket and the
street lights are not. Where the edge track (screen/<plate>_quad_edges.json) saw all four sides,
the buttons' places on the screen are measured; then every frame, each button is matched to the
nearest such blob and the screen is solved from them (a perspective map from 4+, an affine one
from 3). Where too few show (a thumb, hair, a whip pan), the edge track or, failing that, the
nearest good frames fill in.

Writes screen/<plate>_quad.json (the final track) and screen/<plate>_track.mp4 (to check it:
green = from the buttons, yellow = from the edges, red = filled in).
"""
import json, os, sys
import numpy as np, cv2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Post Production Route/
UNIT = np.float32([[0, 0], [1, 0], [1, 1], [0, 1]])


def ui_blobs(im):
    """Centres of the app's red buttons: red well above both green and blue, green ≈ blue."""
    b, g, r = [im[..., i].astype(np.int16) for i in range(3)]
    m = ((r > 140) & (r - np.maximum(g, b) > 50) & (np.abs(g - b) < 14)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))   # the timer's white digits
    n, _, st, cen = cv2.connectedComponentsWithStats(m)
    keep = (st[1:, 4] >= 25) & (st[1:, 4] <= 5000)
    return cen[1:][keep], st[1:, 4][keep]


def good_shape(q, ref=None, max_move=None):
    """A phone's viewfinder: ~16:9 (1.55–2.05 tall), corners near square, size and place close to ref."""
    s = [np.linalg.norm(q[(i + 1) % 4] - q[i]) for i in range(4)]
    if not cv2.isContourConvex(q.astype(np.float32)) or min(s) < 20:
        return False
    if not 1.55 < (s[1] + s[3]) / (s[0] + s[2]) < 2.05:
        return False
    for i in range(4):
        a, b = q[i - 1] - q[i], q[(i + 1) % 4] - q[i]
        if abs(np.degrees(np.arccos(np.clip(a @ b / np.linalg.norm(a) / np.linalg.norm(b), -1, 1))) - 90) > 15:
            return False
    if ref is not None:
        area = lambda x: 0.5 * abs(np.dot(x[:, 0], np.roll(x[:, 1], 1)) - np.dot(x[:, 1], np.roll(x[:, 0], 1)))
        if not 0.8 < area(q) / area(ref) < 1.25:
            return False
        if max_move is not None and np.abs(q - ref).max() > max_move:
            return False
    return True


def solve(quad_pred, layout, blobs, radius, ref=None, max_move=None):
    """Match each button to the nearest blob around where the predicted screen puts it; solve the screen.
    5+ agreeing buttons: perspective; 3–4: affine (a 4th button then checks the other three)."""
    H = cv2.getPerspectiveTransform(UNIT, quad_pred.astype(np.float32))
    expect = cv2.perspectiveTransform(layout[None].astype(np.float32), H)[0]
    src, dst, used = [], [], set()
    for k, e in enumerate(expect):
        if not len(blobs):
            break
        d = np.linalg.norm(blobs - e, axis=1)
        j = int(np.argmin(d))
        if d[j] < radius and j not in used:
            used.add(j)
            src.append(layout[k]); dst.append(blobs[j])
    if len(src) < 3:
        return None, len(src)
    src, dst = np.float32(src), np.float32(dst)
    Hn = None
    if len(src) >= 5:
        Hh, inl = cv2.findHomography(src, dst, cv2.RANSAC, 3.0)
        if Hh is not None and inl.sum() >= 5:
            Hn = Hh
    if Hn is None:
        if len(src) >= 4:
            A, inl = cv2.estimateAffine2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=3.0)
            if A is None or inl.sum() < 4:
                return None, len(src)
        else:
            A = cv2.getAffineTransform(src, dst)
        Hn = np.vstack([A, [0, 0, 1]])
    quad = cv2.perspectiveTransform(UNIT[None], Hn)[0].astype(float)
    w = np.linalg.norm(quad[1] - quad[0])
    err = np.linalg.norm(cv2.perspectiveTransform(src[None], Hn)[0] - dst, axis=1)
    if np.sort(err)[-2 if len(err) >= 5 else -1] > max(3.0, 0.015 * w):
        return None, len(src)
    if len(src) == 3 and max_move is not None:
        max_move = min(max_move, 0.15 * w)          # nothing checks three points but the motion
    if not good_shape(quad, ref, max_move):
        return None, len(src)
    return quad, len(src)


def main(plate):
    sdir = os.path.join(ROOT, 'screen')
    with open(os.path.join(sdir, plate + '_quad_edges.json'), encoding='utf-8') as fh:
        E = json.load(fh)
    QE, seen = np.array(E['quad']), E['seen']
    cap = cv2.VideoCapture(os.path.join(ROOT, 'plates', plate + '.mov'))
    N = len(QE)
    frames_blobs = []
    for f in range(N):
        ok, im = cap.read()
        frames_blobs.append(ui_blobs(im)[0] if ok else np.zeros((0, 2)))

    # 1. where the buttons sit on the screen, from frames whose edges were all seen
    rough = np.float32([[0.491, 0.053], [0.141, 0.065], [0.835, 0.074], [0.147, 0.871], [0.825, 0.863], [0.5, 0.93]])
    names = ['timer', 'icon TL', 'icon TR', 'icon BL', 'icon BR', 'record']
    pos = [[] for _ in rough]
    for f in range(N):
        if seen[f] != 4 or not len(frames_blobs[f]):
            continue
        Hi = cv2.getPerspectiveTransform(QE[f].astype(np.float32), UNIT)
        u = cv2.perspectiveTransform(frames_blobs[f][None].astype(np.float32), Hi)[0]
        for k, r in enumerate(rough):
            d = np.linalg.norm(u - r, axis=1)
            j = int(np.argmin(d))
            if d[j] < 0.06:
                pos[k].append(u[j])
    layout, kept = [], []
    for k, p in enumerate(pos):
        if len(p) >= 20:
            layout.append(np.median(p, 0)); kept.append(names[k])
            print(f'{names[k]:8s} at {np.round(layout[-1], 3)} (from {len(p)} frames, spread {np.round(np.std(p, 0), 3)})')
    layout = np.array(layout)

    # 2. every frame: from the last good screen (+ its motion), else the edge track
    quads, src = [None] * N, ['fill'] * N
    hist = []
    for f in range(N):
        cands = []
        recent = hist and f - hist[-1][0] <= 3
        if recent:
            q = hist[-1][1]
            if len(hist) >= 2 and hist[-1][0] - hist[-2][0] == 1:
                q = q + 0.8 * (hist[-1][1] - hist[-2][1]) * (f - hist[-1][0])
            cands.append(q)
        cands.append(QE[f])
        for qp in cands:
            w = np.linalg.norm(qp[1] - qp[0])
            # with a recent good frame the screen can't have jumped far; without one, the shape must hold
            ref, move = (hist[-1][1], 0.35 * w * (f - hist[-1][0])) if recent else (None, None)
            q, n = solve(qp, layout, frames_blobs[f], 0.18 * w, ref, move)
            if q is not None:
                quads[f], src[f] = q, 'ui'
                hist.append((f, q))
                break
        if quads[f] is None and seen[f] >= 3 and good_shape(QE[f], hist[-1][1] if recent else None):
            quads[f], src[f] = QE[f], 'edges'
    # 3. the rest: in between the nearest frames that are known
    have = [f for f in range(N) if quads[f] is not None]
    for f in range(N):
        if quads[f] is None:
            a = max([h for h in have if h < f], default=None); b = min([h for h in have if h > f], default=None)
            quads[f] = quads[a if b is None else b] if a is None or b is None else \
                quads[a] + (quads[b] - quads[a]) * (f - a) / (b - a)
    Q = np.array(quads)
    k = np.array([1, 2, 3, 2, 1], float) / 9                 # take the shimmer out (±2 frames)
    Qs = Q.copy()
    for c in range(4):
        for a in range(2):
            Qs[:, c, a] = np.convolve(np.pad(Q[:, c, a], 2, mode='edge'), k, mode='valid')
    with open(os.path.join(sdir, plate + '_quad.json'), 'w', encoding='utf-8') as fh:
        json.dump({'plate': plate, 'width': E['width'], 'height': E['height'], 'frames': N, 'order': 'TL TR BR BL',
                   'quad': np.round(Qs, 2).tolist(), 'source': src, 'buttons': dict(zip(kept, np.round(layout, 4).tolist()))}, fh)
    print(f'{N} frames: from the buttons {src.count("ui")}, from the edges {src.count("edges")}, filled {src.count("fill")}')
    runs, s0 = [], None
    for f in range(N + 1):
        bad = f < N and src[f] == 'fill'
        if bad and s0 is None:
            s0 = f
        if not bad and s0 is not None:
            runs.append(f'{s0}-{f - 1}' if f - 1 > s0 else str(s0)); s0 = None
    print('filled:', ', '.join(runs) or 'none')
    # the check video
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    W, H = E['width'], E['height']
    vw = cv2.VideoWriter(os.path.join(sdir, plate + '_track.mp4'), cv2.VideoWriter_fourcc(*'mp4v'), 25, (W // 2, H // 2))
    col = {'ui': (0, 255, 0), 'edges': (0, 200, 255), 'fill': (0, 0, 255)}
    for f in range(N):
        ok, im = cap.read()
        if not ok:
            break
        im = cv2.resize(im, (W // 2, H // 2))
        cv2.polylines(im, [(Qs[f] * 0.5).astype(np.int32)], True, col[src[f]], 1, cv2.LINE_AA)
        cv2.putText(im, f'{f} {src[f]}', (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 1)
        vw.write(im)
    vw.release()


if __name__ == '__main__':
    main(sys.argv[1])
