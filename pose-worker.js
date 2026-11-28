// Pose detection off the main thread (POSE_ENGINE = 'worker').
//
// The page sends camera frames as ImageBitmaps; this worker runs MediaPipe's PoseLandmarker
// (@mediapipe/tasks-vision) and sends back the 33 landmarks — the same points, in the same order
// and the same normalised coordinates, as the legacy @mediapipe/pose the page uses otherwise.
// Rendering never waits for detection: however long a detection takes on the phone, it runs here.
//
// A classic (not module) worker: tasks-vision loads its WASM glue with importScripts(), which
// module workers don't have. Its CommonJS bundle is evaluated into a stand-in `exports` object —
// fetched as text, because the CDN serves .cjs as application/node, which importScripts refuses.
const TASKS_VERSION = '0.10.21';
const TASKS_BASE = `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${TASKS_VERSION}`;
const MODELS = {
  0: 'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task',
  1: 'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/1/pose_landmarker_full.task',
};

function loadCjs(url) {
  const xhr = new XMLHttpRequest();
  xhr.open('GET', url, false); // synchronous is fine in a worker
  xhr.send();
  if (xhr.status !== 200) throw new Error(`load ${url}: HTTP ${xhr.status}`);
  const exports = {};
  new Function('exports', 'module', xhr.responseText)(exports, { exports });
  return exports;
}
const { FilesetResolver, PoseLandmarker } = loadCjs(`${TASKS_BASE}/vision_bundle.cjs`);

let landmarker = null, loadingModel = null, lastTs = 0;

async function load(model) {
  const fileset = await FilesetResolver.forVisionTasks(`${TASKS_BASE}/wasm`);
  const lm = await PoseLandmarker.createFromOptions(fileset, {
    baseOptions: { modelAssetPath: MODELS[model] ?? MODELS[1], delegate: 'CPU' },
    // Our own canvas, always. Without it tasks-vision decides from the user agent whether
    // OffscreenCanvas is usable, and for Chrome (and other non-Safari browsers) on iOS — whose UA
    // says "Safari" but has no "Version/NN" — it falls back to document.createElement('canvas'),
    // which throws in a worker ("Can't find variable: document"). Seen on Michal's iPhone 11.
    canvas: new OffscreenCanvas(1, 1),
    runningMode: 'VIDEO',
    numPoses: 1,
    minPoseDetectionConfidence: 0.5,
    minPosePresenceConfidence: 0.5,
    minTrackingConfidence: 0.5,
  });
  if (landmarker) landmarker.close();
  landmarker = lm;
  loadingModel = null;
  self.postMessage({ type: 'ready', model });
}

self.onmessage = async (e) => {
  const msg = e.data;
  if (msg.type === 'init') {
    if (loadingModel === msg.model) return;
    loadingModel = msg.model;
    try {
      await load(msg.model);
    } catch (err) {
      loadingModel = null;
      self.postMessage({ type: 'error', message: String(err && err.message || err) });
    }
    return;
  }
  if (msg.type === 'frame') {
    const { bitmap } = msg;
    if (!landmarker) { bitmap.close(); self.postMessage({ type: 'skipped' }); return; }
    const t0 = performance.now();
    // detectForVideo needs strictly increasing timestamps
    const ts = Math.max(lastTs + 1, Math.round(msg.ts));
    lastTs = ts;
    let landmarks = null;
    try {
      const res = landmarker.detectForVideo(bitmap, ts);
      const lm = res.landmarks && res.landmarks[0];
      if (lm) landmarks = lm.map((p) => ({ x: p.x, y: p.y, z: p.z, visibility: p.visibility ?? 1 }));
    } catch (err) {
      self.postMessage({ type: 'error', message: String(err && err.message || err) });
    }
    bitmap.close();
    self.postMessage({ type: 'result', landmarks, ms: performance.now() - t0 });
  }
};
