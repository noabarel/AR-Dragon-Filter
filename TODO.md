# TODO

Open work, grouped by pipeline. See [AGENTS.md](AGENTS.md) for context on each item.

## Live filter — shoot readiness

The live filter is now used on set for shots where the iPhone is visible in hand, so it must be reliable on the day.

**Order of work (agreed 2026-11-28):**
1. Frame rate (v6).
2. Animation smoothness.
3. The UI layer: the designer's new version, then building it in.

- [ ] **Green box instead of the dragon, in Michal's home-screen app (2026-12-05).** The green box was the placeholder, shown until the ~10 MB model loaded, so the model didn't load (or not yet) in the home-screen app.
  - [x] **Prod since 2026-12-05:** the placeholder is never drawn. A "טוען את הדרקון… N%" message shows while loading, with a slow-connection hint after 20 s. On failure, the reason shows with a "נסו שוב" button.
  - [ ] **Ask Michal:** delete the icon, re-add it from Safari at https://dragon-ar-prod.netlify.app, and send a screenshot if the error message shows. The real fix for a weak connection on set is offline mode.
- [x] **Full screen on iPhone** (`filter-v5`): home-screen web app, verified on the phone 2026-11-28.
- [ ] **Camera permission on every launch:** iOS asks again each time the home-screen app opens. This is an iOS limitation for web apps. Look into mitigations (e.g. keep the app open between takes; remember the chosen camera so only the system prompt remains).
- [ ] **Which back lens the browser picks:** `facingMode: 'environment'` lets the browser choose.
  - **OnePlus Nord (Android):** it picks the **ultra-wide**.
  - **iPhone:** Safari usually gives "Back Camera", the main 1×. To be confirmed by Michal's test 1 (the lens test in the shooting notes).
  - **If it's wrong:** choose the device by label with `enumerateDevices()`.
    - iPhone: prefer "Back Camera" over "Back Ultra Wide Camera" and the virtual "Dual Wide" / "Triple" devices.
    - Android: usually "camera2 0".
    - Labels only appear after permission is granted, so open once, pick, and reopen.
- [x] **Remove the Netlify badge on the prod project** (`dragon-ar-prod`): turned off in the dashboard, 2026-11-30 (the connector can't change it).
- [x] **Remove the Netlify badge** ("Powered by Netlify") from the deployed page — turned off in the Netlify dashboard, 2026-11-28.
- [ ] **⭐ 1. Frame rate on the shooting phone (iPhone 11) → v6.** Deployed for testing; not committed yet.
  - **The problem:** a screen recording of v4 in Safari showed about 32 fps, with freezes of 70–170 ms.
  - [x] **A readout and settings in the debug panel ("ביצועים").**
  - [x] **Found the cause:** MediaPipe on the render thread. With pose detection off, the iPad holds 60 fps.
  - [x] **Built the `POSE_ENGINE` button:** `worker` runs tasks-vision in `pose-worker.js`.
    - **OnePlus Nord (Android):** 11–16 → 80+ fps.
    - **iPad:** 55 → 60 fps.
  - [x] **Fixed a worker crash** on iOS browsers other than Safari ("Can't find variable: document").
  - [x] **Camera after leaving and returning to the app** (it froze once camera_utils was removed): `resumeCamera()`. Works on Android.
  - [x] **Michal's retest (2026-12-05), iPhone 11, worker:** 16 → **30 fps**, 0 freezes. Pose ran 7/s at about 119 ms (full model).
  - [ ] **Next quick test:** `POSE_MODEL` lite, with Low Power Mode off. It decides the v6 model, and whether 30 fps is a ceiling.
  - [ ] **Old note:** Check the RENDER, FREEZES and WORKER COMPUTE rows, and whether tracking jitters without the legacy `smoothLandmarks` (if so, adjust `TRACK_SMOOTH`).
  - [ ] **Then:** set the v6 defaults (worker on), commit, tag `filter-v6`.
- [ ] **⭐ 2. Animation smoothness:** see "Animation smoothness" below.
- [ ] **⭐ 3. UI layer (after 1 and 2):**
  - [ ] **The designer's version:** get the updated UI from the designer session, who is preparing another version now. Wait for the director's approval; the HTML comes from Noa.
    - **Proposal so far:** `FakeUI/Dragon AR – הצעה UI מזויף לסרט.pdf`. It's still a work in progress; don't commit it yet.
  - [x] **First build-in (2026-11-30):** the designer's overlay (`or_2046`, red lens) is in both builds, and the flip icon switches cameras. Live at dragon-ar-prod.netlify.app.
  - [ ] **Remaining:** a social-camera UI layer over the filter. It should read as a familiar app (Snapchat-like), but be original enough to avoid copyright and trademark issues: no logos, no exact icons, no exact layout. It also needs to fit shoot mode and the 25 fps backup recording.
- [ ] **Offline mode:** bundle all libraries and the pose model locally (~20–25 MB, currently loaded from CDNs), add a service worker, and support "Add to Home Screen". The page must open in airplane mode.
- [ ] **Shoot mode:** a clean build with nothing debug-related on screen (sliders, camera picker, status text).
  - [ ] Decide what the screen shows: a camera-app-style UI (record button, timer) or the dragon only.
- [ ] **Real-device tests** (only verified on desktop so far):
  - [ ] Performance and heat over several minutes of continuous use.
  - [ ] The body box (`BODY_PAD`) against a real body, including turning around and raised arms.
  - [ ] The head-radius estimate (`HEAD_R_PER_EYE_MOUTH = 1.5`).
  - [ ] The dragon seen from behind (`CROSS_YAW` > 90) and at steep nose tilt (`AIM_PITCH`).
  - [ ] Fire load on the phone (~50 fireballs plus glows), and the mouth light strength (`MOUTH_LIGHT_GAIN`) against the camera.
- [ ] **Animation smoothness ("more alive") — #2 in the order of work:** see the list of ideas in the 2026-11-28 session (breathing tied to wing beats, varied speed, springy turns with overshoot, flap rate by state, irregular hovering). Add them as an "ALIVE" slider group, where 0 = v5 behaviour.
  - [x] **The tail-first glide before firing (2026-12-05):** it happened in APPROACH, in every attack. Fixed with a planned arc that bulges up, a turn into profile gated by progress and by heading, and the side locked per attack. Simulated: 0 backward, no sagging arcs. Approved on the test site and deployed to prod, 2026-12-05.
  - [x] **Step 3 reverted entirely (2026-12-05):** `index.html` is back to exactly the prod version (`f32b238`). Noa: "a nice idea, but it doesn't look good". FLAP_LIFT is gone too. The panel-scroll fix (`e3dd99e`) was re-applied on its own afterwards: it changes only the debug panel.
  - [x] **Step 3, "alive" motion (2026-12-05), test site:** `ARRIVE_GLIDE` 0.7, `FLAP_LIFT` 0.5 (auto-calibrated to the Fly clip's wing tip), `DRIFT` 0.5, `FLAP_PACE` 0.5, `SKIP_HOVER` 0.3. Details in DEBUG.md.
    - **Noa on the phone: "small jumps".** Back to before step 3, keeping only `FLAP_LIFT`, raised to 1.2. The other four were then removed from the code entirely; they're recoverable from commit `1ba6ff9`.
  - [x] **Step 2, weighted turns (2026-12-05):** `TURN_WEIGHT` 0.5. Yaw, pitch and bank now turn on a damped spring (`turnToward()`), with about 4% overshoot; 0 = v5.
  - [x] **Prod updated (2026-12-05):** the faster version, then weighted turns (`TURN_WEIGHT` 0.5) after Noa approved them on the test site.
  - [x] **Faster version (2026-12-05):** new defaults plus `WINDUP_SPEED` and `ATTACK_DIRECT`. Old and new values are in DEBUG.md → v6.
  - [x] **The jump before firing (confirmed in the iPad video, 2026-11-28) — fixed in v6, 2026-12-05:** it's at **HOVER → APPROACH**, not WANDER → HOVER (that one is smooth).
    - **What it looks like:** the dragon hovers almost in profile. Within 2–3 frames (~70 ms) it snaps to facing the camera with its nose down, and it starts moving at once. Then it turns back into profile to fire.
    - **Where in the video:** 3.35 s and 11.15 s of `ScreenRecording_11-28-2026_21-08-20_1.mov`.
    - **Cause:**
      - In APPROACH the rotation easing (`ease`, from the distance to the new target `attackSpot()`) restarts near 0. So the target pose jumps from the hover pose straight to the flight pose.
      - Heading toward the face is mostly vertical. That means the flight yaw is near 0 (front view) and the flight pitch is at the `AIM_PITCH` limit (nose down/up).
      - `D.yaw` and `D.pitch` follow with `smooth(5)` and `smooth(4)`, which is fast enough to read as a snap.
    - **Fix direction:**
      - Keep the pose continuous into APPROACH. The attack spot is close, so blend from the current pose straight to the fire pose (`FIRE_YAW`), not via the flight pose.
      - Ease the speed in instead of switching the target and max speed on one frame.
      - Rotations could use a spring (with a little overshoot) or a rate limit instead of plain exponential smoothing.
- [x] **Yaw jitter (left–right) when the dragon is parked:** reproduced in simulation and fixed (attack side locked per attack, v6). Confirm on the phone.
- [ ] **Backup recording:** optionally record the filter's output on every take, so a clean file is available for fixes in post.
  - **Decided 2026-11-28:** the filter renders at the screen's rate (60) for the film camera. The recording is a separate output at exactly 25 fps, made to be usable in the edit as is, not just as a fallback.
  - **Frame rate:** record at a constant 25 fps to match the film.
    - Use a composite canvas (camera + dragon, plus the fake UI if wanted) with `captureStream(0)` + `requestFrame()` on a 25 Hz clock.
    - Aim each recorded frame at a simulation time of exactly k/25 s, so the file needs no conversion.
    - Check the output's timestamps with ffprobe.
    - iOS screen recording can't be set to 25: it's variable, up to 60, and only keeps changed frames.
    - It also burns in the status bar and the red recording dot.
  - **Only after the frame-rate work:** recording adds load on the phone (compositing and encoding).
  - **Quality:** the recording can only be as sharp as the camera stream, which is 1280×720 today. Weigh a 1080p stream against its performance cost.
- [ ] **Visual match with the post version:** the same dragon appears in both, so compare size, lighting and fire. The filter has bloom; post uses Glow in After Effects.
- [x] **Cleanup:** removed the duplicate `getUserMedia` stream; camera_utils' `Camera` replaced by a `requestVideoFrameCallback` loop (v6, uncommitted).

## Post-production pipeline

- [ ] Notes from the director on v5.2 (noa+michalFixes).
- [ ] Decide on `fireInherit`, the fire drifting with the dragon's motion (currently 1).
- [ ] Decide on a glow layer for the surge at the end of the last breath.
- [ ] Design the in-film camera UI layer.
- [ ] `build_blender_scene.py` (screen-space route) still uses the old `mouth_world()` formula. Port the v3.1 fix if that route is used again.
- [ ] iPhone 11 25 fps test: when the clip arrives, check with ffprobe that the frame rate is a constant 25.
- [x] ~~Screen replacement on the handheld phone (hair over the screen, the whip pan at 287–300)~~: superseded by the live filter for these shots (2026-11-28).

## Repository

- [ ] Before making the repo public, move local paths out of `tools/` and the version folders, into a local config.
