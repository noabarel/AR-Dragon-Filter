# TODO

Open work, grouped by pipeline. See [AGENTS.md](AGENTS.md) for context on each item.

## Live filter — shoot readiness

The live filter is now used on set for shots where the iPhone is visible in hand, so it must be reliable on the day.

- [x] **Full screen on iPhone** (`filter-v5`): home-screen web app, verified on the phone 2026-11-28.
- [ ] **Camera permission on every launch:** iOS asks again each time the home-screen app opens. This is an iOS limitation for web apps. Look into mitigations (e.g. keep the app open between takes; remember the chosen camera so only the system prompt remains).
- [ ] **Remove the Netlify badge** from the deployed page.
- [ ] **Social-camera UI layer:** an overlay that reads as a familiar social camera app (Snapchat-like), but is original enough to avoid copyright and trademark issues. No logos, no exact icons, no exact layout.
- [ ] **Offline mode:** bundle all libraries and the pose model locally (~20–25 MB, currently loaded from CDNs), add a service worker, and support "Add to Home Screen". The page must open in airplane mode.
- [ ] **Shoot mode:** a clean build with nothing debug-related on screen (sliders, camera picker, status text).
  - [ ] Decide what the screen shows: a camera-app-style UI (record button, timer) or the dragon only.
- [ ] **Real-device tests** (only verified on desktop so far):
  - [ ] Performance and heat over several minutes of continuous use.
  - [ ] The body box (`BODY_PAD`) against a real body, including turning around and raised arms.
  - [ ] The head-radius estimate (`HEAD_R_PER_EYE_MOUTH = 1.5`).
  - [ ] The dragon seen from behind (`CROSS_YAW` > 90) and at steep nose tilt (`AIM_PITCH`).
  - [ ] Fire load on the phone (~50 fireballs plus glows), and the mouth light strength (`MOUTH_LIGHT_GAIN`) against the camera.
- [ ] **Yaw jitter (left–right) when the dragon is parked:** waiting on screenshots of the case. Don't fix it blind.
- [ ] **Backup recording:** optionally record the filter's output on every take, so a clean file is available for fixes in post.
- [ ] **Visual match with the post version:** the same dragon appears in both, so compare size, lighting and fire. The filter has bloom; post uses Glow in After Effects.
- [ ] **Cleanup:** remove the duplicate `getUserMedia` stream; replace camera_utils' `Camera` with a `requestVideoFrameCallback` loop.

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
