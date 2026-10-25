"""Track the girl in a plate with MediaPipe Pose (the same legacy Pose model as the live filter)
and write one entry per frame to tracking/<plate>.json, plus small JPEG proxies for the
director tool (director/frames/<plate>/000000.jpg ...).

Run with the project venv (not Anaconda):
    C:/Users/noaba/.venvs/dragon-post/Scripts/python.exe tools/track_person.py IMG_6732_25p

Coordinates are pixels of the full-size plate (1080x1920), origin top-left, y down.
"""
import json, os, sys
import cv2
import mediapipe as mp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Post Production Route/
HEAD = range(0, 11)            # nose, eyes, ears, mouth corners
BODY = range(11, 33)           # shoulders, arms, hips, legs
L_EYE, R_EYE, MOUTH_L, MOUTH_R = 2, 5, 9, 10
HEAD_R_PER_EYE_MOUTH = 1.5     # same as the filter
VIS_MIN = 0.5
PROXY_W = 540                  # proxy frames for the browser


def main(plate):
    src = os.path.join(ROOT, 'plates', plate + '.mov')
    cap = cv2.VideoCapture(src)
    fps = cap.get(cv2.CAP_PROP_FPS)
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    frames_dir = os.path.join(ROOT, 'director', 'frames', plate)
    os.makedirs(frames_dir, exist_ok=True)
    os.makedirs(os.path.join(ROOT, 'tracking'), exist_ok=True)
    pose = mp.solutions.pose.Pose(model_complexity=1, smooth_landmarks=True,
                                  min_detection_confidence=0.5, min_tracking_confidence=0.5)
    out, i = [], 0
    proxy_h = round(PROXY_W * h / w)
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        cv2.imwrite(os.path.join(frames_dir, f'{i:06d}.jpg'), cv2.resize(frame, (PROXY_W, proxy_h)),
                    [cv2.IMWRITE_JPEG_QUALITY, 82])
        res = pose.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        e = {'f': i, 'ok': False}
        if res.pose_landmarks:
            lm = res.pose_landmarks.landmark
            xs, ys = [lm[k].x for k in HEAD], [lm[k].y for k in HEAD]
            hx, hy = (min(xs) + max(xs)) / 2 * w, (min(ys) + max(ys)) / 2 * h
            em = (((lm[MOUTH_L].x + lm[MOUTH_R].x) / 2 - (lm[L_EYE].x + lm[R_EYE].x) / 2) * w) ** 2
            em += (((lm[MOUTH_L].y + lm[MOUTH_R].y) / 2 - (lm[L_EYE].y + lm[R_EYE].y) / 2) * h) ** 2
            body = [(lm[k].x * w, lm[k].y * h) for k in BODY if lm[k].visibility >= VIS_MIN]
            e = {
                'f': i, 'ok': True,
                'face': round(sum(lm[k].visibility for k in HEAD) / 11, 2),
                'hx': round(hx, 1), 'hy': round(hy, 1), 'hr': round(em ** 0.5 * HEAD_R_PER_EYE_MOUTH, 1),
            }
            if len(body) >= 2:
                e['box'] = [round(min(p[0] for p in body)), round(min(p[1] for p in body)),
                            round(max(p[0] for p in body)), round(max(p[1] for p in body))]
        out.append(e)
        i += 1
    data = {'plate': plate, 'fps': fps, 'width': w, 'height': h, 'frames': i,
            'proxy': {'width': PROXY_W, 'height': proxy_h, 'dir': f'frames/{plate}'}, 'track': out}
    with open(os.path.join(ROOT, 'tracking', plate + '.json'), 'w') as fh:
        json.dump(data, fh)
    found = sum(e['ok'] for e in out)
    print(f'{plate}: {i} frames, girl found on {found} ({100 * found / max(i, 1):.0f}%)')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'IMG_6732_25p')
