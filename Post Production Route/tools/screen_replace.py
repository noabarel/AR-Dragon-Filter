"""Put a video onto the phone's screen in a plate (a test of the screen replacement), keeping the camera
app's buttons on top and the hand / hair in front.

    C:/Users/noaba/.venvs/dragon-post/Scripts/python.exe tools/screen_replace.py A001_C581_25p \
        "versions/v3.1 - michal fire/renders/IMG_4577_25p_world_preview.mp4" A001_C581_screen_test

Needs screen/<plate>_quad.json (tools/screen_track.py, then tools/screen_track_ui.py).
The insert starts with the plate's frame 0 and holds its last frame when it runs out.

  - The app's buttons: the screen is straightened to a rectangle in every frame; what stays the same
    there while the picture behind changes is the app (its colour = the median over the shot).
  - The hand / hair in front: skin-coloured blobs (not the app's red: green ≈ blue there) that reach the
    screen from outside it — so a thumb counts, an orange basket inside the phone's picture doesn't.
  - The picture is a touch soft, like the phone in the plate (it is slightly out of focus).

Writes renders/<out>.mp4 (H.264 preview) and screen/<plate>_cornerpin_1080.txt / _2160.txt — After
Effects keyframe data for Corner Pin (select the effect's corner properties, paste), for a 1080×1920
comp and for the 4K original.
"""
import json, os, sys
import numpy as np, cv2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Post Production Route/
FF = os.path.expandvars(r'%LOCALAPPDATA%/Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe'
                        r'/ffmpeg-9.0.2-full_build/bin/ffmpeg.exe')
CW, CH = 360, 640              # the straightened screen, for finding the app's buttons
SOFT = 1.1                     # px blur on the inserted picture (the phone is a little out of focus)
FEATHER = 1.0                  # px feather on the screen's edge (--feather N)


def rect_H(quad, w, h):
    return cv2.getPerspectiveTransform(np.float32(quad), np.float32([[0, 0], [w, 0], [w, h], [0, h]]))


def app_matte(cap, Q, good, layout):
    """Where the app's buttons are on the (straightened) screen: what barely changes over the shot (the
    picture behind them does), in the top and bottom bands, each piece filled solid (the timer's digits
    do change); plus the record button, which the thumb hides too often to show up by itself."""
    stack = []
    for f in range(0, len(Q), 3):
        if not good[f]:
            continue
        cap.set(cv2.CAP_PROP_POS_FRAMES, f)
        ok, im = cap.read()
        if ok:
            r = cv2.warpPerspective(im, rect_H(Q[f], CW, CH), (CW, CH), flags=cv2.INTER_AREA)
            stack.append(cv2.cvtColor(r, cv2.COLOR_BGR2GRAY))
    q25, q75 = np.percentile(np.array(stack, np.float32), [25, 75], axis=0)
    still = ((q75 - q25) < 12).astype(np.uint8)                     # a thumb passing by barely counts
    still = cv2.morphologyEx(still, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, st, cen = cv2.connectedComponentsWithStats(still)
    matte = np.zeros((CH, CW), np.uint8)
    for i in range(1, n):
        y = cen[i][1] / CH
        if 30 <= st[i, 4] <= 6000 and (y < 0.12 or y > 0.75):
            hull = cv2.convexHull(np.argwhere(lab == i)[:, ::-1].astype(np.int32))
            cv2.fillConvexPoly(matte, hull, 1)
    if 'record' in layout:                                          # just the red button, not the ring's glass
        u, v = layout['record']
        cv2.circle(matte, (int(u * CW), int(v * CH)), int(0.05 * CW), 1, -1)
    print(f'app buttons from {len(stack)} frames: {100 * matte.mean():.1f}% of the screen')
    return cv2.GaussianBlur(matte.astype(np.float32), (0, 0), 0.8)


THUMB = [1, 2, 3, 4]           # MediaPipe hand landmarks: the thumb, base to tip


def thumb_matte(im, hand):
    """The thumb over the screen: a capsule along MediaPipe's thumb joints (only the thumb — the other
    fingers hold the phone from behind), cut to skin colour inside it for a clean edge."""
    m = np.zeros(im.shape[:2], np.float32)
    if hand is None:
        return m
    p = hand[THUMB]
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    r = max(0.3 * seg[1:].mean(), 0.09 * np.linalg.norm(hand[9] - hand[0]), 8)    # half a thumb's width
    tip = p[-1] + (p[-1] - p[-2]) / max(seg[-1], 1) * 0.6 * r                    # the joint isn't the tip
    chain = np.vstack([p, tip])
    cap_wide, cap_core = np.zeros_like(m, np.uint8), np.zeros_like(m, np.uint8)
    for a, b in zip(chain[:-1], chain[1:]):
        cv2.line(cap_wide, tuple(np.int32(a)), tuple(np.int32(b)), 1, int(2 * 1.6 * r))
        cv2.line(cap_core, tuple(np.int32(a)), tuple(np.int32(b)), 1, int(2 * 0.6 * r))
    # her thumb here: Cr ≈ 156–161, Cb ≈ 101–107; the lit floor in the phone's picture: Cr 134–152, Cb 104–117
    ycc = cv2.cvtColor(im, cv2.COLOR_BGR2YCrCb).astype(np.int16)
    b_, g_ = im[..., 0].astype(np.int16), im[..., 1].astype(np.int16)
    skin = (ycc[..., 1] > 150) & (ycc[..., 2] < 111) & (ycc[..., 0] > 40) & (g_ - b_ > 6)
    keep = ((skin & (cap_wide > 0)) | (cap_core > 0)).astype(np.uint8)
    keep = cv2.morphologyEx(keep, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    n, lab = cv2.connectedComponents(keep)                        # only what joins the thumb itself
    ids = np.unique(lab[(cap_core > 0) & (keep > 0)])
    keep = np.isin(lab, ids[ids > 0])
    return cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 1.2)


def corner_pin(Q, scale, path, src_w, src_h):
    names = [('Upper Left', 2, 0), ('Upper Right', 3, 1), ('Lower Left', 4, 3), ('Lower Right', 5, 2)]
    lines = ['Adobe After Effects 8.0 Keyframe Data', '', '\tUnits Per Second\t25', f'\tSource Width\t{src_w}',
             f'\tSource Height\t{src_h}', '\tSource Pixel Aspect Ratio\t1', '\tComp Pixel Aspect Ratio\t1', '']
    for name, num, k in names:
        lines += [f'Effects\tCorner Pin #1\t{name} #{num}', '\tFrame\tX pixels\tY pixels\t']
        lines += [f'\t{f}\t{Q[f][k][0] * scale:.3f}\t{Q[f][k][1] * scale:.3f}\t' for f in range(len(Q))]
        lines.append('')
    lines.append('End of Keyframe Data')
    with open(path, 'w', encoding='utf-8', newline='\r\n') as fh:
        fh.write('\n'.join(lines) + '\n')


def main(plate, insert, out_name):
    with open(os.path.join(ROOT, 'screen', plate + '_quad.json'), encoding='utf-8') as fh:
        T = json.load(fh)
    Q = np.array(T['quad'])
    good = [s == 'ui' for s in T['source']]
    cap = cv2.VideoCapture(os.path.join(ROOT, 'plates', plate + '.mov'))
    W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    app_m = app_matte(cap, Q, good, T.get('buttons', {}))
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    ins = cv2.VideoCapture(os.path.join(ROOT, insert))
    IW, IH = int(ins.get(cv2.CAP_PROP_FRAME_WIDTH)), int(ins.get(cv2.CAP_PROP_FRAME_HEIGHT))
    n_ins = int(ins.get(cv2.CAP_PROP_FRAME_COUNT))
    out_dir = os.path.join(ROOT, 'renders')
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, out_name + '.mp4')
    import subprocess
    enc = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', '25',
                            '-i', '-', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', '-pix_fmt', 'yuv420p', out_path],
                           stdin=subprocess.PIPE)
    import mediapipe as mp
    hands = mp.solutions.hands.Hands(static_image_mode=False, max_num_hands=1, model_complexity=1,
                                     min_detection_confidence=0.4, min_tracking_confidence=0.4)
    frame_ins, hand = None, None
    for f in range(len(Q)):
        ok, im = cap.read()
        if not ok:
            break
        res = hands.process(cv2.cvtColor(im, cv2.COLOR_BGR2RGB))
        if res.multi_hand_landmarks:                              # else: the last one we saw
            hand = np.array([[l.x * W, l.y * H] for l in res.multi_hand_landmarks[0].landmark])
        if f < n_ins:
            ok2, fr = ins.read()
            if ok2:
                frame_ins = fr
        quad = Q[f]
        # the picture, straightened to the screen's size first (no aliasing), then onto the screen
        sw = int(max(np.linalg.norm(quad[1] - quad[0]), np.linalg.norm(quad[2] - quad[3])))
        sh = int(max(np.linalg.norm(quad[3] - quad[0]), np.linalg.norm(quad[2] - quad[1])))
        pic = cv2.resize(frame_ins, (sw, sh), interpolation=cv2.INTER_AREA).astype(np.float32)
        Hs = cv2.getPerspectiveTransform(np.float32([[0, 0], [sw, 0], [sw, sh], [0, sh]]), np.float32(quad))
        screen = cv2.warpPerspective(pic, Hs, (W, H), flags=cv2.INTER_LINEAR)
        screen = cv2.GaussianBlur(screen, (0, 0), SOFT)
        # the screen, minus the app's buttons: those stay the plate's own (live: the timer keeps counting)
        Ha = cv2.getPerspectiveTransform(np.float32([[0, 0], [CW, 0], [CW, CH], [0, CH]]), np.float32(quad))
        mask = cv2.warpPerspective(np.ones((CH, CW), np.float32) - app_m, Ha, (W, H), flags=cv2.INTER_LINEAR)
        mask = cv2.GaussianBlur(mask, (0, 0), FEATHER)[..., None] if FEATHER > 0 else mask[..., None]
        front = thumb_matte(im, hand)[..., None] * mask
        base = im.astype(np.float32)
        outf = base * (1 - mask) + screen * mask
        outf = outf * (1 - front) + base * front
        enc.stdin.write(np.clip(outf, 0, 255).astype(np.uint8).tobytes())
        if f % 100 == 0:
            print(f'frame {f}', flush=True)
    enc.stdin.close()
    enc.wait()
    corner_pin(Q, 1, os.path.join(ROOT, 'screen', plate + '_cornerpin_1080.txt'), IW, IH)
    corner_pin(Q, 2, os.path.join(ROOT, 'screen', plate + '_cornerpin_2160.txt'), IW, IH)
    print('->', os.path.relpath(out_path, ROOT))


if __name__ == '__main__':
    args = sys.argv[1:]
    if '--feather' in args:
        i = args.index('--feather')
        FEATHER = float(args[i + 1])
        del args[i:i + 2]
    main(*args[:3])
