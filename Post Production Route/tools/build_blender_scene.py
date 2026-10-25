"""Build the dragon layer's Blender scene from a direction made in the Dragon Director.

    "C:/Program Files/Blender Foundation/Blender 5.0/blender.exe" -b --factory-startup \
        --python tools/build_blender_scene.py -- IMG_6732_25p

Reads  director/directions/<plate>.json  (her direction) and tracking/<plate>.json (the face),
writes blender/<plate>_dragon.blend — frames 0..N-1 = plate frames 0..N-1, 25 fps, transparent
film, set to render a PNG sequence to C:/Users/noaba/dragon_render/<plate>/ (outside OneDrive).

World units = plate pixels / 100, camera orthographic and looking +Y: X = right, Z = up.
The dragon follows her keys (the same Catmull-Rom as the tool) and her facing; yaw / pitch / bank
follow the live filter's v4 rules. The fire is dragon_anim.py's build_fire (the animator's balls)
with the Fire Lab values, aimed where she set it, plus his mouth light.
"""
import bpy, json, math, os, sys
from mathutils import Vector, Matrix

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Post Production Route/
GLB = os.path.join(os.path.dirname(ROOT), '3DAssets', 'dragon_animated', 'dragon_animated.glb')
PX = 100.0                                     # plate px per Blender unit

# ── the live filter's v4 defaults (index.html CFG) ───────────────────────────────
ANIM_SPEED, FIRE_ANIM_SPEED, ANIM_XFADE = 0.75, 1.0, 0.33
CRUISE_YAW, HOVER_YAW, FIRE_YAW, AIM_PITCH, BANK = 55.0, 30.0, 80.0, 40.0, 0.5
SPEED = 0.26                                   # × U per second (only as "how fast is moving")
D_RATE, D_LIFE, D_SPEED, D_SPREAD, D_SIZE, D_RISE, D_EMISSION, D_LIGHT = 0.5, 0.85, 1.05, 1.0, 1.0, 1.0, 3.5, 1.0
FIRE_AIM = 1.0
# ── dragon_anim.py / rig_common.py ───────────────────────────────────────────────
CLIP_FPS, FIRE_LEN, FIRE_FIRST, FIRE_STOP = 24, 96, 24, 72
BALLS_PER_FRAME, BALL_LIFE = 7, 16
JAW_LEN = math.hypot(0.93 - 0.775, 0.93 - 0.88)   # HINGE → JAW_TIP (the GLB stores a shorter tail)
REST_DIR = Vector((0, -1, -0.12)).normalized()    # breath direction at rest, armature space
RAMP = [(1.0, 0.85, 0.35), (1.0, 0.45, 0.05), (0.9, 0.15, 0.02), (0.25, 0.04, 0.01)]


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def ramp(t):
    t = min(max(t, 0.0), 0.999) * (len(RAMP) - 1)
    i, k = int(t), t - int(t)
    return [RAMP[i][c] * (1 - k) + RAMP[i + 1][c] * k for c in range(3)]


def wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


# ── her direction (a port of director/index.html) ────────────────────────────────
class Direction:
    def __init__(self, plate):
        with open(os.path.join(ROOT, 'director', 'directions', plate + '.json'), encoding='utf-8') as fh:
            self.d = json.load(fh)
        with open(os.path.join(ROOT, 'tracking', plate + '.json'), encoding='utf-8') as fh:
            self.t = json.load(fh)
        self.N, self.W, self.H, self.FPS = self.t['frames'], self.t['width'], self.t['height'], round(self.t['fps'])
        self.keys = sorted(self.d['dragon'], key=lambda k: k['f'])
        self.fires = sorted(self.d['fires'], key=lambda e: e['f'])
        self.dw = self.d['settings']['dragonSize'] * self.W           # dragon width, px
        self.fire_len = FIRE_LEN / CLIP_FPS * self.FPS                  # plate frames
        self._build_face()

    def _build_face(self):
        N, near = self.N, [False] * self.N
        manual = sorted(self.d.get('face', []), key=lambda k: k['f'])
        for m in manual:
            for f in range(max(0, m['f'] - 6), min(N - 1, m['f'] + 6) + 1):
                near[f] = True
        known = [None] * N
        for e in self.t['track']:
            if e['ok'] and e.get('face', 0) >= 0.5 and not near[e['f']]:
                known[e['f']] = (e['hx'], e['hy'])
        for m in manual:
            known[m['f']] = (m['x'], m['y'])
        out, prev = list(known), -1
        for f in range(N):
            if known[f] is None:
                continue
            if prev >= 0 and 1 < f - prev <= self.FPS:
                for g in range(prev + 1, f):
                    t = (g - prev) / (f - prev)
                    out[g] = (known[prev][0] + (known[f][0] - known[prev][0]) * t, known[prev][1] + (known[f][1] - known[prev][1]) * t)
            prev = f
        self.face = out

    def pos(self, f):
        k = self.keys
        if f <= k[0]['f']:
            return k[0]['x'], k[0]['y']
        if f >= k[-1]['f']:
            return k[-1]['x'], k[-1]['y']
        i = 0
        while k[i + 1]['f'] < f:
            i += 1
        p0, p1, p2, p3 = k[max(i - 1, 0)], k[i], k[i + 1], k[min(i + 2, len(k) - 1)]
        t = (f - p1['f']) / (p2['f'] - p1['f'])
        t2, t3 = t * t, t * t * t
        cr = lambda a, b, c, d: 0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3)
        return cr(p0['x'], p1['x'], p2['x'], p3['x']), cr(p0['y'], p1['y'], p2['y'], p3['y'])

    def fire_at(self, f):
        for e in self.fires:
            if e['f'] <= f < e['f'] + self.fire_len:
                return e
        return None

    def manual_facing(self, f):
        v = None
        for k in self.keys:
            if k['f'] > f:
                break
            if 'face' in k:
                v = k['face']
        return v if v in (-1, 1) else None

    def facing(self, f):
        m = self.manual_facing(f)
        if m is not None:
            return m
        x, y = self.pos(f)
        e = self.fire_at(f)
        if e:
            return math.copysign(1, e['aim']['x'] - x) if e['aim']['x'] != x else 1
        a, b = self.pos(f - 2), self.pos(f + 2)
        if abs(b[0] - a[0]) > 1.5:
            return math.copysign(1, b[0] - a[0])
        fc = self.face[min(max(f, 0), self.N - 1)]
        if fc:
            return math.copysign(1, fc[0] - x) if fc[0] != x else 1
        return math.copysign(1, self.W / 2 - x) if self.W / 2 != x else 1

    def world(self, x, y, depth=0.0):  # plate px → Blender
        return Vector(((x - self.W / 2) / PX, depth, (self.H / 2 - y) / PX))


# ── scene ────────────────────────────────────────────────────────────────────────
def build(plate):
    D = Direction(plate)
    N, FPS = D.N, D.FPS
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = plate
    sc.render.fps, sc.frame_start, sc.frame_end = FPS, 0, N - 1
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = D.W, D.H, 100
    sc.render.film_transparent = True
    try:
        sc.view_settings.view_transform = 'Standard'   # as in the animator's video (AgX washes the fire out)
    except TypeError:
        pass
    sc.eevee.taa_render_samples = 32

    # the animator's light: blue-grey sky + sun (the sky only lights; the film is transparent)
    w = bpy.data.worlds.new('sky')
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (0.32, 0.45, 0.65, 1)
    bg.inputs['Strength'].default_value = 0.6
    sc.world = w
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy = 3.5
    sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(35))
    sc.collection.objects.link(sun)

    # orthographic camera framing the plate exactly
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = max(D.W, D.H) / PX
    cam.data.clip_start, cam.data.clip_end = 0.1, 400
    cam.location = (0, -100, 0)
    cam.rotation_euler = (math.radians(90), 0, 0)
    sc.collection.objects.link(cam)
    sc.camera = cam
    plate_path = os.path.join(ROOT, 'plates', plate + '.mov')
    if os.path.exists(plate_path):  # the plate behind the camera, for looking at it in Blender
        clip = bpy.data.movieclips.load(plate_path)
        cam.data.show_background_images = True
        bgi = cam.data.background_images.new()
        bgi.source, bgi.clip, bgi.alpha = 'MOVIE_CLIP', clip, 1.0

    # ── the dragon ──
    bpy.ops.import_scene.gltf(filepath=GLB)
    for o in list(bpy.data.objects):
        if o.type == 'MESH' and o.name.startswith('Icosphere'):   # stray UniRig sphere
            bpy.data.objects.remove(o)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    model = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent == arm)
    fly, fire = bpy.data.actions['Fly'], bpy.data.actions['FireBreath']
    ad = arm.animation_data_create()
    for t in list(ad.nla_tracks):
        ad.nla_tracks.remove(t)

    # bounds of the dragon as it flies and breathes (union of 16 poses) → its size and centre
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    dg = bpy.context.evaluated_depsgraph_get()
    for act, length in ((fly, 32), (fire, 96)):
        ad.action = act
        for i in range(8):
            sc.frame_set(int(length * i / 8))
            ev = model.evaluated_get(dg)
            for c in ev.bound_box:
                v = ev.matrix_world @ Vector(c)
                lo, hi = Vector(map(min, lo, v)), Vector(map(max, hi, v))
    ad.action = None
    center, width = (lo + hi) / 2, hi.x - lo.x
    scale = (D.dw / PX) / width                    # Blender units per model unit
    print(f'dragon: flying width {width:.3f} model units → {D.dw:.0f}px, scale {scale:.3f}')

    rig = bpy.data.objects.new('DragonRig', None)       # position + lean into turns (screen plane)
    orient = bpy.data.objects.new('DragonOrient', None)  # yaw, then pitch ('XZY' = Z first, then local X)
    for o in (rig, orient):
        sc.collection.objects.link(o)
        o.empty_display_size = 1.0
    orient.parent, orient.rotation_mode = rig, 'XZY'
    arm.parent = orient
    arm.scale = (scale,) * 3
    arm.location = -center * scale

    # animations on the NLA: Fly all along, FireBreath strips at her breaths, crossfading
    fly_t = ad.nla_tracks.new()
    fly_t.name = 'Fly'
    s = fly_t.strips.new('Fly', 0, fly)
    s.scale = (FPS / CLIP_FPS) / ANIM_SPEED
    s.repeat = math.ceil(N / (32 * s.scale)) + 1
    fire_t = ad.nla_tracks.new()
    fire_t.name = 'FireBreath'
    xf = ANIM_XFADE * FPS
    for i, e in enumerate(D.fires):
        st = fire_t.strips.new(f'FireBreath_{i}', e['f'], fire)
        st.scale = (FPS / CLIP_FPS) / FIRE_ANIM_SPEED
        st.blend_in = st.blend_out = xf
        st.extrapolation = 'NOTHING'

    # ── the dragon's motion, baked per frame (filter v4 rules, smoothed like the filter) ──
    U = min(D.W, D.H)
    speed_ref = SPEED * U / FPS                       # px per frame
    yaw = pitch = roll = 0.0
    yaw = D.facing(0) * HOVER_YAW
    prev_v = (0.0, 0.0)
    k_yaw, k_pitch, k_roll = 1 - math.exp(-5 / FPS), 1 - math.exp(-4 / FPS), 1 - math.exp(-4 / FPS)
    for f in range(N):
        x, y = D.pos(f)
        nx, ny = D.pos(min(f + 1, N - 1))
        px_, py_ = D.pos(max(f - 1, 0))
        vx, vy = (nx - px_) / 2, (ny - py_) / 2         # px / frame, y down
        sp = math.hypot(vx, vy)
        side = D.facing(f)
        e = D.fire_at(f)
        if e:
            yaw_t = side * FIRE_YAW
            pitch_t = math.degrees(math.atan2(e['aim']['y'] - y, abs(e['aim']['x'] - x) + 1))
        else:
            moving = min(1.0, sp / (0.35 * speed_ref))
            yaw_t = side * (CRUISE_YAW * moving + HOVER_YAW * (1 - moving))
            pitch_t = math.degrees(math.atan2(vy, abs(vx) + 1)) * moving
        pitch_t = max(-AIM_PITCH, min(AIM_PITCH, pitch_t))
        ax, ay = vx - prev_v[0], vy - prev_v[1]
        prev_v = (vx, vy)
        lat = (vx * -ay - -vy * ax) / max(sp, 0.8)        # y up, per frame²; + = counter-clockwise
        roll_t = max(-1, min(1, lat * FPS * FPS / (U * 1.2))) * BANK * 40
        yaw += (yaw_t - yaw) * k_yaw
        pitch += (pitch_t - pitch) * k_pitch
        roll += (roll_t - roll) * k_roll
        rig.location = D.world(x, y)
        # + about +Y looks clockwise from this camera; the filter's + bank is counter-clockwise
        rig.rotation_euler = (0, math.radians(-roll), 0)
        orient.rotation_euler = (math.radians(pitch), 0, math.radians(yaw))  # model faces -Y; +Z yaw = snout right
        rig.keyframe_insert('location', frame=f)
        rig.keyframe_insert('rotation_euler', frame=f)
        orient.keyframe_insert('rotation_euler', frame=f)

    # ── fire: build_fire's balls, born at the mouth, aimed where she set ──
    mat = bpy.data.materials.new('fire')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    info = nt.nodes.new('ShaderNodeObjectInfo')
    nt.links.new(info.outputs['Color'], em.inputs['Color'])
    em.inputs['Strength'].default_value = D_EMISSION
    nt.links.new(em.outputs[0], out.inputs[0])
    import bmesh
    blob = bpy.data.meshes.new('blob')
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)
    bm.to_mesh(blob)
    bm.free()
    blob.materials.append(mat)
    for poly in blob.polygons:
        poly.use_smooth = True
    fire_col = bpy.data.collections.new('fire')
    sc.collection.children.link(fire_col)

    def mouth_world():
        mw = arm.matrix_world
        head_pb, head_b = arm.pose.bones['bone_5'], arm.data.bones['bone_5']
        delta = (mw.to_3x3() @ head_pb.matrix.to_3x3()) @ (mw.to_3x3() @ head_b.matrix_local.to_3x3()).inverted()
        d = (delta @ REST_DIR).normalized()
        jaw = arm.pose.bones['jaw']
        base = mw @ jaw.head
        tip = base + (mw.to_3x3() @ (jaw.matrix.to_3x3() @ Vector((0, 1, 0)))).normalized() * (JAW_LEN * scale)
        return base.lerp(tip, 0.9) + Vector((0, 0, 0.035 * scale)), d

    import random
    random.seed(3)                                  # as in build_fire
    life_clip = BALL_LIFE * D_LIFE                  # clip frames
    life = life_clip * FPS / CLIP_FPS               # scene frames
    per_clip_frame = FPS / CLIP_FPS / FIRE_ANIM_SPEED
    light = bpy.data.objects.new('mouthglow', bpy.data.lights.new('mouthglow', 'POINT'))
    light.data.color = (1.0, 0.5, 0.15)
    light.data.energy = 0
    sc.collection.objects.link(light)
    n_balls = 0
    light_keys = {}
    for e in D.fires:
        # where the mouth is and where the head points at each birth frame
        births = []
        for c in range(FIRE_FIRST, FIRE_STOP):
            fb = e['f'] + c * per_clip_frame
            sc.frame_set(int(round(fb)))
            m, d = mouth_world()
            births.append((fb, m.copy(), d.copy()))
        # aim: turn the breath in the screen plane by the average miss (keeps the head's sweep)
        aim = D.world(e['aim']['x'], e['aim']['y'])
        miss = [wrap(math.atan2(aim.z - m.z, aim.x - m.x) - math.atan2(d.z, d.x)) for _, m, d in births]
        turn = FIRE_AIM * math.atan2(sum(math.sin(a) for a in miss), sum(math.cos(a) for a in miss))
        ct, st_ = math.cos(turn), math.sin(turn)
        acc = 0.0
        for fb, m, d in births:
            d = Vector((d.x * ct - d.z * st_, d.y, d.x * st_ + d.z * ct))
            acc += BALLS_PER_FRAME * D_RATE
            n = int(acc)
            acc -= n
            for _ in range(n):
                jitter = Vector((random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1))) * 0.16 * D_SPREAD
                bd = (d + jitter).normalized()
                speed = random.uniform(0.07, 0.1) * D_SPEED * scale   # per clip frame, Blender units
                size = random.uniform(0.45, 0.85) * D_SIZE * scale
                o = bpy.data.objects.new(f'flame{n_balls:04d}', blob)
                fire_col.objects.link(o)
                n_balls += 1
                f0, f1 = math.floor(fb), math.ceil(fb + life) + 1
                for f in range(f0, f1 + 1):
                    t_clip = (f - fb) / per_clip_frame            # clip frames since birth
                    age = t_clip / life_clip
                    alive = 0 <= age <= 1
                    tt = max(t_clip, 0)
                    o.location = m + bd * speed * tt + Vector((0, 0, 0.0015 * D_RISE * scale * tt ** 1.6))
                    s_ = size * (0.03 + 0.2 * age ** 0.7) * (1 - ease((age - 0.8) / 0.2)) if alive else 0
                    o.scale = (s_,) * 3
                    o.color = ramp(age if alive else 1) + [1]
                    o.keyframe_insert('location', frame=f)
                    o.keyframe_insert('scale', frame=f)
                    o.keyframe_insert('color', frame=f)
        # the mouth light, keyed per frame across the breath
        for f in range(int(e['f']), int(e['f'] + D.fire_len) + 12):
            c = (f - e['f']) / per_clip_frame
            on = ease((c - 22) / 4) * (1 - ease((c - (FIRE_STOP + 2)) / 10))
            sc.frame_set(f)
            m, d = mouth_world()
            d = Vector((d.x * ct - d.z * st_, d.y, d.x * st_ + d.z * ct))
            light_keys[f] = (on * (300 + 80 * math.sin((96 + c) * 2.3)) * D_LIGHT * scale * scale, m + d * 0.4 * scale)
    for f in range(N):
        energy, loc = light_keys.get(f, (0.0, None))
        light.data.energy = energy
        light.data.keyframe_insert('energy', frame=f)
        if loc is not None:
            light.location = loc
            light.keyframe_insert('location', frame=f)
    print(f'fire: {len(D.fires)} breaths, {n_balls} balls')

    # render output: transparent PNG sequence outside OneDrive
    out_dir = os.path.join('C:/Users/noaba/dragon_render', plate)
    os.makedirs(out_dir, exist_ok=True)
    sc.render.image_settings.media_type = 'IMAGE'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    sc.render.filepath = os.path.join(out_dir, '')
    sc.frame_set(0)
    blend_dir = os.path.join(ROOT, 'blender')
    os.makedirs(blend_dir, exist_ok=True)
    path = os.path.join(blend_dir, plate + '_dragon.blend')
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print('saved', path)


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    build(argv[0] if argv else 'IMG_6732_25p')
