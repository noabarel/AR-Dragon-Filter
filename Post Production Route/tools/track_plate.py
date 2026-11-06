"""2D point tracking of a plate with Blender's tracker (libmv) — the input to tools/solve_rotation.py.

Runs in a separate Blender window (the clip operators need a Clip Editor, so not -b); it closes itself:

    blender.exe --factory-startup --python tools/track_plate.py -- IMG_6732_25p

Writes solve/<plate>_tracks.json (every track: [[plate frame, x px, y px top-down], ...]) and
solve/<plate>_track.blend (to look at the tracks in Blender), log in solve/<plate>_track.log.
(Blender's own camera solve diverges on this footage — the phone barely moves, so there is no depth
to solve; the rotation-only solve is the one that holds.)
"""
import bpy, json, os, sys, time, traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Post Production Route/
PLATE = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else 'IMG_6732_25p'
OUT = os.path.join(ROOT, 'solve')
LOG = os.path.join(OUT, PLATE + '_track.log')

DETECT_EVERY = 20          # plate frames between feature detections…
DENSE_EVERY = 4            # …or this often while few points are still being followed (fast pans, blur)
DENSE_BELOW = 60           # live points
DETECT_THRESHOLD = 0.0002  # Harris response; a night plate needs it low
MIN_TRACK_LEN = 6          # frames; shorter tracks are noise


def log(*a):
    s = ' '.join(str(x) for x in a)
    print(s, flush=True)
    with open(LOG, 'a', encoding='utf-8') as fh:
        fh.write(s + '\n')


def work():
    t0 = time.time()
    win = bpy.context.window_manager.windows[0]
    area = max(win.screen.areas, key=lambda a: a.width * a.height)
    area.type = 'CLIP_EDITOR'
    space = area.spaces.active
    clip = bpy.data.movieclips.load(os.path.join(ROOT, 'plates', PLATE + '.mov'))
    space.clip = clip
    region = next(r for r in area.regions if r.type == 'WINDOW')
    ctx_kw = dict(window=win, area=area, region=region, space_data=space)
    sc = bpy.context.scene
    n = clip.frame_duration
    sc.frame_start, sc.frame_end = 1, n          # clip frame k (1-based) = plate frame k-1
    W, H = clip.size
    log(f'clip {W}x{H}, {n} frames, fps {clip.fps}')

    tr = clip.tracking
    ts = tr.settings
    ts.default_pattern_size = 25
    ts.default_search_size = 201                  # the pan near the end moves ~60px a frame
    ts.default_motion_model = 'Loc'
    ts.default_correlation_min = 0.75
    ts.default_margin = 12
    ts.use_default_brute = True
    ts.use_default_normalization = True           # street lights flicker, exposure drifts

    # The Clip Editor takes its frame from the scene only when it redraws, and detection and tracking
    # start from that frame: change the frame, then yield so Blender redraws before the next step.
    start = 1
    while start <= n:
        sc.frame_set(start)
        yield
        # points already followed into this frame: don't detect them again
        live = [t.markers.find_frame(start) for t in tr.tracks]
        live = [m.co.copy() for m in live if m and not m.mute]
        with bpy.context.temp_override(**ctx_kw):
            bpy.ops.clip.select_all(action='DESELECT')
            bpy.ops.clip.detect_features(placement='FRAME', margin=24, threshold=DETECT_THRESHOLD, min_distance=40)
        new = [t for t in tr.tracks if t.select]
        at = {t.name: t.markers.find_frame(start) for t in new}
        dup = [t for t in new if at[t.name] and any(((at[t.name].co - c) * W).length < 25 for c in live)]
        if dup:
            keep = [t.name for t in new if t not in dup]
            with bpy.context.temp_override(**ctx_kw):
                bpy.ops.clip.select_all(action='DESELECT')
                for t in dup:
                    t.select = True
                bpy.ops.clip.delete_track(confirm=False)
            for t in tr.tracks:
                t.select = t.name in keep
        new = [t for t in tr.tracks if t.select]
        if new:
            with bpy.context.temp_override(**ctx_kw):
                bpy.ops.clip.track_markers(backwards=False, sequence=True)
            sc.frame_set(start)
            yield
            with bpy.context.temp_override(**ctx_kw):
                bpy.ops.clip.track_markers(backwards=True, sequence=True)
        log(f'frame {start - 1}: {len(live)} live, +{len(new)} new, total {len(tr.tracks)}, {time.time() - t0:.0f}s')
        start += DENSE_EVERY if len(live) + len(new) < DENSE_BELOW else DETECT_EVERY

    with bpy.context.temp_override(**ctx_kw):
        bpy.ops.clip.select_all(action='SELECT')
        bpy.ops.clip.clean_tracks(frames=MIN_TRACK_LEN, error=0, action='DELETE_TRACK')
    tracks = []
    for t in tr.tracks:
        m = [[mk.frame - 1, round(mk.co[0] * W, 2), round((1 - mk.co[1]) * H, 2)] for mk in t.markers if not mk.mute]
        if len(m) >= 2:
            tracks.append(m)
    with open(os.path.join(OUT, PLATE + '_tracks.json'), 'w', encoding='utf-8') as fh:
        json.dump({'width': W, 'height': H, 'frames': n, 'tracks': tracks}, fh)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, PLATE + '_track.blend'))
    log(f'done: {len(tracks)} tracks, {time.time() - t0:.0f}s')


STEPS = None


def main():
    global STEPS
    try:
        if STEPS is None:
            STEPS = work()
        next(STEPS)
        return 0.2                      # come back after a redraw
    except StopIteration:
        pass
    except Exception:
        log(traceback.format_exc())
    bpy.ops.wm.quit_blender()


os.makedirs(OUT, exist_ok=True)
open(LOG, 'w').close()
bpy.app.timers.register(main, first_interval=1.0)
