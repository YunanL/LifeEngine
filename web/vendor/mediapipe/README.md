Local face detection dependencies

- @mediapipe/tasks-vision 0.10.22-rc.20250304, from https://registry.npmjs.org/@mediapipe/tasks-vision/-/tasks-vision-0.10.22-rc.20250304.tgz
- BlazeFace short range float16 model, from https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/latest/blaze_face_short_range.tflite (downloaded 2026-12-07)
- MediaPipe upstream: https://github.com/google-ai-edge/mediapipe
- License: Apache 2.0; see LICENSE.

These assets are served from this directory. Camera frames stay in the browser and are not posted to the Python service. Detection uses a CPU worker, with at most one frame in flight and a 120 ms sampling interval. No identity recognition or face templates are implemented.
