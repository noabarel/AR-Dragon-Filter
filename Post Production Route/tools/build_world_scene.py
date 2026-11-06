"""Build the world-anchored dragon layer's Blender scene (the dragon lives in the plate's world).

    "C:/Program Files/Blender Foundation/Blender 5.0/blender.exe" -b --factory-startup \
        --python tools/build_world_scene.py -- IMG_6732_25p

Reads  director/directions/<plate>_world.json  (her direction in director/world.html),
       solve/<plate>_world.json                (the iPhone's camera per frame, tools/world_from_solve.py)
       tracking/<plate>.json                   (her face, for the automatic facing)
writes blender/<plate>_world.blend — frames 0..N-1 = plate frames, 25 fps, transparent film, the solved
camera, set to render a PNG sequence to C:/Users/noaba/dragon_render/<plate>_world/.

World: metres, Z up, floor z = 0. A key = where the dragon is on screen at a frame and how wide it
looks there; that is a point in the world (the size gives the distance). Between keys it moves in the
world, so it stays put when the phone moves. Yaw / pitch / bank follow the filter's v4 rules in the
"view frame" toward the camera (X = the camera's level right, Z = up), so a profile is still a profile.
"""
import bpy, json, math, os, random, sys
import bmesh
from mathutils import Vector, Matrix, Quaternion

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Post Production Route/
GLB = os.path.join(os.path.dirname(ROOT), '3DAssets', 'dragon_animated', 'dragon_animated.glb')

# ── the live filter's v4 defaults (index.html CFG) ───────────────────────────────
ANIM_SPEED, FIRE_ANIM_SPEED, ANIM_XFADE = 0.75, 1.0, 0.33
CRUISE_YAW, HOVER_YAW, FIRE_YAW, AIM_PITCH, BANK = 55.0, 30.0, 80.0, 40.0, 0.5
SPEED = 0.26
D_RATE, D_LIFE, D_SPEED, D_SPREAD, D_SIZE, D_RISE, D_EMISSION, D_LIGHT = 0.5, 0.85, 1.05, 1.0, 1.0, 1.0, 3.5, 1.0
AIM_YAW = 50.0                                 # how far the head turns sideways toward the aim (it can't look back)
# ── dragon_anim.py / rig_common.py ───────────────────────────────────────────────
CLIP_FPS, FIRE_LEN, FIRE_FIRST, FIRE_STOP = 24, 96, 24, 72
BALLS_PER_FRAME, BALL_LIFE = 7, 16
JAW_LEN = math.hypot(0.93 - 0.775, 0.93 - 0.88)
REST_DIR = Vector((0, -1, -0.12)).normalized()
RAMP = [(1.0, 0.85, 0.35), (1.0, 0.45, 0.05), (0.9, 0.15, 0.02), (0.25, 0.04, 0.01)]


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def ramp(t):
    t = min(max(t, 0.0), 0.999) * (len(RAMP) - 1)
    i, k = int(t), t - int(t)
    return [RAMP[i][c] * (1 - k) + RAMP[i + 1][c] * k for c in range(3)]


def sign(v):
    return 1 if v >= 0 else -1


# A surge on a breath (e['surge'] = {f, amount, toEnd}), as director/world.html draws it: from plate frame f,
# over SURGE_RAMP frames, the fire builds up to × amount — more balls, bigger, faster (further), a wider fan;
# toEnd keeps it burning to the breath's end (FIRE_LEN) instead of stopping at FIRE_STOP.
SURGE_RAMP = 12


def surge_at(e, fb):
    s = e.get('surge')
    if not s or fb < s['f']:
        return 1.0
    return 1.0 + (s['amount'] - 1.0) * ease((fb - s['f']) / SURGE_RAMP)


def fire_stop(e):
    s = e.get('surge')
    return FIRE_LEN if s and s.get('toEnd') else FIRE_STOP


# ── her direction (a port of director/world.html) ────────────────────────────────
class WorldDirection:
    def __init__(self, plate):
        def load(*p):
            with open(os.path.join(ROOT, *p), encoding='utf-8') as fh:
                return json.load(fh)
        self.d = load('director', 'directions', plate + '_world.json')
        self.s = load('solve', plate + '_world.json')
        self.t = load('tracking', plate + '.json')
        self.N, self.W, self.H, self.FPS = self.t['frames'], self.t['width'], self.t['height'], round(self.t['fps'])
        self.F = self.s['focal_px']
        self.CX, self.CY = self.s['principal_px']
        self.cams = [(Vector(c['C']), Matrix(c['R'])) for c in self.s['cams']]
        self.DW = self.d['settings']['dragonMeters']
        self.default_size = self.d['settings'].get('dragonSize', 0.6) * self.W
        self.keys = sorted(self.d['dragon'], key=lambda k: k['f'])
        self.fires = sorted(self.d['fires'], key=lambda e: e['f'])
        self.fire_len = FIRE_LEN / CLIP_FPS * self.FPS
        self.KW = [self.unproject(k['f'], k['x'], k['y'], self.size_to_depth(k.get('size', self.default_size))) for k in self.keys]
        self._build_face()

    def cam(self, f):
        return self.cams[min(max(int(round(f)), 0), self.N - 1)]

    def project(self, f, P):
        C, R = self.cam(f)
        pc = R.transposed() @ (P - C)
        depth = -pc.z
        if depth < 0.02:
            return None, None, depth
        return self.CX + self.F * pc.x / depth, self.CY - self.F * pc.y / depth, depth

    def unproject(self, f, x, y, depth):
        C, R = self.cam(f)
        return C + R @ Vector(((x - self.CX) / self.F * depth, -(y - self.CY) / self.F * depth, -depth))

    def size_to_depth(self, size):
        return self.F * self.DW / max(size, 4)

    def right_h(self, f):
        R = self.cam(f)[1]
        v = Vector((R[0][0], R[1][0], 0))
        return v.normalized() if v.length > 1e-9 else Vector((1, 0, 0))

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
        k, P = self.keys, self.KW
        if f <= k[0]['f']:
            return P[0].copy()
        if f >= k[-1]['f']:
            return P[-1].copy()
        i = 0
        while k[i + 1]['f'] < f:
            i += 1
        i0, i3 = max(i - 1, 0), min(i + 2, len(k) - 1)
        t = (f - k[i]['f']) / (k[i + 1]['f'] - k[i]['f'])
        t2, t3 = t * t, t * t * t
        cr = lambda a, b, c, d: 0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3)
        return Vector([cr(P[i0][j], P[i][j], P[i + 1][j], P[i3][j]) for j in range(3)])

    def fire_at(self, f):
        for e in self.fires:
            if e['f'] <= f < e['f'] + self.fire_len:
                return e
        return None

    def aim_world(self, e):
        depth = e.get('aimDepth')
        if not depth:
            depth = self.project(e['f'], self.pos(e['f']))[2]
            if depth < 0.05:
                depth = self.size_to_depth(self.default_size)
        return self.unproject(e['f'], e['aim']['x'], e['aim']['y'], depth)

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
        x, _, depth = self.project(f, self.pos(f))
        if x is None:
            return 1
        e = self.fire_at(f)
        if e:
            ax = self.project(f, self.aim_world(e))[0]
            if ax is not None:
                return sign(ax - x) if ax != x else 1
        a, b = self.project(f, self.pos(f - 2))[0], self.project(f, self.pos(f + 2))[0]
        if a is not None and b is not None and abs(b - a) > 1.5:
            return sign(b - a)
        fc = self.face[min(max(f, 0), self.N - 1)]
        if fc:
            return sign(fc[0] - x) if fc[0] != x else 1
        return sign(self.W / 2 - x) if self.W / 2 != x else 1


# ── scene ────────────────────────────────────────────────────────────────────────
def build(plate):
    D = WorldDirection(plate)
    N, FPS, W, H = D.N, D.FPS, D.W, D.H
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = plate + '_world'
    sc.render.fps, sc.frame_start, sc.frame_end = FPS, 0, N - 1
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    sc.render.film_transparent = True
    try:
        sc.view_settings.view_transform = 'Standard'
    except TypeError:
        pass
    sc.eevee.taa_render_samples = 32
    sc.unit_settings.system, sc.unit_settings.scale_length = 'METRIC', 1.0

    # the animator's light, fixed in the world (frame 0's camera looks along +Y, like the v1 camera)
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

    # the iPhone, as solved
    cam = bpy.data.objects.new('iPhone', bpy.data.cameras.new('iPhone'))
    cam.data.sensor_fit, cam.data.sensor_width = 'HORIZONTAL', 36.0
    cam.data.lens = D.F / W * 36.0
    cam.data.shift_x = (W / 2 - D.CX) / W
    cam.data.shift_y = (D.CY - H / 2) / W
    cam.data.clip_start, cam.data.clip_end = 0.05, 300
    cam.rotation_mode = 'QUATERNION'
    sc.collection.objects.link(cam)
    sc.camera = cam
    q_prev = None
    for f in range(N):
        C, R = D.cam(f)
        q = R.to_quaternion()
        if q_prev is not None and q.dot(q_prev) < 0:
            q.negate()
        q_prev = q
        cam.location, cam.rotation_quaternion = C, q
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
    plate_path = os.path.join(ROOT, 'plates', plate + '.mov')
    if os.path.exists(plate_path):  # the plate behind the camera, for looking at it in Blender
        clip = bpy.data.movieclips.load(plate_path)
        clip.frame_start = 0
        cam.data.show_background_images = True
        bgi = cam.data.background_images.new()
        bgi.source, bgi.clip, bgi.alpha = 'MOVIE_CLIP', clip, 1.0
        bgi.clip_user.use_render_undistorted = False
    # the solved points, as a point cloud to check the fit in the viewport (not rendered)
    pts = bpy.data.meshes.new('solve_points')
    pts.from_pydata([tuple(p) for p in D.s['points']], [], [])
    po = bpy.data.objects.new('solve_points', pts)
    po.hide_render = True
    sc.collection.objects.link(po)

    # ── the dragon ──
    bpy.ops.import_scene.gltf(filepath=GLB)
    for o in list(bpy.data.objects):
        if o.type == 'MESH' and o.name.startswith('Icosphere'):
            bpy.data.objects.remove(o)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    model = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent == arm)
    fly, fire = bpy.data.actions['Fly'], bpy.data.actions['FireBreath']
    ad = arm.animation_data_create()
    for t in list(ad.nla_tracks):
        ad.nla_tracks.remove(t)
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
    scale = D.DW / width
    print(f'dragon: flying width {width:.3f} model units -> {D.DW:.2f} m, scale {scale:.3f}')

    # DragonRig: world position, turned toward the camera (Z) and leaning (its local Y = the view axis)
    rig = bpy.data.objects.new('DragonRig', None)
    aimer = bpy.data.objects.new('DragonAim', None)      # breaths: turns the head onto the aim (see below)
    orient = bpy.data.objects.new('DragonOrient', None)
    for o in (rig, aimer, orient):
        sc.collection.objects.link(o)
        o.empty_display_size = 0.3
    rig.rotation_mode = 'XYZ'                  # R = Rz(toward camera) · Ry(bank)
    aimer.parent, aimer.rotation_mode = rig, 'QUATERNION'
    orient.parent, orient.rotation_mode = aimer, 'XZY'
    arm.parent = orient
    arm.scale = (scale,) * 3
    arm.location = -center * scale

    fly_t = ad.nla_tracks.new()
    fly_t.name = 'Fly'
    s = fly_t.strips.new('Fly', 0, fly)
    s.scale = (FPS / CLIP_FPS) / ANIM_SPEED
    s.repeat = math.ceil(N / (32 * s.scale)) + 1
    # each breath on the first FireBreath track it fits on — two breaths can touch (one ends where the
    # next starts) and the NLA won't put those on one track
    fire_tracks = []
    xf = ANIM_XFADE * FPS
    for i, e in enumerate(D.fires):
        st = None
        for tr in fire_tracks:
            try:
                st = tr.strips.new(f'FireBreath_{i}', e['f'], fire)
                break
            except RuntimeError:
                continue
        if st is None:
            tr = ad.nla_tracks.new()
            tr.name = f'FireBreath_{len(fire_tracks)}'
            fire_tracks.append(tr)
            st = tr.strips.new(f'FireBreath_{i}', e['f'], fire)
        st.scale = (FPS / CLIP_FPS) / FIRE_ANIM_SPEED
        st.blend_in = st.blend_out = xf
        st.extrapolation = 'NOTHING'

    # ── motion, baked per frame: the v1 rules, measured in px through the camera ──
    U = min(W, H)
    speed_ref = SPEED * U / FPS
    yaw = D.facing(0) * HOVER_YAW
    pitch = roll = 0.0
    prev_v = (0.0, 0.0)
    base_prev = None
    k_yaw, k_pitch, k_roll = 1 - math.exp(-5 / FPS), 1 - math.exp(-4 / FPS), 1 - math.exp(-4 / FPS)
    aims = {id(e): D.aim_world(e) for e in D.fires}
    bases, sides = [0.0] * N, [1] * N                     # for the head aiming below
    for f in range(N):
        P = D.pos(f)
        C = D.cam(f)[0]
        a = P - C
        a.z = 0
        a = a.normalized() if a.length > 1e-6 else Vector((0, 1, 0))
        base = math.atan2(-a.x, a.y)                    # turns the model's view frame toward the camera
        if base_prev is not None:                       # keep it continuous (no 360° flips between keys)
            base = base_prev + math.atan2(math.sin(base - base_prev), math.cos(base - base_prev))
        base_prev = base
        r = Vector((math.cos(base), math.sin(base), 0))
        depth = max(D.project(f, P)[2], 0.05)
        k = D.F / depth                                  # px per metre at the dragon
        v = (D.pos(min(f + 1, N - 1)) - D.pos(max(f - 1, 0))) / 2
        vx, vy = v.dot(r) * k, -v.z * k                  # px / frame, y down, as in v1
        sp = math.hypot(vx, vy)
        side = D.facing(f)
        bases[f], sides[f] = base, side
        e = D.fire_at(f)
        if e:
            d = aims[id(e)] - P
            yaw_t = side * FIRE_YAW
            pitch_t = math.degrees(math.atan2(-d.z * k, abs(d.dot(r) * k) + 1))
        else:
            moving = min(1.0, sp / (0.35 * speed_ref))
            yaw_t = side * (CRUISE_YAW * moving + HOVER_YAW * (1 - moving))
            pitch_t = math.degrees(math.atan2(vy, abs(vx) + 1)) * moving
        pitch_t = max(-AIM_PITCH, min(AIM_PITCH, pitch_t))
        ax, ay = vx - prev_v[0], vy - prev_v[1]
        prev_v = (vx, vy)
        lat = (vx * -ay - -vy * ax) / max(sp, 0.8)
        roll_t = max(-1, min(1, lat * FPS * FPS / (U * 1.2))) * BANK * 40
        yaw += (yaw_t - yaw) * k_yaw
        pitch += (pitch_t - pitch) * k_pitch
        roll += (roll_t - roll) * k_roll
        rig.location = P
        rig.rotation_euler = (0, math.radians(-roll), base)
        orient.rotation_euler = (math.radians(pitch), 0, math.radians(yaw))
        rig.keyframe_insert('location', frame=f)
        rig.keyframe_insert('rotation_euler', frame=f)
        orient.keyframe_insert('rotation_euler', frame=f)

    # ── fire material + the mouth (dragon_anim.py) ──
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
        # the head's turn since rest, in armature space, applied to the rest breath direction (armature
        # space), then into the world. (dragon_anim.py takes the turn in world space, which equals this
        # only while the armature itself isn't rotated — here it is.)
        delta = head_pb.matrix.to_3x3() @ head_b.matrix_local.to_3x3().inverted()
        d = (mw.to_3x3() @ (delta @ REST_DIR)).normalized()
        jaw = arm.pose.bones['jaw']
        base = mw @ jaw.head
        tip = base + (mw.to_3x3() @ (jaw.matrix.to_3x3() @ Vector((0, 1, 0)))).normalized() * (JAW_LEN * scale)
        return base.lerp(tip, 0.9) + Vector((0, 0, 0.035 * scale)), d

    per_clip_frame = FPS / CLIP_FPS / FIRE_ANIM_SPEED
    settings = D.d['settings']
    w_aim, inherit = settings.get('fireAim', 1.0), settings.get('fireInherit', 0.3)

    # ── the head onto the aim, frame by frame (as director/world.html draws it) ──
    # The target: from the side the dragon faces, turned toward the aim from where the mouth is now
    # (× fireAim), at most AIM_YAW sideways and AIM_PITCH up / down, smoothed so the head turns rather
    # than snaps. Where the head really points (bone_5, the animator's FireBreath) is measured, and what's
    # missing goes on DragonAim — the body turns, the fire still leaves straight out of the mouth.
    k_head = 1 - math.exp(-5 / FPS)
    max_turn = math.radians(60)
    corr = {}
    for e in D.fires:
        aim = aims[id(e)]
        t_s = None
        for f in range(int(e['f']), min(N, int(math.ceil(e['f'] + D.fire_len)) + 1)):
            c = (f - e['f']) / per_clip_frame
            weight = ease((c - 16) / 8) * (1 - ease((c - fire_stop(e)) / 10))  # in for the breath, out after it
            aimer.rotation_quaternion = Quaternion()
            sc.frame_set(f)
            m, d = mouth_world()
            side = Vector((math.cos(bases[f]), math.sin(bases[f]), 0)) * sides[f]
            u = aim - m
            yaw_a = w_aim * max(-math.radians(AIM_YAW), min(math.radians(AIM_YAW),
                                math.atan2(side.x * u.y - side.y * u.x, side.x * u.x + side.y * u.y)))
            pitch_a = max(-math.radians(AIM_PITCH), min(math.radians(AIM_PITCH), w_aim * math.atan2(u.z, math.hypot(u.x, u.y))))
            fx = side.x * math.cos(yaw_a) - side.y * math.sin(yaw_a)
            fy = side.x * math.sin(yaw_a) + side.y * math.cos(yaw_a)
            t = Vector((fx * math.cos(pitch_a), fy * math.cos(pitch_a), math.sin(pitch_a)))
            t_s = t if t_s is None else (t_s + (t - t_s) * k_head).normalized()
            if weight <= 0 or w_aim <= 0:
                continue
            for _ in range(2):                         # turning the body moves the mouth a little: twice
                step = d.rotation_difference(t_s)
                if step.angle > max_turn:
                    step = Quaternion(step.axis, max_turn)
                step = Quaternion().slerp(step, weight)
                rq = rig.matrix_world.to_quaternion()
                aimer.rotation_quaternion = rq.inverted() @ step @ rq @ aimer.rotation_quaternion
                bpy.context.view_layer.update()
                m, d = mouth_world()
            corr[f] = aimer.rotation_quaternion.copy()
    q_prev = Quaternion()
    for f in range(N):
        q = corr.get(f, Quaternion())
        if q.dot(q_prev) < 0:
            q.negate()
        q_prev = q
        aimer.rotation_quaternion = q
        aimer.keyframe_insert('rotation_quaternion', frame=f)

    # ── fire: build_fire's balls, each straight out of the mouth the way it points at its birth, plus a
    # share (fireInherit) of the mouth's own motion; after that it flies on by itself ──
    random.seed(3)
    life_clip = BALL_LIFE * D_LIFE
    life = life_clip * FPS / CLIP_FPS
    light = bpy.data.objects.new('mouthglow', bpy.data.lights.new('mouthglow', 'POINT'))
    light.data.color = (1.0, 0.5, 0.15)
    light.data.energy = 0
    sc.collection.objects.link(light)
    n_balls = 0
    light_keys = {}
    for e in D.fires:
        mouths = {}
        for f in range(max(0, int(e['f']) - 1), min(N, int(e['f'] + D.fire_len) + 13)):
            sc.frame_set(f)
            m, d = mouth_world()
            mouths[f] = (m.copy(), d.copy())
        births = []
        for c in range(FIRE_FIRST, fire_stop(e)):
            fb = e['f'] + c * per_clip_frame
            f = int(round(fb))
            if f > N - 1 or f not in mouths:            # nothing to see after the clip ends
                continue
            m, d = mouths[f]
            vel = (mouths.get(f + 1, mouths[f])[0] - mouths.get(f - 1, mouths[f])[0]) / 2 * per_clip_frame
            births.append((fb, m, d, vel))
        acc = 0.0
        for fb, m, d, vel in births:
            a = surge_at(e, fb)
            acc += BALLS_PER_FRAME * D_RATE * (1 + 1.5 * (a - 1))
            n = int(acc)
            acc -= n
            for _ in range(n):
                jitter = Vector((random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1))) * 0.16 * D_SPREAD * (1 + 0.25 * (a - 1))
                bd = (d + jitter).normalized()
                speed = random.uniform(0.07, 0.1) * D_SPEED * scale * (1 + 0.5 * (a - 1))
                size = random.uniform(0.45, 0.85) * D_SIZE * scale * (1 + 0.75 * (a - 1))
                o = bpy.data.objects.new(f'flame{n_balls:04d}', blob)
                fire_col.objects.link(o)
                n_balls += 1
                f0, f1 = math.floor(fb), math.ceil(fb + life) + 1
                for f in range(f0, f1 + 1):
                    t_clip = (f - fb) / per_clip_frame
                    age = t_clip / life_clip
                    alive = 0 <= age <= 1
                    tt = max(t_clip, 0)
                    o.location = m + (bd * speed + vel * inherit) * tt + Vector((0, 0, 0.0015 * D_RISE * scale * tt ** 1.6))
                    s_ = size * (0.03 + 0.2 * age ** 0.7) * (1 - ease((age - 0.8) / 0.2)) if alive else 0
                    o.scale = (s_,) * 3
                    o.color = ramp(age if alive else 1) + [1]
                    o.keyframe_insert('location', frame=f)
                    o.keyframe_insert('scale', frame=f)
                    o.keyframe_insert('color', frame=f)
        for f in range(int(e['f']), int(e['f'] + D.fire_len) + 12):
            if f not in mouths:
                continue
            c = (f - e['f']) / per_clip_frame
            on = ease((c - 22) / 4) * (1 - ease((c - (fire_stop(e) + 2)) / 10)) * surge_at(e, f)
            m, d = mouths[f]
            light_keys[f] = (on * (300 + 80 * math.sin((96 + c) * 2.3)) * D_LIGHT * scale * scale, m + d * 0.4 * scale)
    for f in range(N):
        energy, loc = light_keys.get(f, (0.0, None))
        light.data.energy = energy
        light.data.keyframe_insert('energy', frame=f)
        if loc is not None:
            light.location = loc
            light.keyframe_insert('location', frame=f)
    print(f'fire: {len(D.fires)} breaths, {n_balls} balls')

    out_dir = os.path.join('C:/Users/noaba/dragon_render', plate + '_world')
    os.makedirs(out_dir, exist_ok=True)
    sc.render.image_settings.media_type = 'IMAGE'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    sc.render.filepath = os.path.join(out_dir, '')
    sc.frame_set(0)
    blend_dir = os.path.join(ROOT, 'blender')
    os.makedirs(blend_dir, exist_ok=True)
    path = os.path.join(blend_dir, plate + '_world.blend')
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print('saved', path)


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    build(argv[0] if argv else 'IMG_6732_25p')
