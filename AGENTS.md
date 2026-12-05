# AGENTS.md

Onboarding notes for any agent or new session picking up this project. For the full picture, see:
- [README.md](README.md) — the public overview (English, a short case study)
- [PROJECT-NOTES.md](PROJECT-NOTES.md) — the earlier Hebrew overview: how the filter behaves, how to run and deploy it
- [FLOW.md](FLOW.md) — what each slider does, in director's terms
- [DEBUG.md](DEBUG.md) — technical reference
- [TODO.md](TODO.md) — open work, by pipeline

Machine-specific setup (local paths, tool installs, private links, working agreements) lives in `AGENTS-local.md`. That file is gitignored, so it may not exist on every machine. Read it first if it's there.

## Production decision (2026-11-28): two pipelines, two kinds of shot

The film uses both versions of the dragon, each for a different kind of shot.

- **Live filter (the web app):** for shots where the iPhone itself is visible in hand. The filter runs on the phone during the take. This replaces compositing a screen insert in post, which didn't hold up well enough.
  - The filter must be reliable on the shoot day. That means it has to work offline, perform well on the phone, and be free of jitter.
- **Post-production pipeline (Blender):** for shots where the vertical phone frame is shown on its own, as a frame on the cinema screen. It's used there because its motion is more precise and fully directed, and it is still being refined.

## Project conventions

- **Testing:** the live filter is tested in a regular desktop browser at `http://localhost:5173/?debug=1`, and on the phone through Netlify Drop.
  - The camera is blocked in Claude's embedded browser pane, so you can't test the filter there.
- **Git:** a local repository, branch `main`. It holds code, docs and direction data only.
  - Video, plates, renders, `.blend` files and the animator's source project (`DragoNoa/`) stay out of git. See `.gitignore`.
- **Versions = git commits with tags:**
  - **Live filter:** the live filter lives at the repo root (`index.html` plus `3DAssets/dragon_animated/dragon_animated.glb`). Versions are tagged `filter-v1`, `filter-v2`, `filter-v3`, `filter-v3.1`, `filter-v4`, `filter-v5` and `filter-v6`.
  - **Post pipeline:** versions are tagged `post-v1` through `post-v5.2`.
  - **New version:** edit the files in place, commit, and tag it once it's approved.
  - **Retired folders:** the old per-version folders (`netify Deploy…`, `Post Production Route/versions/`) are no longer used and are gitignored. They are kept on disk only for their renders and `.blend` files.
- **Deploying a filter version to the phone:** run `python make_deploy.py <name>`.
  - It builds `deploy/<name>/` (gitignored) with `index.html`, the manifest, `_headers`, the icons and the model.
  - **With the Netlify connector:** `deploy-site` on the `ar-dragon` project (its site ID is in `AGENTS-local.md`) returns an `npx @netlify/mcp … --proxy-path …` command. Run it **from inside `deploy/<name>/`**, because it uploads the current directory. It publishes to https://ar-dragon.netlify.app, which is the test address. Netlify keeps earlier deploys, so you can roll back from its dashboard.
  - **Without the connector:** drag the folder onto Netlify Drop.
  - Never deploy the whole project folder: it contains large local media that isn't in git.
- **Two builds from one `index.html`:**
  - **Test build** → https://ar-dragon.netlify.app: the debug panel, tuning and settings.
  - **Prod build** → https://dragon-ar-prod.netlify.app: `python make_deploy.py <name> --prod` marks `<html data-build="prod">`, and the page reads it as `PROD`.
    - No debug UI (no panel, tap and `D` do nothing, no status text except errors).
    - Fixed settings: `CFG` defaults, `PERF` defaults plus `POSE_ENGINE: 'worker'`, nothing read from `localStorage`.
    - It opens straight on the back camera. The camera picker shows only if the camera fails.
  - **The camera-app overlay (`#fake-ui`):** copied from the designer's `FakeUI/fake-ui-overlay.html` (the marked parts only).
    - **Layers:** video 0, canvas 1, overlay 2, status 3, debug panel 5, picker 6.
    - **Visual only:** `pointer-events: none`, except the flip icon (`#fake-ui-flip`), which switches between the back and front cameras.
    - **Colours:** `--accent` and `--lens` (red, `#e5243b`, chosen 2026-11-30).
    - **Toggles:** `CFG.FAKE_UI` in the test build; always on in prod.
    - **Font:** Inter, from Google Fonts (needs to be bundled for offline mode).
- **Home-screen web app (since v5):** `manifest.webmanifest`, `icons/`, and iOS web-app meta tags.
  - The video and the canvas run full-bleed under the notch.
  - UI that must stay readable is inset with `env(safe-area-inset-*)`.
  - iOS keeps the status bar, translucent over the picture. True fullscreen isn't available to web apps on iPhone.
- **Flight sandbox:** a 2D prototype of the motion rules, using the same slider names as the filter. Try major behaviour changes there first. The link is in `AGENTS-local.md`.
- **Fire lab:** the real dragon, frozen in the FireBreath pose in profile, with four fire layers to compare on different backgrounds or a reference photo. The link is in `AGENTS-local.md`.
  - **The four layers:** Blender-style particles, a shader jet, a mouth light and a glow.
  - **Fire direction:** `mouth_world()` from the animator's code, which is the rotation of `bone_5` from its rest pose, applied to `(0, -0.12, 1)`. The mouth point lies along the `jaw` bone.
  - **The model** is embedded as base64 in a `.txt` file, because the dev server doesn't serve `.glb`.
  - **Values chosen in the lab go into the filter:** `FLAME_*`, `JET_*`, `MOUTH_LIGHT`, `GLOW_*` and `FIRE_STOP_FRAME`.
- **Testing without a camera:**
  1. Make a temporary copy of the page inside the project folder, so the model still loads.
  2. Add a hook on `window` that feeds synthetic landmarks into `handleResults()`.
  3. Call `frame(dt)` directly. A hidden pane pauses `requestAnimationFrame`, so the page won't run on its own.
  4. **Delete the copy when you're done.**

  Note: `npx serve` redirects `x.html?q` to `x` and drops the query string.

---

## Post-production pipeline (`Post Production Route/`)

This runs in parallel with the live app. The dragon is animated in Blender over real iPhone footage and rendered as a transparent layer (ProRes 4444 MOV with alpha). That layer is composited in Premiere / After Effects and then screen-replaced onto the phone the character holds.

Phase 1 was a "filter over the image" route, with no camera solve and no roto, up to a layer that sits on top of the video.

### Footage and tools

- **Footage:** `iPhoneShots/IMG_6731.mov` and `IMG_6732.mov`.
  - Shot on an iPhone 11 at night: HEVC 8-bit, SDR, 1080×1920 portrait, ~24 fps (6731 is nominally 23.976).
  - The two clips use different lenses (6731 looks like 0.5×; still to be confirmed).
  - `CameraShots/` is still empty; it's meant for the film camera's footage.
- **Working plates:** `plates/IMG_*_25p.mov` — ProRes 422 at 25 fps, with no audio.
  - They are conformed, not resampled: every frame is kept, so the action plays 4% faster.
  - The film is cut at 25 fps.
- **Tools:**
  - ffmpeg 9.x.
  - A dedicated Python virtual environment **outside OneDrive**. It has mediapipe 0.10.14 (the legacy Pose solution, the same as in the filter) and OpenCV.
  - **Never install packages into the base Anaconda environment.** Installing mediapipe there upgraded numpy to 2.x and broke scipy, numba and matplotlib. It was restored to numpy 1.26.4 and contourpy 1.2.0.
  - Paths are in `AGENTS-local.md`.
- **Blender:** 5.0.1, driven through the `blender` MCP server (`uvx blender-mcp`). That server talks to the legacy "BlenderMCP" add-on on port 9876, with protocol 11, and it works.
  - Don't use the `mcp__Blender__*` tools. That server times out on this setup; it reportedly needs Blender 5.1+.
  - The animator's file (`playblast.blend`) is often open in the user's Blender. Never modify it. Work in our own files, or in background Blender (`blender -b`).
- **Performer detection (test results):** MediaPipe finds the actress in 15% of frames in 6731 (she's distant and small) and 35% in 6732 (reliable when she's close). Brightening the image and using the heavy model don't help.
  - So the director tool must support manual marking, and automatic detection is only an aid.

### Director tool (Dragon Director)

- **Files:** `director/index.html` and `tools/director_server.py`, on port 5181 (launch config `dragon-director`). It opens at http://localhost:5181/director/.
- **What it does:**
  - Place the dragon with keyframes, with Catmull-Rom interpolation between them. Keys may sit outside the frame.
  - Mark fire breaths. Each FireBreath spans 100 plate frames, and the fire burns during its frames 25–75.
  - Correct the face position wherever detection missed.
  - Aim the fire.
- **"Generate draft"** lays out the scene's beats:
  1. A breath from outside the frame into it.
  2. Waiting near the wait point.
  3. Chasing once the actress appears.
  4. Breathing fire at where she stops.
  5. Finishing and chasing again.
- **Saving:** it autosaves to `director/directions/<plate>.json`, keeping a `.prev.json` backup.
- **Fire reach:** the reach shown in the tool is the real reach of the Blender fireballs, about 0.56× the dragon's width.
- **Tracking:** `tools/track_person.py <plate>` writes `tracking/<plate>.json` and proxy frames to `director/frames/<plate>/`.

### Direction → Blender → layer (screen-space route)

1. `blender -b --factory-startup --python tools/build_blender_scene.py -- <plate>` builds `blender/<plate>_dragon.blend` from the direction file. It ports the tool's logic: position, manual or automatic facing, and breaths as NLA strips.
   - **Mapping:** world units = plate pixels / 100, with an orthographic camera.
   - **Yaw/pitch/bank and fire values** are the live filter's v4 defaults.
   - **The fire** uses the animator's fireballs, keyframed per frame, plus a mouth light.
2. `blender -b blender/<plate>_dragon.blend -a` renders RGBA PNGs to a render folder outside OneDrive (path in `AGENTS-local.md`). It takes about 0.25 s per frame.
3. `python tools/make_layer.py <plate>` writes `renders/<plate>_dragon.mov` (ProRes 4444 with alpha) and `renders/<plate>_preview.mp4` (the layer over the plate).

- After any direction change, re-run all three steps.
- Bloom isn't baked in; it's done with Glow in After Effects.
- The lighting is the animator's daylight setup.

### Versions and new plates

- **Post versions:** each version the director approves is a tagged commit (`post-vN`), with its notes appended to `Post Production Route/VERSIONS.md`.
  - The code, direction, solve and tracking data are in git.
  - Renders and `.blend` files stay outside git. They live in the local folder `Post Production Route/versions/<vN - name>/`, which is gitignored.
  - The `post-v2` notes document the direction JSON format and every step needed to reproduce a render.
  - Plates are never duplicated into versions; they're regenerated from the source footage.
- **New plate:** `python tools/make_plate.py "<source>" <name> [--hdr]`.
  - `--hdr` is for iPhone HDR/HLG footage. It converts to SDR with Mobius tone mapping.
  - Source files are only ever read. ffmpeg is always called with a Python argument list, never through a shell with a Hebrew path.
- **IMG_4577** (the location test, in `iPhoneShots/טסט מצולם מיראז׳/`):
  - Shot on an iPhone 17 Pro: 4K HDR HLG, 24 fps, 610 frames.
  - focal ≈ 1600 px; the solve is accurate up to about frame 450.
  - Around frame 319, detection locks onto a person sitting in the café instead of the actress.
  - The folder also holds the film camera's `A001_…` files, which haven't been used yet.

### World route (v2: the dragon as part of the scene; no occlusion, no shadows)

1. **2D point tracking:** `blender --factory-startup --python tools/track_plate.py -- <plate>` runs in a separate Blender window, not `-b`, because the clip operators need a Clip Editor. The window closes by itself. Output: `solve/<plate>_tracks.json`.
   - The Clip Editor only advances its frame on redraw. So the script is a generator on a timer that hands control back between steps. Without that, all detection and tracking run on frame 1.
   - Detection is denser (every 4 frames) when few tracks are alive, for example during fast pans.
2. **Rotation solve:** `python tools/solve_rotation.py <plate>` (in the venv) writes `solve/<plate>_world.json`. It solves rotation only, per frame, plus a focal-length search. RANSAC rejects moving points, such as the actress.
   - Blender's full solve blew up on this shot (184 px error). The phone barely translates, so there is no parallax to solve depth from.
   - **IMG_6732:** frames 0–631 solve to about 1 px, with focal ≈ 1475 px.
   - **Frames 632–807** (fast pans with motion blur, the actress close and large): no global model holds there. Rotation is chained frame to frame (`quality: 'chained'`, with slight drift), and it still follows the pillar. The tool shows these frames in yellow on the camera row.
   - **World frame:** metres. Z is the phone's average up direction. The camera is fixed 1.35 m above an estimated floor.
3. **World director:** http://localhost:5181/director/world.html saves to `director/directions/<plate>_world.json`. On first open it imports the v1 direction.
   - A key is a screen position in a frame plus an apparent size (mouse wheel or slider). The size sets the distance. Interpolation is Catmull-Rom in world space.
   - The floor grid, track points and a "foot" line down to the floor are visual guides only.
4. **Build:** `blender -b --factory-startup --python tools/build_world_scene.py -- <plate>` writes `blender/<plate>_world.blend`, with a perspective camera from the solve and the dragon placed in the world (`dragonMeters`).
   - **Yaw/pitch/bank** follow the v1 rules, measured in a "view frame" facing the camera, so a profile stays a profile.
   - **Fire (since v3.1):** each fireball leaves the mouth in the direction the head faces at the moment it's born, plus `fireInherit` × the mouth's velocity. Both values are set in the direction file.
     - **Head aiming:** on every frame of a breath, the actual direction of `bone_5` is measured. The remaining correction toward the target goes into `DragonAim`, an empty between `DragonRig` and `DragonOrient`.
     - **The aim target** is taken from the side the dragon faces, biased toward the target by `fireAim`. It's clamped to ±50° horizontally and ±40° vertically, and smoothed. It uses the same formula as `mouthDirs()` in `world.html`.
   - **Bug fixed in v3.1:** `mouth_world()` in `dragon_anim.py` took the head's world rotation and applied it to the armature's `REST_DIR`. That's only correct when the armature itself isn't rotated.
     - In our scenes it is rotated, so the base fire direction was wrong, and the overall rotation toward the target hid the error.
     - The correct formula is `mw3 @ (pose3 @ rest3⁻¹) @ REST_DIR`.
     - `build_blender_scene.py` (the screen-space route, v1) still uses the old formula.
   - **Render:** `-a` to the render folder (`<plate>_world/`), then `make_layer.py <plate>_world`.
- **Quick solve check:** draw the world points, or a fixed "pillar" in world space, over the proxy frames.

### Screen replacement (test, v4)

The preview goes onto the handheld phone in the film camera's shots (`A001_…`, iPhone 17 Pro, 4K 25 fps Rec.709). Details are in `versions/v4 - screen test A001/README.md`.

1. **`tools/screen_track.py`:** edge-based tracking of the screen.
   - It finds the transition from the black border to the picture.
   - It fits all four edges jointly.
   - It accepts manual corner keys from `screen/<plate>_keys.json`.
2. **`tools/screen_track_ui.py`:** the main tracker. It locks onto the camera app's red UI buttons.
   - **Their colour:** high R with G ≈ B, which separates them from skin, the basket and lights.
   - **Their positions** on the screen are calibrated from good frames.
   - **Per frame:** a homography from 5+ buttons, an affine fit from 3–4, and a shape check (16:9 aspect, corner angles, jump limits).
   - Without the shape check, four mismatched buttons give a solution that is "perfect" but wrong.
3. **`tools/screen_replace.py`:** the composite.
   - **UI:** live source pixels wherever the brightness IQR on the rectified screen is below 12, in the top and bottom bands.
   - **Thumb:** a capsule around MediaPipe Hands landmarks 1–4, clipped to skin colour (Cr > 150, Cb < 111).
   - **What didn't work:**
     - "Skin coming from outside the screen" caught the floor inside the phone's picture.
     - Selfie segmentation marked the phone itself as part of the person.
   - **Output:** an MP4, plus Corner Pin keyframe data for After Effects (`screen/<plate>_cornerpin_1080/2160.txt`).

- **Shooting notes:** `דברים טכניים מהצילום באייפון.md` (iPhone capture settings). The doc version is linked in `AGENTS-local.md`.

---

## Known issues — up next

### Tests that still need a real camera (v3)

- **Body shape from MediaPipe:** does the box around the body landmarks plus `BODY_PAD` match the real body? What happens when the person turns or raises their arms?
- **`HEAD_R_PER_EYE_MOUTH = 1.5`:** an estimate of the head radius.
- **Phone performance:** each frame runs MediaPipe and measures about 2.3k vertices (about 0.2 ms on desktop). If it's too heavy, raise `VERTEX_STRIDE`.
- **The dragon from behind** (`CROSS_YAW` > 90) and at a steep nose tilt (`AIM_PITCH`): check them on the real model, not the placeholder box.
- **Fire (v4) on the phone:** about 50 fireballs plus glows in flight. It should be light, but it hasn't been tested on a device. The mouth light strength (`MOUTH_LIGHT_GAIN`) was tuned by eye, so check it against the camera.

### Yaw jitter (left–right) — found and fixed (v6, 2026-12-05)

Reproduced in a headless simulation: during the freeze before a breath, yaw flipped ~10° every few frames.
- **Cause:** `attackSpot()` re-chose the side of the face on every frame. Near a screen edge both sides are about equally squeezed, so the pick flipped with each pose update, and the firing pose (±`FIRE_YAW`) flipped with it.
- **Fix:** the side is chosen once per attack (`D.attackSide`). It may switch only during APPROACH, and only to a clearly roomier side; it's locked in WINDUP and BREATH.
- Still to confirm on the phone.

### Faster attacks + the jump before firing (v6, 2026-12-05)

Old and new values are tabled in [DEBUG.md](DEBUG.md) → "v6".
- **New defaults:** `SPEED` 0.5, `TURN` 2, `HOVER_TIME` 0.5, `ANIM_SPEED` 1.15, `BREATH` 0.3.
  - The first v6 try was `SPEED` 0.36, `TURN` 1.4, `ANIM_SPEED` 1. Noa: "much better, but it should move much faster".
- **New settings:**
  - `WINDUP_SPEED` 2: plays only the freeze before a breath faster.
  - `ATTACK_DIRECT` on: when a stop will be an attack, turn into APPROACH while still flying, from 0.12 U out, instead of braking into a hover.
- **The jump:** APPROACH now uses the arrival (firing) pose directly, with `ease` = 1. The blend weight `D.ease` is itself smoothed, so no state change moves the target pose in one frame.
- **Simulated result:** arrival to fire 3.4–5.2 s → 1.75–2.45 s. Entering an attack, the yaw rate peaks at about 120°/s, against about 300°/s before, with no detour to the front view.
- **Testing hook:** `window.__dragon` exposes `D`, `CFG`, `frame`, `handleResults` and `head`.
  - With a viewport size set (a hidden pane has 0×0), feed synthetic landmarks and step `frame(1/60)`.

### Frame rate on the shooting phone (in progress, v6)

The shooting phone is an iPhone 11. A screen recording of v4 there showed about 32 fps, with freezes of 70–170 ms. The main suspect is MediaPipe Pose: it ran the full model on a 1280×720 picture, on every camera frame, on the same thread as rendering.

- **Debug panel → "ביצועים":**
  - **Readout:** render fps, freezes over 50 ms, pose rate and duration, CPU time per frame, and pixel count.
  - **Settings:** `DPR`, `ANTIALIAS`, `POSE_MODEL`, `POSE_HZ`, `POSE_INPUT` and `EXTENTS_EVERY`.
  - **Storage:** the settings live in the `PERF` object, saved in `localStorage` under `dragon-perf`, so a home-screen launch keeps them. The defaults reproduce v5.
- **Pose detection now runs in our own loop:** a `requestVideoFrameCallback` loop on the single `getUserMedia` stream.
  - camera_utils' `Camera` used to open a second stream; it's been removed.
  - Detection is throttled to `POSE_HZ`, never runs twice at once, and can be fed a downscaled copy (`POSE_INPUT`).
- **Next:** read the numbers on the iPhone 11, then set the defaults for v6.
- **Desktop baseline:** about 21 ms per detection, and about 16 ms with `POSE_INPUT` 320. The lite and full models perform the same on desktop.
- **iPad (2026-11-28):**
  - **Defaults:** 48–50 fps, 0 freezes, pose 21/s at 24 ms, CPU 0.5 ms per frame.
  - **`POSE_INPUT` 320 + `POSE_HZ` 15 was *worse*:** 45 fps, with pose taking 30 ms. The 2D-canvas downscale costs more than it saves there.
  - **Pose isn't clearly the limit:** fewer detections didn't raise the frame rate. Next test is `POSE_HZ` off (which separates rendering from pose), then `DPR` 1 / `ANTIALIAS` off.
  - **Pixel density:** both the iPad and the iPhone 11 are 2× screens, so the "cap DPR at 2" advice changes nothing on them.
  - **`POSE_HZ` off → a steady 60 fps (worst gap 19 ms).** So pose detection on the main thread is the cause. `DPR` 1 / `ANTIALIAS` off only reached 55–56.
- **Fix in test: `POSE_ENGINE` = `'worker'`** — a big button at the top of the debug panel, remembered like the other `PERF` settings.
  - **What it runs:** `pose-worker.js`, a classic worker running `@mediapipe/tasks-vision` 0.10.21 PoseLandmarker (lite or full per `POSE_MODEL`, CPU delegate, VIDEO mode).
  - **What goes over and back:** frames are sent as `createImageBitmap(video)`, and `POSE_INPUT` uses its resize options. The 33 landmarks come back with per-point visibility into the same `handleResults()`.
  - **Loading quirk:** the CDN serves `vision_bundle.cjs` as `application/node`, which `importScripts` refuses. So the worker fetches it with a sync XHR and evaluates it with a stand-in `exports`.
  - **Fallback:** if the worker fails, the main engine takes over and the error shows under the button.
  - **Smoothing:** tasks-vision has no `smoothLandmarks`; `TRACK_SMOOTH` still smooths the head and body.
  - **Desktop numbers:** about 25–30 ms per detection in the worker.
  - **First phone result (2026-11-28):** an old Android phone went from 11 fps on the main engine to 83 fps on the worker.
  - **iPhone 11 (Michal), first try:** the worker failed with "Can't find variable: document" and fell back to the main engine.
    - **Readings on the main engine:** pose 16–18/s at about 48 ms, with 47–87 freezes per 5 s, so about 16 fps.
    - **Cause:** tasks-vision's `Oo()` decides by user agent whether OffscreenCanvas is usable. For iOS browsers other than Safari (e.g. Chrome: "CriOS", no "Version/NN") it falls back to `document.createElement('canvas')`.
    - **Fix:** the worker always passes `canvas: new OffscreenCanvas(1, 1)`. Verified with a spoofed Chrome-iOS user agent.
    - **Note:** use Safari for the home-screen app.
  - **iPhone 11 (Michal), retest with the worker (2026-12-05):**
    - **Render:** 16 fps → **30 fps**, 0 freezes (worst gap 34 ms), CPU 1.5 ms per frame.
    - **Pose (full model):** 7/s, at 119 ms per call (106 ms of worker compute).
    - **Low Power Mode was on** (yellow battery), which caps Safari at 30 fps. So 30 is likely that cap; it's now in the shooting checklist. Still to test: `POSE_MODEL` lite, with Low Power Mode off.
- **Camera after returning from another app:** camera_utils used to restart the paused video on every frame, so dropping it froze the picture on return. `resumeCamera()` now handles this:
  - **When it runs:** on `visibilitychange`, `pageshow`, `focus`, a video `pause`, and a track's `ended`.
  - **What it does:** it plays the video again. If the system ended the camera track, it reopens the same camera.
- **Testing hook:** `window.__dragonPerf` exposes `PERF`, `perfLog` and the loop's state.

### Offline operation (before the shoot)

All libraries load from CDNs, about 20–25 MB including the model. The plan: bundle everything locally, add a service worker, and support "Add to Home Screen" on Netlify.

---

## Fixed

- **v3:** the simulation froze on `dt = 0` (a division by dt in the bank calculation). The real code guards against it from the start.
- **v3:** a fireball was born inside the head. The attack point didn't account for the snout sticking out in profile, and the screen edge pushed it inward.
- **v3:** the dragon's bounding box was twice its real size, because it was measured from the rest pose. It's now measured from the animated vertices.
- **v3:** the dragon got stuck when its path was planned while it was narrow and it then turned into profile.
- **v1:** FIRING ignored tracking loss. It's now cancelled after 400 ms.

---

## Latest updates

- **v4:** the animator's fire (Blender fireballs) replaces the orange ball, with bloom and a mouth light, as chosen in the fire lab. Details: [DEBUG.md](DEBUG.md) → "האש (v4)".
- **v3:** a rewrite of the behaviour.
  - The dragon circles the person in the empty part of the frame, at a constant size.
  - Exact screen bounds, yaw/pitch, and attacks from the side.
  - Details: [DEBUG.md](DEBUG.md) → "עדכון אחרון — v3".
