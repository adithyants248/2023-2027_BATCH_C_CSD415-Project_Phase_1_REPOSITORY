# AI-Powered Smart Elderly Fall Detection and Emergency Response System

## Complete Implementation Handbook

**A beginner's guide to the current code, demonstration, and project viva**

Prepared for a four-member final-year B.Tech Computer Science team. Source snapshot: 12 October 2026. Project root: `C:\Users\adith\OneDrive\Desktop\PROJECTS\elderly-fall-detection`.

**Read this first:** This is an academic prototype. Camera processing, saved-model inference, synthetic transition verification, API integration, and a mock caregiver/hospital workflow are implemented. A successful supervised real-camera fall followed by a fresh alert in both interfaces remains **Not verified**. It is not a certified medical device or an emergency-dispatch service.

The handbook documents the working tree, including the recent two-step temporal-onset correction. It does not change application code, model files, configuration, or Git history. The supplied GitHub address is `https://github.com/adithyants248/elderly-fall-detection`; the remote could not be verified through the browser during this preparation. The local working tree is the authoritative source here.

### How to study this handbook

First read Chapters 1, 2, 9, 13, and 17 to understand the product and its boundaries. Then study Chapters 4-8 for the AI path and Chapters 10-12 for the application path. Rehearse Chapter 19, divide the presentation using Chapter 21, and practice Chapter 20 aloud. Use Chapter 22 immediately before the review.

Evidence labels used throughout:

| Label | Meaning |
| --- | --- |
| Verified in code/artifact | Inspected source or a saved file establishes the claim. It does not imply successful field deployment. |
| Verified test result | A completed test run in this session history establishes the stated software behavior. |
| Historical notebook result | A stored training/evaluation output; not a new live-camera measurement. |
| Synthetic test | Test-generated poses, frames, probabilities, or HTTP responses; not a recording of a real fall. |
| Engineering rationale | A reasonable explanation or proposed design choice, not a claim about the team's historical decision. |
| Not verified / Needs confirmation | Evidence is insufficient. Do not present the point as completed. |

### Evidence register

| ID | Primary source | What it establishes |
| --- | --- | --- |
| E1 | `src/core/fall_detection/{camera,model_schema,preprocessing,gru_inference,transition}.py` | Current camera, features, saved-model contract, live inference, and onset logic. |
| E2 | `src/core/fall_verification/post_fall.py` | Current GRU-path verification, timing, latch, and one-time event emission. |
| E3 | `src/api/{app,camera,context,models}.py`; `src/caregiver/`; `src/hospital/` | API, worker lifecycle, repositories, acknowledgment, retry, and mocks. |
| E4 | `src/api/templates/dashboard.html`; `src/api/static/` | Actual browser interface and polling. |
| E5 | `mobile/lib/`; `mobile/test/`; `mobile/pubspec.yaml` | Flutter implementation, dependencies, and test scope. |
| E6 | `colab_reference/Fall_Detection_Dataset.ipynb` | Training code, dataset paths, sequence labels, and stored evaluation outputs. Notebook cell numbers below are one-based physical positions. |
| E7 | `colab_reference/` artifacts; `models/fall_detection/reconstruction.json`; `scripts/validate_gru_artifacts.py` | Model/scaler/arrays, recovered medians, and reconstruction checks. |
| E8 | Completed immediately preceding implementation session | Focused suite: 199 passed, 16 subtests; full suite: 281 passed, 56 subtests, four dependency warnings. These are not rerun merely to typeset this handbook. |
| E9 | Earlier completed UI checks in this conversation | Flutter analyze: no issues; Flutter tests: 17 passed; web build and Chrome demo workflow passed. No Flutter code changed in the subsequent sparse-descent fix. |
| E10 | Recent hardware checks and user-reported failed trial | Camera frames were processed, but no supervised fresh real-camera alert was proven. User reported a standing-to-bed trial without an alert. |

Older `LIVE_PIPELINE.md` and `output/live-pytest-final.txt` report 209 tests. They predate later additions; do not quote them as the latest count. This handbook records both the evidence source and its limits.

<!-- TOC -->

## Contents

- [1. Project overview](#1-project-overview)
- [2. Complete system architecture](#2-complete-system-architecture)
- [3. Technology stack and justification](#3-technology-stack-and-justification)
- [4. Computer vision fundamentals](#4-computer-vision-fundamentals)
- [5. Feature extraction: our 20 features](#5-feature-extraction-our-20-features)
- [6. Data preprocessing and sequence construction](#6-data-preprocessing-and-sequence-construction)
- [7. GRU model: training and inference](#7-gru-model-training-and-inference)
- [8. Movement transition and fall candidate gating](#8-movement-transition-and-fall-candidate-gating)
- [9. Post-fall verification and event creation](#9-post-fall-verification-and-event-creation)
- [10. FastAPI backend](#10-fastapi-backend)
- [11. Web caregiver dashboard](#11-web-caregiver-dashboard)
- [12. Flutter caregiver application](#12-flutter-caregiver-application)
- [13. Caregiver and hospital emergency workflow](#13-caregiver-and-hospital-emergency-workflow)
- [14. Complete repository file structure](#14-complete-repository-file-structure)
- [15. Installation, configuration, and execution](#15-installation-configuration-and-execution)
- [16. Testing and evaluation](#16-testing-and-evaluation)
- [17. Current implementation status](#17-current-implementation-status)
- [18. Next development plan](#18-next-development-plan)
- [19. Implementation slide and presentation script](#19-implementation-slide-and-presentation-script)
- [20. Faculty viva question bank](#20-faculty-viva-question-bank)
- [21. Suggested division for four teammates](#21-suggested-division-for-four-teammates)
- [22. Glossary and quick revision](#22-glossary-and-quick-revision)

<!-- /TOC -->

# 1. Project overview

## 1.1 The problem in plain English

A person may fall when a caregiver is not watching. A camera-based monitoring application can help bring a possible incident to a caregiver's attention. The engineering problem is not merely recognizing a person on the floor. It is deciding whether a relevant movement occurred, checking what happened afterward, avoiding repeated alerts, and delivering a clear record to somebody who can respond.

Our objective is to connect computer vision and a temporal neural network to an understandable caregiver workflow. A **temporal** method uses observations over time. The project estimates human body points, calculates movement features, predicts a fall score from a sequence, checks movement evidence and subsequent stillness, and creates a reviewable event.

## 1.2 Four different jobs

| Job | Meaning in this project | Implementation |
| --- | --- | --- |
| Detection | Estimate whether recent movement resembles fall-labeled training windows, with onset evidence. | `GRUInference.update()` and `TransitionEvidence.update()` |
| Verification | Observe low motion for three seconds after an eligible candidate. | `PostFallVerifier.update()` |
| Alert delivery | Store a confirmed event, record a mock notification, and let clients retrieve it. | `CameraWorker._deliver()`, caregiver service, `/api/falls` |
| Emergency response | Let a caregiver acknowledge, choose a fictional hospital, and record a mock request. | `EmergencyResponseService` and both interfaces |

These stages must not be merged in a viva answer. A high model score is not a verified fall; a local alert record is not a dispatched ambulance.

## 1.3 Scope and practical use

The intended demonstration uses one visible person, a fixed laptop webcam, one FastAPI process, a browser dashboard, and Flutter Web connected to the same process. A caregiver sees the event, checks the person, acknowledges it, and optionally exercises the mock hospital workflow. The current system has no patient assignment database, verified identity service, background mobile push, or real hospital connection.

The useful engineering contributions are the separation of scaled model input from raw verification motion; causal live filling; a movement gate that rejects static startup despite a high score; explicit one-event latching and rearm; and shared API contracts for two interfaces. These are verified implementation choices, **not a claim of novel research or superiority over published systems**.

## 1.4 Limitations to state openly

The prototype depends on camera framing, visibility, inference speed, and the training domain. Falls during warmup, occlusion, slow collapse, identity swaps, or motion not satisfying the gate may be missed. Intentional rapid movements may resemble a fall. The verifier has no independent medical assessment and no explicit absolute lying-posture classifier. Storage and retry queues disappear when the process exits. Real-camera sensitivity, false-alarm rate, and end-to-end alert latency are **Not verified**.

**Viva sentence:** "We implemented a multi-stage camera-to-caregiver prototype. Its software workflow is tested, but we distinguish that from real-world fall-detection accuracy and from real emergency dispatch."

Sources: E1-E3; `LIVE_PIPELINE.md`, with current code taking precedence.

# 2. Complete system architecture

## 2.1 The actual flow has two feature branches

The requested linear diagram is broadly correct, but one important branch must be shown: the GRU receives filled, scaled values, whereas onset and inactivity checks receive **raw** observations. A prediction made from imputed values must not prove that an unseen person is motionless.

```mermaid
flowchart TD
 A[Webcam or recorded video] --> B[YOLO Pose and person selection]
 B --> C[20 ordered raw features]
 C --> D[Causal filling and saved scaler]
 D --> E[60 x 20 window and saved GRU]
 C --> F[Raw movement transition and quiet gate]
 E --> G[Probability at least 0.30 plus eligible movement]
 F --> G
 G --> H[PostFallVerifier: 3 seconds observed inactivity]
 H --> I[One event payload and latched episode]
 I --> J[Worker retry, adapter, in-memory repository]
 J --> K[FastAPI: dashboard and Flutter polling]
 K --> L[Acknowledge, choose mock hospital, record response]
```

## 2.2 Inputs, outputs, and failures

| Stage and source | Input and processing | Output and failure behavior |
| --- | --- | --- |
| `GRUCameraSource.open/read` | Opens integer camera index or file path; reads a frame and source timestamp. | Image and time. Camera failure raises `CameraUnavailable`; file EOF stops processing. |
| `first_person` / `PersonTracker.track` | YOLO pose at detection confidence 0.25; first detection by default, tracking optionally. | Keypoints, box, confidence, track ID. Missing poses produce missing observations. |
| `spatial_features/add_motion` | Coordinates and previous raw row. | Exactly 20 named values; absent features are NaN. |
| `TemporalBuffer.append` | Raw row plus causal history; fills model-only data, applies saved scaler. | No tensor before 60 rows; then `(1,60,20)`. Invalid infinite input raises an error. |
| `GRUInference.update` | Saved network predicts one scalar; computes onset and quietness separately. | Score and verification decision. Long gaps/reacquisition reset history. |
| `TransitionEvidence.update` | Current raw geometry and eligible prior observations. | Boolean support and rejection diagnostics. No support means no new suspicion. |
| `PostFallVerifier.update` | Probability, eligibility, raw motion, time. | NORMAL, FALL_SUSPECTED, or CONFIRMED_FALL; only entry into confirmed emits an event. |
| `CameraWorker._retain/_deliver` | One-time payload; retry retained failures. | Accepted event in shared context or a pending retry. |
| API and clients | JSON status and event snapshots. | UI updates; failures show offline/stale information rather than invented safety. |

## 2.3 A numbered example, not an actual prediction

1. A webcam frame arrives at a monotonic source time. It is not an epoch timestamp.
2. YOLO supplies shoulders, hips, knees, ankles, a bounding box, and a detection score for the selected person.
3. The extractor calculates body centers and raw differences from the previous observation.
4. The model buffer fills missing values causally and transforms the canonical feature order using the existing scaler.
5. After 60 rows, the saved GRU returns a score. Suppose, illustratively, it is 0.80.
6. The onset gate checks whether observed movement qualifies. If support is false, 0.80 still creates no candidate.
7. Once probability, support, and quietness coincide, the verifier starts its elapsed-time timer.
8. Three seconds of valid low-motion observations confirm the episode; a UUID is generated once.
9. The worker passes the payload to the caregiver adapter and repository. Notification acceptance changes the event to ALERT_SENT.
10. Both clients fetch the same event ID. The caregiver acknowledges it; mock response actions are separate. Later, explicit rearm clears inference history, not historical events.

The standalone preview `scripts/run_gru_pipeline.py` shares camera/inference code but does not share a separately running API repository. Running two processes does not automatically connect their Python objects.

# 3. Technology stack and justification

## 3.1 What is actually used

The versions below are declared in the inspected dependency files, not a guarantee that every machine has identical installed packages. Python execution in recent checks used the existing Python 3.12 virtual environment. The notebook records a separate Colab environment. Do not confuse the two.

| Technology | What it is; actual input/output and use | Engineering rationale and replacement consequence |
| --- | --- | --- |
| Python | Main programming language; frames and arrays become decisions and API records in `src/`. | Convenient ML ecosystem. Replacing it would require ports of models, numeric logic, and services. |
| OpenCV 5.0.0.93 | Image/video library; `VideoCapture` produces frames in `camera.py`; preview draws output. | Direct camera support. Another capture library would need identical timing and failure semantics. |
| Ultralytics 8.4.142 | Runs `yolov8n-pose.pt`; image to boxes/keypoints in `GRUCameraSource` and `PersonTracker`. | Pose supplies interpretable body geometry. An image-only model would change the feature contract. |
| NumPy 2.5.3 | Numeric arrays, differences, finite checks, tensor conversion. | Efficient array computation; ordinary Python lists would complicate model integration. |
| Pandas 3.0.5 | Labeled tables; CSV handling, interpolation, median calculations, ordered feature frames. | Feature names reduce accidental column swaps. Removal needs equivalent named-data checks. |
| scikit-learn 1.6.1 | Saved `StandardScaler`; split/evaluation utilities in artifact validation and notebook. | Standard, inspectable scaling. Refitting a different scaler would invalidate model compatibility. |
| joblib 1.6.0 | Loads `scaler.pkl` and `train_medians.pkl`. | Preserves fitted Python objects. Load only trusted artifacts; pickle-style formats are not safe untrusted inputs. |
| Keras 3.13.2 | Loads the `.keras` GRU with `compile=False` in `load_gru()`. | Reuses trained architecture/weights. Replacing it needs numerical parity checks. |
| PyTorch 2.14.0 | YOLO runtime and default backend for local Keras inference. | Existing installed compute runtime; TensorFlow is not required by the current local loader. |
| TensorFlow/Keras | Training and historical evaluation imports in notebook cells 7-10. | This describes training, not the local requirements file. Do not claim the live API imports TensorFlow. |
| FastAPI 0.141.1 | HTTP application in `src/api/app.py`; requests become validated service calls and JSON. | Typed API composition and generated docs. Flask is a possible alternative, not a documented rejected choice. |
| Pydantic | Request/response schema library used by `src/api/models.py`; JSON to typed validated fields. | Stops malformed requests early. Its version is not explicitly pinned separately in requirements. |
| Uvicorn 0.53.0 | ASGI server that hosts `src.api.app:app`. | Runs FastAPI and lifecycle hooks; it is not the detection algorithm. |
| HTML/CSS/JavaScript | Browser structure, styling, fetch/polling, event buttons in `src/api/`. | No separate front-end framework is necessary for this local dashboard. |
| Flutter / Dart | Widget-based client in `mobile/lib`; JSON/state becomes responsive screens. | One UI codebase can target multiple platforms; actual platform validation must still be demonstrated. |
| Provider, HTTP, secure storage | `provider ^6.1.2`, `http ^1.2.2`, `flutter_secure_storage ^9.2.4` in `pubspec.yaml`. | Separate state, transport, and local identity persistence; none adds backend authorization. |
| Pytest 9.1.1 / flutter_test | Execute Python and Flutter regression checks. | Repeatable behavior checks; neither automatically measures real-world accuracy. |
| Git / GitHub | Local version history and supplied remote project address. | Supports collaboration. The inspected working tree can differ from the remote. |

## 3.2 Other dependencies and terminology

Matplotlib is used by notebook evaluation plots; it does not drive live detection. `h5py` supports the saved-model ecosystem. `httpx` supports FastAPI test clients. `pytest.ini` selects `tests/` and adds `tests/core` to Python's import path. Some requirement entries are transitive runtime dependencies; listing them is not evidence that application code calls them directly.

**HTTP** is the request/response protocol. **REST-style API** means resources such as falls are exposed by URLs and methods such as GET and POST. **JSON** is a structured text format for exchanging objects and arrays. The clients do not import the Python detector; they call the backend over HTTP.

The project uses a GRU because its saved model was trained on sequences of numeric pose features. An LSTM, temporal convolution, or transformer is a plausible alternative, but superiority was not established here. Replacing architecture solely for a viva answer would be unjustified. These comparisons are engineering rationale, not a historical account of team decisions.

# 4. Computer vision fundamentals

## 4.1 Images, detections, and skeletons

Computer vision extracts useful information from images. An image is a rectangular grid of pixels. In the observed 640 x 480 webcam stream, x increases rightward and y increases downward. A downward hip movement therefore normally has positive y displacement. Pixel coordinates are not meters; moving the camera changes apparent body size.

**Object detection** locates a person with a rectangle called a bounding box: `(x1,y1,x2,y2)`. Width is `x2-x1`; height is `y2-y1`. A detection confidence is the model's score for that detection, not fall probability. **Pose estimation** locates body landmarks called keypoints. A drawn skeleton connects selected landmarks; drawing a skeleton does not itself infer a fall.

```text
Image origin (0,0) ------------------------> x
        |       left shoulder   right shoulder
        |              \       /
        |             shoulder center
        |                  |
        |               hip center
        |              /          \
        |          left knee    right knee
        |          left ankle   right ankle
        v y
```

The extractor averages COCO keypoint pairs 5/6 for shoulders, 11/12 for hips, 13/14 for knees, and 15/16 for ankles. It uses 17-point pose output but only these paired landmarks for the canonical centers. `person_confidence` comes from the bounding-box score, not an average of keypoint confidences.

## 4.2 What the camera code actually enables

`GRUCameraSource.open()` treats a decimal string such as `"0"` as a camera index. A nondecimal string is a video path. Camera observations use monotonic wall elapsed time; files use frame index divided by source FPS. Invalid video FPS is rejected. `read()` distinguishes camera read failure from video end-of-file and releases capture in `close()`.

Default `selection="first"` takes the first YOLO pose and assigns ID 0. It does not recognize a person's identity. Optional `selection="tracked"` uses `PersonTracker`, persistent Ultralytics tracking with `bytetrack.yaml`, and separate per-ID buffers. A missing tracking ID is skipped. Tracker swaps or ID reuse are not solved identity verification.

## 4.3 Visibility is part of the measurement

**Occlusion** means a body part is hidden. **Clipping** means it lies outside the image. A finite estimated hip coordinate is not proof that the hip is visible. The current first-person extractor uses `.keypoints.xy` and does not filter individual points by their confidence; `spatial_features()` deliberately retains coordinates, including zeros, for notebook parity. Tracked points can include confidence columns, but spatial extraction still uses x/y only.

Poor lighting, bedding, camera angle, a partly visible torso, or a box spanning almost the whole image can produce noisy centers and box sizes. That may destabilize the baseline or imitate movement. A 25% displacement normalized by an inflated box height is harder to achieve. Do not "fix" such observations by inventing coordinates.

Frame rate matters twice: 60 samples cover more real time at low FPS, and raw displacement per frame grows when fewer samples capture the same motion. At 30 FPS, 60 frames are roughly two seconds; at 4 FPS, roughly fifteen seconds. A camera's advertised FPS is not the actual processed-observation rate.

Sources: `camera.py`, `preprocessing.py`, `tracker.py`; E10. Current field-test advice is to keep the full body and the landing area visible throughout the movement, not just while standing.

# 5. Feature extraction: our 20 features

## 5.1 The exact ordered contract

The order below is `FEATURE_NAMES` in `src/core/fall_detection/model_schema.py`. The CSV's physical column order is different and includes metadata. Only this ordered projection is the model input. Indices here are one-based; Python arrays use zero-based indices.

Let S, H, K, and A mean shoulder, hip, knee, and ankle centers. Each center is the arithmetic mean of its left/right points. Let `dX = Hx(t)-Hx(t-1)` and `dY = Hy(t)-Hy(t-1)`. Computation is in `preprocessing.py`, not the separate legacy feature module.

| # | Exact feature name | Verified formula | Units / calculator |
| --- | --- | --- | --- |
| 1 | shoulder_center_x | `(kp[5,x]+kp[6,x])/2` | pixels; `spatial_features` |
| 2 | shoulder_center_y | `(kp[5,y]+kp[6,y])/2` | pixels; `spatial_features` |
| 3 | hip_center_x | `(kp[11,x]+kp[12,x])/2` | pixels; `spatial_features` |
| 4 | hip_center_y | `(kp[11,y]+kp[12,y])/2` | pixels; `spatial_features` |
| 5 | knee_center_x | `(kp[13,x]+kp[14,x])/2` | pixels; `spatial_features` |
| 6 | knee_center_y | `(kp[13,y]+kp[14,y])/2` | pixels; `spatial_features` |
| 7 | ankle_center_x | `(kp[15,x]+kp[16,x])/2` | pixels; `spatial_features` |
| 8 | ankle_center_y | `(kp[15,y]+kp[16,y])/2` | pixels; `spatial_features` |
| 9 | torso_angle | `degrees(atan2(abs(Sx-Hx),abs(Sy-Hy)))` | degrees, unsigned; `spatial_features` |
| 10 | bbox_width | `x2-x1` | pixels; `spatial_features` |
| 11 | bbox_height | `y2-y1` | pixels; `spatial_features` |
| 12 | aspect_ratio | `bbox_width/bbox_height`, if height > 0 | dimensionless; `spatial_features` |
| 13 | person_confidence | selected box confidence | score; `spatial_features` |
| 14 | hip_vertical_velocity | `dY` | pixels per observed frame; `add_motion` |
| 15 | hip_vertical_acceleration | current vertical difference minus previous vertical difference | pixels per frame squared by naming convention; `add_motion` |
| 16 | hip_horizontal_velocity | `dX` | pixels per observed frame; `add_motion` |
| 17 | body_center_movement | `sqrt(dX*dX + dY*dY)` | pixels per observed frame; `add_motion` |
| 18 | torso_angle_change | current torso angle minus previous angle | degrees per observed frame; `add_motion` |
| 19 | aspect_ratio_change | current ratio minus previous ratio | ratio change per observed frame; `add_motion` |
| 20 | person_detected | 1 when a nonempty keypoint array is supplied; otherwise 0 | binary raw flag; `spatial_features` |

The names "velocity" and "acceleration" must be explained carefully: this training-compatible code does **not divide by elapsed seconds**. They are discrete differences. Do not describe them as meters/second or pixels/second. The legacy `features.py` uses a different temporal formulation and is not interchangeable with GRU input.

## 5.2 Meaning and missing-data behavior

| Feature group | Why it may help | Missing/invalid behavior |
| --- | --- | --- |
| Shoulder and hip centers, 1-4 | Describe torso location; their displacement and relative direction help describe descent and orientation. | No pose: NaN. Finite low-confidence/zero coordinates are not automatically rejected. |
| Knee and ankle centers, 5-8 | Describe lower-body layout and changes associated with posture. | No pose: NaN. Occluded estimates may still be finite, so validity remains a concern. |
| Torso angle, 9 | A more horizontal shoulder-to-hip direction has a larger unsigned angle. | Missing centers propagate NaN. This is not an absolute lying classifier. |
| Box size and ratio, 10-12 | Compactness and width/height changes describe silhouette geometry. | Missing box: NaN. Nonpositive height makes the ratio NaN. |
| Confidence, 13 | Records detector confidence, allowing the model to see detection quality indirectly. | Missing box: NaN. It does not replace individual joint-quality checks. |
| Differences, 14-19 | Describe direction, displacement, change of displacement, and changing shape. | First velocity is NaN; first two accelerations are unavailable. Missing raw rows do not bridge motion. |
| Detection flag, 20 | Explicitly tells the model a readable frame lacked a pose. | Remains 0/1 before scaling; it is not interpolated. |

**Illustration:** if hip y changes from 200 to 212 to 215, vertical differences are 12 and 3. The second difference is `3-12=-9`. This indicates reduced downward displacement per observation; it is not a measured physical deceleration without a time scale.

## 5.3 Raw values versus normalization

Standardization changes numeric scale for the neural network using saved training mean and standard deviation. It does not make camera pixels into real-world distances. The transition gate separately divides selected displacements by a prior/baseline box height. These are two different operations. The verifier uses raw differences, so never pass scaled columns directly to its motion limits.

Source checks: `test_gru_preprocessing.py` compares notebook extraction, feature order, missing values, and saved artifacts. `test_fall_features.py` primarily addresses the separate legacy feature path.

# 6. Data preprocessing and sequence construction

## 6.1 Dataset provenance and what is actually present

Notebook cell 2 calls `kagglehub.dataset_download("sumanpunshi/ur-fall-detection-dataset/versions/1")`. Cell 4 recursively reads PNG image sequences under `UR_data/Fall` and `UR_data/ADL`. It labels all rows from a fall sequence 1 and all rows from an ADL sequence 0. ADL means activities of daily living. These are **sequence-level labels**, not verified frame-by-frame fall-onset timestamps.

Locally, `colab_reference/UR_features_all.csv` contains 11,936 rows and 24 columns: 20 features plus dataset, sequence ID, frame number, and label. It contains 70 sequence IDs: 30 fall and 40 ADL; 2,995 fall-labeled rows and 8,941 ADL-labeled rows. The original PNG sequences were not found in the inspected project dataset/reference locations. The old Colab/Google Drive paths are provenance, not usable Windows paths. Availability outside the project remains Needs confirmation.

## 6.2 Splitting before window construction

Notebook cell 6 removes sequences whose person detection rate is below 0.70. That leaves 65: 30 fall and 35 ADL. Class-wise sequence splitting uses random state 42, then shuffles sequence lists with seed 42. Source sequences, not overlapping windows, are assigned to splits. This reduces leakage of near-duplicate windows across splits. It does not establish subject-independent evaluation, because subject IDs were not verified.

| Split | Source sequences | Saved X shape | Window labels: ADL / fall |
| --- | --- | --- | --- |
| Train | 45: 24 ADL, 21 fall | `(341,60,20)` | 268 / 73 |
| Validation | 9: 5 ADL, 4 fall | `(64,60,20)` | 50 / 14 |
| Test | 11: 6 ADL, 5 fall | `(69,60,20)` | 59 / 10 |

Each X array is float32. Each y array has one label per window. Window counts are not person counts or independent incidents. Offline stride is 15 frames, so adjacent 60-frame windows overlap strongly.

## 6.3 Offline versus online filling

Offline preprocessing interpolates each full source sequence and can use future observations within that sequence. Remaining missing values use training-only medians. The fitted `StandardScaler` centers and scales all 20 columns, including the detection flag. Its inspected fitted sample count is 7,386 training rows.

The original median pickle was unavailable. `models/fall_detection/train_medians.pkl` was reconstructed from notebook cell 6 and the CSV; `reconstruction.json` records its origin, source hashes, splits, and exact array reconstruction errors of 0.0. Do not describe this file as an original downloaded training artifact.

Live filling is causal: `TemporalBuffer.append()` fills each row once using only previous information. Missing spatial/confidence values use the most recent finite value or saved median; missing motion uses the saved median, not an old impact. No later observation revises an already emitted model row. The detection flag stays raw 0/1 until scaling. Raw rows remain separate for verification.

## 6.4 Sequence construction and resets

The buffer retains the latest 60 rows in time order. At 59 rows, no prediction occurs; at 60, it creates `(1,60,20)` where 1 is batch size. Subsequent predictions slide by one live observation, unlike offline stride 15. After an observation gap greater than 0.5 seconds or reacquisition following a missing pose, history resets. A new track begins with its own buffer. Stale nonconfirmed tracks expire after ten seconds.

The trained input has no explicit elapsed-time feature. Thus slower live sampling changes the real duration of a window and the raw displacement distribution. This is a domain-shift risk even when shapes and ordering match. The dataset is small and sequence-labeled; camera position, body size, clothing, bedding, and pose-estimator behavior may differ from training.

Source: `ModelPreprocessor`, `TemporalBuffer`, `GRUInference.update/expire_absent`, notebook cell 6, `reconstruct_training_data()` and `validate()` in `scripts/validate_gru_artifacts.py`.

# 7. GRU model: training and inference

## 7.1 Learn the idea before the layer names

A neural network learns numeric relationships by adjusting weights to reduce prediction error. A single-frame classifier sees one instant. A recurrent neural network carries an internal summary forward as it reads a sequence, so the order of observations matters. A GRU, or gated recurrent unit, controls what information it keeps and what it updates.

The **update gate** can be imagined as deciding how much old memory to retain. The **reset gate** controls how strongly previous memory contributes to a proposed new state. These are learned mathematical operations, not the project's camera-rearm button. A sigmoid gate produces a value between zero and one; the GRU also uses tanh to construct candidate state values.

Illustration only: standing at t1, descending at t2, and low at t3 is different from low at t1, rising at t2, and standing at t3. The set of poses can look similar while the order is reversed. The GRU reads sequence order; it does not receive the words "standing" or "lying" as ground-truth live labels.

## 7.2 Saved architecture, verified from config.json

The `.keras` archive contains model configuration and weights. Its metadata records Keras 3.13.2 and save time `2026-09-13@18:54:17`. This is artifact metadata, not a verified experiment audit trail.

| Layer | Output idea | Role |
| --- | --- | --- |
| Input `(None,60,20)` | Batch of 60-step sequences | None allows variable batch size. |
| GRU 64, return_sequences=True | 64 values at each of 60 steps | First temporal representation. |
| Dropout 0.30 | Same shape | Training regularization; inactive in prediction. |
| GRU 32, return_sequences=False | One 32-value summary | Summarizes the window; stateful=False. |
| Dropout 0.30 | 32-value vector | Training regularization. |
| Dense 32, ReLU | 32-value vector | Learns combinations of sequence representation. |
| BatchNormalization | 32-value vector | Uses learned/stored normalization behavior at inference. |
| Dropout 0.20 | Same vector | Additional training regularization. |
| Dense 1, sigmoid | One score | Binary fall-window score in [0,1]. |

`stateful=False` means this network does not persist hidden state across separate `predict()` calls. Temporal continuity between predictions comes from overlapping buffered input windows. Both GRUs use tanh activation, sigmoid recurrent activation, and `reset_after=True` in the saved configuration.

## 7.3 Training facts and evidence level

Notebook cell 7 uses TensorFlow/Keras, Adam learning rate 0.001, binary cross-entropy loss, and accuracy/precision/recall metrics. It requests up to 50 epochs with batch size 16 and balanced class weights calculated from training labels. An epoch is one training pass over the training samples; it is not one frame.

Callbacks monitor validation loss: EarlyStopping patience 10 with best-weight restoration; ReduceLROnPlateau factor 0.5, patience 4, minimum learning rate 0.000001; and ModelCheckpoint saving the best model. Stored output reports stopping at epoch 23 and restoring epoch 13. Training was not repeated during this documentation task.

Binary cross-entropy penalizes confident wrong binary predictions. Adam is an optimizer that adjusts weights using gradients. Dropout and validation-based stopping aim to reduce overfitting, where the network memorizes training patterns but performs poorly on new conditions. They do not prove generalization.

## 7.4 Current inference and threshold

`load_gru()` uses `os.environ.setdefault("KERAS_BACKEND", "torch")` and loads the artifact once with `compile=False`. An explicitly configured alternative Keras backend is respected. YOLO also uses PyTorch. The local inference path therefore does not require the original notebook's TensorFlow runtime.

`GRUInference.__init__()` validates `(None,60,20)` input, `(None,1)` output, and threshold exactly 0.30. `selected_threshold.txt` contains `0.3`. Notebook cell 9 selected 0.30 using validation metrics; it was not selected on the final test set in that code. A score above 0.30 only satisfies one live admission condition. Calibration as a literal real-world probability was not established.

**Viva trap:** "99.8% score means a fall definitely occurred." Correct response: "It is the saved model's score for a feature window. Live onset evidence and verification must also pass, and the model can be wrong."

# 8. Movement transition and fall candidate gating

## 8.1 Why another gate follows the model

The training labels attach to source sequences. A window from a fall-labeled source can include standing or lying before/after the transition. A high score on a static starting posture therefore does not establish a newly occurring fall. `TransitionEvidence` adds engineering evidence of observed change; `GRUInference` combines it with model score and quietness.

There are two onset alternatives: the original geometry route and an additional baseline/temporal route. Their support is combined with OR. Candidate admission then uses AND: model probability at least 0.30, combined support, and quiet raw motion. Neither route directly proves injury or diagnoses an absolute lying posture.

## 8.2 Geometry and temporal thresholds

All onset values in this table are in `transition.py`, class `TransitionEvidence`; they are engineering defaults, not learned or clinically calibrated thresholds.

| Condition | Actual value and interpretation |
| --- | --- |
| Geometry history | Prior observations no older than 1.0 second, maximum deque length 120. Current row is not prior history. |
| Geometry route 1 | Hip displacement / prior box height >= 0.25 AND angle change >=20 degrees OR aspect change >=0.25 within that paired condition. |
| Geometry route 2 | Signed downward hip displacement / prior box height >=0.40. |
| Valid geometry | Model ready, person_detected=1, finite hip coordinates/height/angle/ratio, box height >0. |
| Baseline span | At least 3 observations spanning 0.5 seconds after model readiness. |
| Baseline stability | Hip/shoulder distance noise <=0.015 of median box height; height-shrink and torso-shortening noise <=0.02; angle noise <=3 degrees; aspect noise <=0.03. |
| Baseline center | Median of each geometry variable; noise is maximum absolute derived change across the baseline rows. |
| Episode start | Maximum hip/shoulder distance from baseline reaches 0.025 of baseline height. |
| Episode duration | Qualifying movement must fit within 1.0 second from episode start. |
| Downward movement step | Hip AND shoulder signed descent rate >=0.02 baseline-heights per second. This gate uses time; model raw differences do not. |
| Persistent movement | At least 2 measured downward steps, with moving-observation span >=0.1 second. This is the latest sparse-cadence fix. |
| Motion coherence | Net hip and shoulder distances each >=0.75 of accumulated path; largest combined step <=0.65 of combined accumulated path. |
| Endpoint descent | Hip down >=0.06, shoulder down >=0.10, and height shrink >=0.08 of baseline height. |
| Endpoint configuration | Torso shortening >=0.06 OR angle change >=12 degrees AND aspect change >=0.12. |
| Noise-aware endpoint limits | Each floor above is raised to `max(floor,4*baseline_noise)` for that quantity. |
| Pending evidence | Retained up to 1.0 second; expiration is fixed and stillness/high probability does not renew it. Recovery of endpoint clears it. |

Route 1 is precisely `(distance>=.25 and (angle>=20 or aspect>=.25))`; avoid an ambiguous verbal AND/OR interpretation. Distances and angle/aspect differences are evaluated against the same prior row, not unrelated maxima.

## 8.3 The two-step correction

Previously, temporal persistence required three moving steps. At observed 0.2-0.3-second intervals, a coherent descent could finish in two steps and then remain still. The gate rejected it forever as insufficient movement until evidence expired. Current code requires two steps, which already use three poses, while keeping the elapsed span, coherence, endpoint, quietness, and verification checks.

`test_sparse_descent.py` reproduces this at intervals 0.20, 0.25, and 0.30 seconds. It also checks ordinary activities, interruption, single jumps, repetition, and two distinct events after explicit reset. These are synthetic regressions, not a recreation of the user's unrecorded physical trial.

## 8.4 Quietness and why support can be false

`GRUInference.update()` computes quietness from the five raw-motion limits listed in Chapter 9. It passes `candidate_allowed=supported and quiet`. Once the state is not NORMAL, it consumes/reset onset evidence. An old CONFIRMED_FALL can consequently coexist with empty onset history and `collecting_baseline`: the latch is waiting for rearm, not detecting another fall.

| Diagnostic reason | Plain-English interpretation / response |
| --- | --- |
| model_not_ready | No full sequence yet; wait for genuine observations, not just elapsed time. |
| person_not_detected / invalid_geometry | Current raw evidence is missing or unusable. Improve visibility; never count imputed motion as observed stillness. |
| no_eligible_previous_observation | No eligible earlier pose in the geometry history; can follow reset or first readiness. |
| route_thresholds_not_met | Neither original geometry test passed. The temporal route may still independently pass. |
| collecting_baseline | Not enough stable-history span/samples yet. |
| baseline_unstable | Observed geometry varies too much to arm the temporal route. Framing or pose noise may be responsible. |
| awaiting_movement | Baseline is available, but meaningful movement has not started. |
| insufficient_persistent_motion | Too few measured descent steps or insufficient elapsed movement span. |
| incoherent_motion / endpoint_not_changed | Motion path is inconsistent or the required lower/changed configuration is absent. |
| episode_expired / pending_expired | Qualifying evidence was not completed or used within its bounded time. |
| invalid_temporal_geometry / degenerate_torso | Temporal route lacks usable shoulders/hips or torso length. Geometry route remains separate. |

Missing observations, reacquisition, and >0.5-second gaps reset history through `GRUInference`; missing shoulders also reset the temporal subroute. The gate is not validated for all real-world falls. Slow motion can expire, fast motion may have too few observable samples, and a deliberate rapid descent may qualify. Do not promise that an alert distinguishes accident from intention.

# 9. Post-fall verification and event creation

## 9.1 Three states and one timer

`PostFallVerifier` in `src/core/fall_verification/post_fall.py` owns a `_Track` per ID. Its job starts after live admission, although direct standalone calls default `candidate_allowed=True` for the score-replay contract. Calling the verifier alone is not equivalent to the full protected live pipeline.

```mermaid
stateDiagram-v2
 [*] --> NORMAL
 NORMAL --> FALL_SUSPECTED: score >= 0.30 and candidate_allowed
 FALL_SUSPECTED --> NORMAL: movement, missing data, prediction unavailable, or gap
 FALL_SUSPECTED --> CONFIRMED_FALL: 3 seconds valid inactivity
 CONFIRMED_FALL --> CONFIRMED_FALL: awaiting_reset; no new event
 CONFIRMED_FALL --> NORMAL: explicit reset; fresh model warmup
```

| `PostFallConfig` field | Default | Meaning |
| --- | --- | --- |
| inactivity_seconds | 3.0 seconds | Minimum elapsed valid inactivity after suspicion. |
| max_observation_gap_seconds | 0.5 seconds | Larger gaps cancel an unconfirmed episode. |
| body_movement_threshold | 15.0 pixels/frame | Maximum raw hip-center movement magnitude. |
| hip_vertical_velocity_threshold | 10.0 pixels/frame | Maximum absolute vertical raw difference. |
| hip_horizontal_velocity_threshold | 10.0 pixels/frame | Maximum absolute horizontal raw difference. |
| torso_angle_change_threshold | 10.0 degrees/frame | Maximum absolute change of unsigned torso angle. |
| aspect_ratio_change_threshold | 0.2 per frame | Maximum absolute box-ratio change. |

## 9.2 Conditions and payload

The verifier requires person_detected=1 and all five motion values finite. Movement above any limit cancels suspicion. An unavailable probability or a gap cancels unconfirmed verification. A lower finite probability during suspicion does not by itself cancel it: confirmation after admission depends on observed motion. Consequently, the event's stored probability can be lower than 0.30 on the final confirmation frame.

Confirmation creates a UUID and an event payload containing `type="confirmed_fall"`, `event_id`, `track_id`, source `timestamp`, `suspected_at`, and current `fall_probability`. The adapter maps this to a `FallEvent`, including immutable detection details and UTC `created_at` receipt time. Source time is not Unix epoch time.

After confirmation, the state remains CONFIRMED_FALL even if the person disappears. Later updates return `reason="awaiting_reset"`, `event=None`, and the previous event ID. `event_created` in status is a one-observation flag, not "there are no events" when false. Polling can miss its brief true value.

## 9.3 Delivery, acknowledgment, and reset

`CameraWorker._retain()` preserves only non-null confirmed payloads. `_deliver()` forwards a deep copy to the shared context; successful delivery moves the ID to `_delivered`, while failure keeps a pending payload for retry. The default retry interval is one second. The repository deduplicates by ID, and the mock notifier also deduplicates. These queues are in memory, not durable across crashes.

Caregiver acknowledgment changes repository status from ALERT_SENT to ACKNOWLEDGED. It does not call the verifier's reset. `request_reset()` separately requires a running worker, existing latched episodes, no pending deliveries, and acknowledgment of all relevant camera events. The worker applies reset on its own thread; `GRUInference.reset()` clears that track's buffer, timestamps, transition evidence, and verifier state. Historical repository records remain.

**Important distinction:** deduplication prevents repeated processing of the same event ID. Latching prevents repeated creation of new event IDs from the same ongoing episode. Both are necessary.

# 10. FastAPI backend

## 10.1 Entry point, ownership, and validation

The entry point is `src/api/app.py`, exported as `app`; `create_app()` constructs it. Uvicorn hosts the ASGI application. A lifespan context starts `CameraWorker` and calls its stop method on shutdown. The worker owns camera/model processing in a thread, keeping slow inference outside request handlers. Short locks protect shared status and services.

Factory-created applications default to camera-disabled behavior for tests. The exported application explicitly uses `CameraConfig.from_env()`. Only one process should own the camera and repository. Multiple Uvicorn workers would create separate in-memory event stores and may compete for the same camera.

`src/api/models.py` contains Pydantic transport models. Caregiver and hospital domain models perform lifecycle checks. Identifiers are trimmed, nonempty, and at most 160 characters; request models forbid extra fields. Invalid request bodies normally produce 422; absent resources produce 404; conflicting transitions produce 409; unexpected errors return a sanitized 500 message while logging the exception.

## 10.2 Actual endpoint catalog

All application routes below are defined in `src/api/app.py`. `{id}` abbreviates its `{event_id}` path parameter. Examples are illustrative, not evidence of real dispatch.

| Method and path | Purpose / handler | Body | Response |
| --- | --- | --- | --- |
| GET `/` | Browser page; `dashboard` | None | `dashboard.html` |
| GET `/api/health` | Capabilities; `health` | None | status, demo_enabled, mock hospital/location disclosure |
| GET `/api/system/status` | Worker snapshot; `system_status` | None | `SystemStatus` |
| POST `/api/system/camera/reset` | Explicit rearm; `reset_camera_episode` | None | 202 `SystemStatus`; 409 when disallowed |
| GET `/api/falls` | Historical and current events; `falls` | None | Array of `FallView` |
| GET `/api/falls/{id}` | Single event; `fall` | None | `FallView` |
| POST `/api/falls/{id}/acknowledge` | Caregiver review; `acknowledge` | caregiver_id | `FallView` |
| GET `/api/falls/{id}/hospitals` | Explicit mock lookup; `hospitals` | None | `EmergencyResponse` |
| POST `/api/falls/{id}/hospital` | Select offered hospital; `select` | caregiver_id, hospital_id | `EmergencyResponse` |
| POST `/api/falls/{id}/emergency-response` | Record mock request; `record` | None | `RecordedView`: mock, message, response |
| POST `/api/demo/fall` | Inject clearly simulated event; `demo` | None | 201 `FallView`; 404 when disabled |
| GET `/docs`, `/redoc`, `/openapi.json` | FastAPI-generated API documentation/schema | None | Documentation or schema |
| GET `/static/...` | Mounted static assets | None | CSS/JavaScript files |

The hospital GET performs a state-changing lookup after acknowledgment. That is a prototype REST-design caveat: do not poll it as if it were a harmless status read. The current clients invoke it explicitly.

## 10.3 Request and response examples

Acknowledgment request body:

```json
{"caregiver_id": "caregiver-001"}
```

Hospital selection request body, using an actually offered ID:

```json
{"caregiver_id": "caregiver-001", "hospital_id": "MOCK-H001"}
```

Illustrative `FallView` shape, not a recorded incident:

```json
{
  "event_id": "example-event-id",
  "person_id": "0",
  "timestamp": 123.4,
  "detection_probability": 0.8,
  "status": "ALERT_SENT",
  "created_at": "2026-10-12T10:00:00Z",
  "acknowledged_at": null,
  "acknowledged_by": null,
  "simulated": false,
  "emergency_response": null
}
```

`SystemStatus` includes camera_enabled, camera_status, ai_status, message, frames_processed, last_frame_at, pending_events, latched_events, reset_requested, and diagnostics. Worker states are disabled, starting, running, unavailable, stopped, or error. Diagnostics can include buffer count, readiness, score, threshold, state, reason, transition details, inference/observation timing, and event_created. In tracked mode this is the last processed track's diagnostic, not an aggregate of every person.

## 10.4 Configuration, CORS, and security

| Setting | Default / effect |
| --- | --- |
| FALL_CAMERA_ENABLED | `0`; set `1` to start camera ownership. |
| FALL_CAMERA_SOURCE | `0`; camera index or video path. |
| FALL_CAMERA_SELECTION | `first`; `tracked` is optional. |
| FALL_CAMERA_DEVICE | Unset; selects CUDA 0 if available, otherwise CPU. |
| FALL_DEMO_ENABLED | `1`; set `0` for camera-only validation. |
| KERAS_BACKEND | Set to torch by default only when not already configured. |
| Uvicorn port | Command-line choice; this handbook uses 8001. Older examples use 8000. |

CORS middleware allows HTTP origins matching localhost or 127.0.0.1 with optional numeric ports, methods GET/POST, and Content-Type headers. Thus a browser on port 53201 can read localhost:8001. It does not grant user authentication and does not automatically allow arbitrary LAN-origin browser sites.

All current endpoints are unauthenticated. Demo sign-in does not secure them. There is no authorization, durable database, TLS configuration, or production audit system in this implementation. Keep the demonstration local; production deployment would require separate security engineering.

# 11. Web caregiver dashboard

## 11.1 Three files, three responsibilities

`src/api/templates/dashboard.html` defines the page structure: camera/monitoring summary, observations, diagnostics, caregiver identity input, demo control, event cards, and response workflow. `src/api/static/css/style.css` provides the responsive teal design and status colors. `src/api/static/js/app.js` fetches JSON, renders values, and invokes actions. Despite the templates directory name, the route serves this HTML with `FileResponse`; it is not dynamically rendered by a Jinja template engine.

`api()` wraps fetch and uses an eight-second abort timeout. `refresh()` reads health and events, compares a JSON snapshot, and calls `render(events)` when data changes. `refreshCamera()` separately reads system status. `poll()` runs both refreshes and schedules another cycle two seconds after completion. It is polling, not a WebSocket or server push.

## 11.2 Event cards versus monitoring status

`render()` counts events whose status is not ACKNOWLEDGED. It displays history as well as active events, with simulated labels preserved. Acknowledgment, hospital lookup/selection, and response recording call existing routes; UI buttons do not edit detector state directly. No external hospital call is made.

`refreshCamera()` considers camera observations live only when the worker is running, a last-frame timestamp exists, and its age is not more than ten seconds. A confirmed verifier with `reason="awaiting_reset"` displays **Previous fall confirmed - awaiting camera rearm** (the app uses an em dash). That wording prevents an old latch from being mistaken for a new frame-level detection. Current GRU score and historical event probability remain separate values.

## 11.3 Failure behavior and demonstration meaning

If an API call fails, the page reports connection problems and can retain historical information as stale. A disconnected camera is not shown as a guaranteed safe person. The dashboard does not stream camera images. Browser screenshots of a red card prove UI state, not that a real fall passed the entire pipeline.

The earlier Chrome check exercised simulated injection, acknowledgment, selection, recording, reload, and responsive layout with no JavaScript errors. It established the mock application workflow. Fresh real-camera alert display after the latest onset correction remains Not verified.

Sources: `app.js`: `api`, `perform`, `render`, `refresh`, `refreshCamera`, `poll`; `tests/api/test_application.py`; `scripts/check_dashboard_browser.py`; E9.

# 12. Flutter caregiver application

## 12.1 Dart and widgets in beginner terms

Dart is the language used by Flutter. A class groups data and methods. A widget describes part of the screen. A StatelessWidget derives its appearance from current inputs; a StatefulWidget has a state object for values that change. `build()` describes the UI, rather than manually painting pixels. `Future` represents an asynchronous result, such as an HTTP response; `await` waits for that result without treating it as an immediate value.

`main.dart` initializes Flutter and starts `ElderCareApp` with `AuthProvider(SecureSessionStore())`. The app shows a splash screen during restoration, then login or `CareShell`. The theme supports light and dark appearance. The caregiver app does not load the GRU or camera model; inference stays in Python.

## 12.2 Layer-by-layer implementation

| Layer / key file | Responsibility | Caller and output |
| --- | --- | --- |
| `models/contracts.dart` | Parses Health, MonitoringStatus, FallEvent, Hospital, EmergencyRequest, and Caregiver values. | Repository converts JSON to typed objects for providers/screens. |
| `services/api_service.dart` | Validates base URL, performs GET/POST, JSON encoding/decoding, eight-second timeout, friendly errors. | Called by `CareRepository`; returns parsed JSON or `ApiException`. |
| `services/authentication_service.dart` | `SessionStore` abstraction and `SecureSessionStore`. | AuthProvider saves/restores local identity, URL, and theme. |
| `repositories/care_repository.dart` | Maps monitoring, events, acknowledgment, hospitals, selection, record, demo, and rearm to actual API paths. | Providers/actions call these methods, not raw URLs scattered through widgets. |
| `providers/auth_provider.dart` | Demo identity, restore/login/logout, dark preference. | App decides which screen to display. |
| `providers/care_providers.dart` | MonitoringProvider, AlertProvider, EmergencyProvider, and CareSession. | Polling snapshots notify listeners; action state avoids duplicate concurrent submissions. |
| `navigation/care_shell.dart` | Owns session, five-tab navigation, refresh, lifecycle pause/resume, active-alert banner. | Hosts screens and opens event routes. |
| `widgets/care_widgets.dart` | Shared cards, status chips, facts, monitoring hero, confirmation UI, progress display. | Presentation only; no model inference. |

Provider is a way to make shared state available to widgets. `ChangeNotifier` announces changes so listening widgets rebuild. The repository separates application intentions such as acknowledge from transport details such as POST path construction. This is an engineering separation of responsibilities, not a different backend API.

## 12.3 Screens and real behavior

Home and Monitoring are in `dashboard_screens.dart`. Home displays caregiver greeting, honest monitoring status, recent alerts, and an Open Monitoring action. Monitoring displays camera/AI state, current probability, readiness/technical details, and explicit rearm. It does not display a fake camera feed or invented monitoring duration.

`event_screens.dart` contains AlertsScreen, EventCard, EmergencyScreen, and EventScreen. Event details preserve event ID, received time, score, acknowledgment, simulated status, and available verification information. Response stages use API-backed hospital selection and recording. An unsupported Mark as Safe action is disabled rather than mapped to an invented endpoint.

`profile_screen.dart` exposes local identity/settings, backend address, theme, foreground-notification explanation, About, demo simulation when enabled, and logout. `login_screen.dart` clearly labels demo sign-in, disables password entry, and explains that password recovery is unavailable.

The bottom labels are Home, Monitor, Alerts, Response, and Profile. Detail routes preserve existing navigation. The UI shows simulated events separately from AI-generated events. Its green/no-fall display is not a medical safety guarantee.

## 12.4 Polling, failures, and networking

`CareSession._load()` requests monitoring, events, and health concurrently using `Future.wait`. It applies the snapshot only when the combined requests succeed. Normal polling waits three seconds after completion; failures back off to 6, 12, then 24 seconds. Refreshes do not overlap. Polling pauses outside the foreground and resumes on return. `AlertProvider` deduplicates by event ID; active means not acknowledged.

`MonitoringStatus.stale` treats running-camera frames older than ten seconds, or an absent timestamp, as stale. Current probability comes from status diagnostics; event probability comes from `FallView`. The explicit previous-confirmation wording uses state plus `awaiting_reset`.

`API_BASE_URL` is read at compile/run time; default source value is `http://10.0.2.2:8000`. For this local Web demonstration pass `http://localhost:8001`. A previously saved login URL can override the default, so verify the server field. On an Android emulator, 10.0.2.2 addresses the host computer; use port 8001 if that is where Uvicorn runs. On a physical phone, localhost refers to the phone, not the laptop; use the laptop's Wi-Fi IPv4 address, bind appropriately, and check firewall access.

Android device installation, release APK behavior, and push delivery are **Not verified**. Do not imply that Flutter Web success establishes them. Existing tests use mock HTTP fixtures and widths 320, 412, and 800; the recorded Chrome checks additionally inspected browser layouts. Authentication remains a locally stored demo label, not authorization.

# 13. Caregiver and hospital emergency workflow

## 13.1 The two business lifecycles

```mermaid
flowchart LR
 A[CONFIRMED event] --> B[ALERT_SENT]
 B --> C[ACKNOWLEDGED]
 C --> D[HOSPITALS_AVAILABLE]
 D --> E[HOSPITAL_SELECTED]
 E --> F[RESPONSE_RECORDED: mock]
```

The event lifecycle is CONFIRMED -> ALERT_SENT -> ACKNOWLEDGED in `src/caregiver/models.py`. The response lifecycle is separate: ACKNOWLEDGED -> HOSPITALS_AVAILABLE -> HOSPITAL_SELECTED -> RESPONSE_RECORDED in `src/hospital/models.py`. Do not replace verifier states with these similarly named business states.

`CaregiverResponseService.handle_confirmed_fall()` creates or checks the event, then calls `send_alert()`. `MockCaregiverNotifier` stores a `CaregiverAlert` locally. `ALERT_SENT` therefore means acceptance by that mock, not successful delivery of SMS, WhatsApp, email, or push to a human device.

`acknowledge_event()` records caregiver ID and time. Repeating acknowledgment with the same identity is idempotent: it preserves the original result. A different caregiver attempting to re-acknowledge an already acknowledged event conflicts. **Idempotent** means repeating a request does not create another effect after its first accepted result.

## 13.2 Hospital selection and response recording

`EmergencyResponseService.start_response()` requires the stored event to be acknowledged and a valid Location. `ApplicationContext` supplies the explicit fictional location `(0,0)`, not GPS. `MockHospitalSearchService` returns three fictional catalog entries: Mock General Hospital, Mock City Hospital, and Mock Medical Center. It calculates Haversine distance from fictional coordinates and sorts them; no real nearby-hospital service is queried.

The caregiver must select a hospital from that response's offered list. `select_hospital()` rejects an unknown offered ID or conflicting reselection; the same hospital and caregiver can replay safely. `record_response()` requires selection and calls `MockEmergencyService.record_response()`, then updates the response record. Repeated completed recording returns the prior response.

## 13.3 Illustrative walk-through and failures

Suppose event `example-event-id` appears for person ID `0`. A caregiver reviews it and acknowledges as `caregiver-001`. The hospital lookup returns `MOCK-H001` through `MOCK-H003`. The caregiver selects `MOCK-H001` and records the request. The response says `mock=true` and RESPONSE_RECORDED. These illustrative values demonstrate contracts; they are not a real dispatch record.

Hospital actions before acknowledgment are rejected. A failed lookup remains retryable; a failed record does not pretend that a response succeeded. The UI refreshes after action errors because a timed-out request might have completed on the server. Storage is in memory, so durability after process death is absent even though same-process retries are implemented.

There is no ambulance location, route, ETA, hospital acceptance, emergency phone call, or dispatch confirmation. A screen should say unavailable for such features. The academic demo verifies state transitions and user decisions; a future real service would need authentication, agreements, reliable delivery, auditing, and operational responsibility.

# 14. Complete repository file structure

## 14.1 Relevant tree

This tree excludes virtual environments, downloaded SDKs, build products, caches, generated PDF preview images, and temporary experiments. Empty `__init__.py` package markers are omitted where they add no explanation. The full working tree includes historical/legacy modules; not every file runs in the live GRU path.

```text
elderly-fall-detection/
  README.md                 LIVE_PIPELINE.md
  requirements.txt          pytest.ini             .gitignore
  colab_reference/
    Fall_Detection_Dataset.ipynb
    UR_features_all.csv     scaler.pkl             selected_threshold.txt
    ur_gru_fall_detector.keras
    X_train.npy X_val.npy X_test.npy
    y_train.npy y_val.npy y_test.npy
  models/
    pose/yolov8n-pose.pt
    fall_detection/train_medians.pkl
    fall_detection/reconstruction.json
  src/
    api/app.py camera.py context.py models.py
    api/templates/dashboard.html
    api/static/css/style.css
    api/static/js/app.js
    core/fall_detection/
      camera.py model_schema.py preprocessing.py gru_inference.py
      transition.py detector.py features.py
    core/fall_verification/post_fall.py verifier.py
    core/tracking/tracker.py
    core/pose/pose_estimator.py keypoints.py
    core/detection/detector.py
    caregiver/adapter.py models.py notifier.py repository.py service.py
    hospital/models.py repository.py service.py
    hospital/hospital_service.py emergency_service.py
  scripts/
    run_gru_pipeline.py     run_pipeline.py        test_yolo.py
    validate_gru_artifacts.py verify_gru_predictions.py
    demo_caregiver_response.py demo_hospital_response.py
    check_live_application.py check_dashboard_browser.py
  tests/
    core/                   api/                  caregiver/ hospital/
  mobile/
    pubspec.yaml            pubspec.lock
    README.md               API_CONTRACT.md
    lib/main.dart
    lib/models/contracts.dart
    lib/services/api_service.dart authentication_service.dart
    lib/repositories/care_repository.dart
    lib/providers/auth_provider.dart care_providers.dart
    lib/navigation/care_shell.dart
    lib/screens/dashboard_screens.dart event_screens.dart
    lib/screens/login_screen.dart profile_screen.dart
    lib/widgets/care_widgets.dart
    test/api_state_test.dart app_test.dart support.dart
    web/index.html
    android/                [platform project]
  output/live-*.txt          [historical validation evidence]
```

## 14.2 File responsibility map

| File/group | Main purpose and caller | Runtime importance |
| --- | --- | --- |
| model_schema.py | Canonical constants and ArtifactPaths used by inference/preprocessing. | Essential. |
| preprocessing.py | Spatial extraction, raw differences, ModelPreprocessor, TemporalBuffer. Called by GRUInference. | Essential. |
| gru_inference.py | Loads model, manages per-track buffers, onset and verifier. Called by camera source. | Essential. |
| transition.py | Geometry/temporal movement evidence, called by GRUInference. | Essential; latest two-step fix lives here. |
| core/fall_detection/camera.py | GRUCameraSource, person selection, timestamps, capture cleanup. | Essential for camera/video. |
| post_fall.py | PostFallConfig, FallState, PostFallVerifier. | Essential for GRU confirmation. |
| api/camera.py | CameraConfig, CameraWorker, status, retry, explicit rearm. | Essential for app-owned camera. |
| api/app.py | FastAPI factory, lifecycle, routes, CORS, static assets. | Backend entry point. |
| api/context.py | Composes shared caregiver/hospital repositories and services; simulation marking. | Essential for API workflow. |
| api/models.py | Transport schemas; domain values are serialized here. | Essential API validation. |
| caregiver/adapter.py | Converts one-time verifier payload into FallEvent. | Essential bridge. |
| caregiver/models.py | Immutable event and valid lifecycle operations. | Essential. |
| caregiver/repository.py | InMemoryFallEventRepository, copies and immutable identity checks. | Essential current storage. |
| caregiver/service.py | Confirmation, notification, acknowledgment orchestration. | Essential. |
| caregiver/notifier.py | CaregiverAlert and mock notification port/provider. | Required mock implementation. |
| hospital/models.py, repository.py | Location/hospital/response data and legal response transitions. | Required for response workflow. |
| hospital/service.py | EmergencyResponseService orchestration. | Required for response workflow. |
| hospital_service.py | Haversine helper and fictional hospital catalog. | Mock provider, replaceable through interface. |
| emergency_service.py | Mock request recorder and future service interface. | Mock provider, not dispatch. |
| detector.py/features.py under fall_detection; verifier.py | Earlier rule-based geometry/temporal path. Used by legacy runner/tests. | Not the current API GRU decision path. |
| pose/ and detection/ scaffolding | Earlier project modules/placeholders; inspect before reuse. | Not evidence of additional active models. |
| tracking/tracker.py | PersonTracker wraps persistent YOLO tracking. | Used only in optional tracked selection. |
| Notebook and CSV | Training/extraction provenance and feature data. | Not required to stream once artifacts exist; needed for audit/reconstruction. |
| GRU, scaler, medians, threshold, pose weights | Learned/fitted runtime artifacts. | All required for current live inference. |
| X/y arrays and reconstruction.json | Reproducibility/evaluation evidence. | Not loaded for every live frame. |
| requirements.txt / pubspec files | Python and Flutter dependency declarations. | Setup/reproducibility. |
| Tests and README documents | Executable checks and usage explanation. | Needed for maintenance, not per-frame computation. |

## 14.3 Scripts are not interchangeable

`run_gru_pipeline.py` opens camera/video through the shared GRU source and displays a local preview; q quits and r resets ML episodes only. `run_pipeline.py` is the separate legacy rule-based demonstration. `verify_gru_predictions.py` consumes JSONL probabilities and raw features through PostFallVerifier; it neither runs YOLO/GRU nor supplies the full live onset path or caregiver delivery.

`validate_gru_artifacts.py` defaults to read-only reconstruction checks; `--reconstruct` writes medians/provenance and is not needed for routine startup. `demo_caregiver_response.py` and `demo_hospital_response.py` exercise domain workflows. `check_live_application.py` uses a disposable server; `check_dashboard_browser.py` checks a simulated browser workflow with Playwright. These helpers do not certify real-world detection.

Important tests include `test_gru_preprocessing`, `test_camera_source`, `test_live_safety`, `test_temporal_onset`, `test_sparse_descent`, `test_transition_diagnostics`, `test_post_fall`, and API/caregiver/hospital suites. Legacy `test_temporal_verification`, `test_bed_confirmation`, and `test_fall_features` must be distinguished from the live GRU verifier tests.

# 15. Installation, configuration, and execution

## 15.1 Command evidence and environment

The paths and commands below match this repository. Similar backend/Flutter commands and the full Python suite were executed in earlier sessions. Installation, physical-phone access, and a new supervised fall test are **not executed by this documentation task**. No dependencies are upgraded here. Keep one camera owner and one backend worker.

Open PowerShell at the project root:

```powershell
cd "C:\Users\adith\OneDrive\Desktop\PROJECTS\elderly-fall-detection"
.\venv\Scripts\Activate.ps1
```

Activation is optional when using `.\venv\Scripts\python.exe` explicitly. If PowerShell blocks activation, use the explicit interpreter rather than weakening global execution policy. Only if dependencies are missing, the setup command is:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

This is an installation recipe, not a claim that a clean reinstall has been tested. The pinned environment should be preserved before a demonstration.

## 15.2 Backend and interfaces

Terminal 1, project root:

```powershell
$env:FALL_CAMERA_ENABLED = "1"
$env:FALL_CAMERA_SOURCE = "0"
$env:FALL_CAMERA_SELECTION = "first"
$env:FALL_DEMO_ENABLED = "0"
.\venv\Scripts\python.exe -B -m uvicorn src.api.app:app `
  --host 127.0.0.1 --port 8001
```

Open `http://localhost:8001/` for the dashboard and `/docs` for API documentation. Keep the terminal open. Stop with Ctrl+C to allow cleanup. Do not add multiple workers or run the standalone preview at the same time. To demonstrate simulated workflow separately, restart with camera disabled and demo enabled; restarting clears in-memory events.

Terminal 2, Flutter Web:

```powershell
cd "C:\Users\adith\OneDrive\Desktop\PROJECTS\elderly-fall-detection\mobile"
..\tmp\flutter-sdk\flutter\bin\flutter.bat run -d chrome `
  --web-port=53201 --dart-define=API_BASE_URL=http://localhost:8001
```

The checked local SDK path exists. Use demo identity `caregiver-001`; no password is checked. Confirm the server field is `http://localhost:8001`, especially if a previous address was saved. For phone-shaped browser inspection, open Chrome developer tools and enable device emulation; this is not a physical Android test.

## 15.3 Status, historical events, acknowledgment, and rearm

Terminal 3, use the same PowerShell session for before/after IDs:

```powershell
$base = "http://localhost:8001"
Invoke-RestMethod "$base/api/health"
$s = Invoke-RestMethod "$base/api/system/status"
$s | ConvertTo-Json -Depth 10
$events = @(Invoke-RestMethod "$base/api/falls")
$beforeIds = @($events | ForEach-Object { $_.event_id })
$events | Format-Table event_id, status, simulated, created_at
```

After checking the person, acknowledge the actual reviewed event. Do not acknowledge arbitrary events just to make a test pass:

```powershell
$id = Read-Host "Reviewed event ID"
$key = [uri]::EscapeDataString($id)
$event = Invoke-RestMethod "$base/api/falls/$key"
if ($event.status -ne "ACKNOWLEDGED") {
  $body = @{ caregiver_id = "caregiver-001" } | ConvertTo-Json
  Invoke-RestMethod "$base/api/falls/$key/acknowledge" `
    -Method Post -ContentType "application/json" -Body $body
}
```

Rearm only when all relevant camera events are acknowledged and delivery is complete:

```powershell
$s = Invoke-RestMethod "$base/api/system/status"
if ($s.camera_status -ne "running" -or $s.pending_events -ne 0) {
  throw "Camera must be running with no pending deliveries."
}
if ($s.latched_events -gt 0) {
  Invoke-RestMethod "$base/api/system/camera/reset" -Method Post
}
Start-Sleep -Seconds 2
Invoke-RestMethod "$base/api/system/status" | ConvertTo-Json -Depth 10
Invoke-RestMethod "$base/api/falls" | ConvertTo-Json -Depth 8
```

HTTP 202 means accepted reset request, not completed reset. Check reset_requested=false, latched_events=0, fresh buffer observations, and no awaiting_reset before a new trial. The old event remains historical in the same process. After a trial, look for a different ID:

```powershell
@(Invoke-RestMethod "$base/api/falls") |
  Where-Object { $_.event_id -notin $beforeIds } |
  ConvertTo-Json -Depth 8
```

## 15.4 Testing and troubleshooting commands

From the project root:

```powershell
.\venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
.\venv\Scripts\python.exe -B -m scripts.validate_gru_artifacts
```

From `mobile/`, using the existing dependencies:

```powershell
..\tmp\flutter-sdk\flutter\bin\flutter.bat analyze --no-pub
..\tmp\flutter-sdk\flutter\bin\flutter.bat test --no-pub
```

| Symptom | First check / action |
| --- | --- |
| Port already in use | Use `Get-NetTCPConnection -LocalPort 8001 -State Listen`; stop the known prior backend in its own terminal. Do not kill unrelated processes. |
| Camera unavailable | Close competing camera applications, check desktop-app camera permissions, and verify index 0 or the intended index. |
| Camera running, no prediction | Inspect buffer_frames, gaps, missing poses, and reacquisition resets; processed frame count alone is insufficient. |
| High probability, no event | Inspect transition support, candidate eligibility, verifier reason, and whether an old episode is latched. |
| baseline_unstable | Improve full-body visibility, lighting, stable camera position, and valid pose observations; do not immediately loosen thresholds. |
| Browser CORS error | Check exact origin and port; current middleware allows local HTTP development origins, not every network origin. |
| Flutter shows old address | Check saved backend URL; compile-time default does not necessarily override stored settings. |
| Old event remains after acknowledgment | Expected. Acknowledgment is history/workflow; explicit rearm resets detection separately. |
| No events after restart | Expected with process-local repositories. Save evidence before stopping the server. |

# 16. Testing and evaluation

## 16.1 Verified test evidence

The immediately preceding implementation session ran the focused suite after the two-step correction: **199 passed, 16 subtests passed, four warnings**. It then ran full `pytest -q -p no:cacheprovider`: **281 passed, 56 subtests passed, four warnings in 63.54 seconds**. The warnings concerned dependency deprecations. These are observed execution results, not estimates from counting test functions. The handbook task does not rerun or alter them.

Earlier Flutter checks after the latched-label correction reported **no analyze issues and 17 passing tests**. The earlier redesigned Web build succeeded; Chrome exercised login, polling, simulated fall, acknowledgment, hospital selection, response recording, and logout. These results are historical to the relevant changes, and the sparse-descent fix changed no Flutter source. Android hardware/APK runtime testing remains Not verified.

| Test area | Representative source | What it proves / does not prove |
| --- | --- | --- |
| Extraction and artifacts | `test_gru_preprocessing.py` | Ordered columns, formulas, causal filling, saved-array reconstruction, model load. Does not prove camera domain accuracy. |
| Camera orchestration | `test_camera_source.py` | Shared source behavior, timestamps, missing people, EOF/cleanup with fake dependencies. |
| Onset and safety | `test_live_safety.py`, `test_temporal_onset.py` | Synthetic static/normal/fall-like sequences and interruption safeguards. |
| Sparse descent | `test_sparse_descent.py` | Two-step descent at 0.2-0.3-second intervals, quiet verification, unique events, rearm, negative cases. |
| Verifier | `test_post_fall.py` | Three seconds, motion/gap cancellation, latch, clock checks, one-time emission. |
| API camera | `test_camera_integration.py` | Worker delivery, retry, rearm, deduplication, sparse synthetic event reaching HTTP. |
| Domain workflow | `tests/caregiver/`, `tests/hospital/` | Immutable details, legal transitions, idempotency, mock failure/retry. |
| API/CORS | `test_application.py`, `test_cors.py` | Schemas, status codes, local origins, HTTP workflow. |
| Flutter | `api_state_test.dart`, `app_test.dart` | Mock-HTTP state, errors, double taps, offline retention, responsive workflow. |

## 16.2 Historical saved-model metrics

The following are **window-level notebook outputs**, not full-pipeline live-event metrics. They were inspected in the saved notebook; the complete evaluation was not rerun during this documentation task.

| Evaluation | Samples / threshold | TN, FP, FN, TP | Accuracy; fall precision; recall; F1 |
| --- | --- | --- | --- |
| Validation threshold selection, cell 9 | 64 windows / 0.30 | 47, 3, 0, 14 | 95.31%; 82.35%; 100%; 90.32% |
| Final test, cell 10 | 69 windows / 0.30 | 54, 5, 0, 10 | 92.75%; 66.67%; 100%; 80.00% |
| Earlier default-threshold test, cell 8 | 69 windows / 0.50 | 56, 3, 1, 9 | 94.20%; 75%; 90%; 81.82% |

The different accuracy values refer to different thresholds. The selected 0.30 threshold increased recall on those test windows but also increased false positives. Do not quote the earlier 94.20% as the current threshold's accuracy, or quote 100% recall without stating that only ten positive test windows were present.

## 16.3 How to explain metrics

True positive (TP): a positive example correctly detected. False negative (FN): a positive example missed. False positive (FP): a negative example incorrectly flagged. True negative (TN): a negative example correctly rejected. A confusion matrix lists these counts and must state which class is positive; here fall is label 1.

```text
Accuracy  = (TP + TN) / (TP + TN + FP + FN)
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
F1        = 2 * Precision * Recall / (Precision + Recall)
```

For the final notebook test, precision is `10/(10+5)=0.6667`. That means one third of the positive window predictions were false positives in that test, despite 100% recall. Overlapping windows are correlated; 69 windows are not 69 independent people or accidents. Offline score evaluation also omits live onset, missing-data resets, confirmation, and UI delivery.

## 16.4 A valid live evaluation plan

Use consented, safely supervised trials with known activity labels and timestamps. Record camera setup, visibility, actual observation intervals, readiness, trial start/end, confirmation time, event ID, and UI receipt. Separate subjects or sessions where possible; include normal standing, walking, sitting, bending, deliberate lying, and carefully controlled fall-like transitions. Never ask an elderly participant to perform an unsafe fall.

Measure event-level sensitivity on completed labeled trials, false alarms per monitoring hour, and detection-to-alert delay. Report missed/unobservable trials separately and do not silently drop them. A backend event ID proves event creation; the same ID in both interfaces proves delivery visibility. Repeated frames of one event are not repeated successful detections. Only rearm after review before the next independent trial.

# 17. Current implementation status

## 17.1 Evidence-based status matrix

Priority P0 means prerequisite for an honest live demonstration; P1 means important next engineering work; P2 means later deployment work.

| Component / category | Implemented and tested evidence | Known issue / remaining work | Priority |
| --- | --- | --- | --- |
| Feature schema and saved preprocessing - A | Code and artifact-parity tests; reconstructed arrays match saved arrays. | Domain shift from actual camera geometry/cadence remains. | P0 |
| GRU inference - A/B | Artifact loads; saved-input prediction and schema tests pass. | Field accuracy and calibration not established. | P0 |
| Onset/quiet gate - A/B | Geometry and temporal routes; sparse two-step regression passes. | Real standing-to-bed success not yet demonstrated; unstable/clipped poses can reject evidence. | P0 |
| PostFallVerifier - A/B | Timing, cancellation, latch, reset tested. | No explicit absolute lying classification; missing evidence cannot prove stillness. | P0 |
| Webcam acquisition - B | Actual 640 x 480 frames obtained in recent sessions. | Low-confidence hips near frame edge; intermittent readiness/performance issues observed. | P0 |
| Event delivery and repository - A | Retry, immutable identity, deduplication, HTTP integration tests. | Volatile memory; crash/restart loses records and pending payloads. | P1 |
| Browser dashboard - A/B | Implemented and Chrome demo workflow tested. | Fresh real-camera alert proof still pending. | P0 |
| Flutter Web - A/B | Analyze/tests and previous Chrome demo passed. | Same pending real-camera event delivery proof; no push/background alerts. | P0 |
| Caregiver notifications - C | Mock local notifier and UI polling work. | No actual SMS/email/push provider. | P2 |
| Hospital/emergency response - C | Fictional catalog and local response lifecycle tested. | No real hospital contact, acceptance, ambulance, or route. | P2 |
| Authentication/patient assignment - D | Demo identity and local settings only. | No backend accounts, authorization, or patient assignment. | P2 |
| Android physical deployment - B/D | Flutter source/platform scaffold present. | Successful device install and runtime demonstration Not verified. | P1 |
| Dataset raw recordings - D | CSV/arrays/notebook available. | Original source PNG/video sequences not located in inspected dataset paths. | P1 |
| Clinical reliability/privacy deployment - E | Limitations documented. | No clinical validation, operational privacy assessment, or production certification. | P2 |

A = implemented and tested within stated scope; B = implemented but not verified end to end; C = simulated; D = incomplete/unverified capability; E = known limitation. Multiple letters are intentional: software tests and field evidence are different dimensions.

## 17.2 The latest failed trial and correction

The user reported standing for about thirty seconds, descending onto a bed, remaining there more than ten seconds, and receiving no alert. That trial has no complete labeled raw-pose trace available here. Its exact first failing condition cannot be reconstructed with certainty.

A reproducible mismatch was nevertheless established: at low sampling cadence, two coherent descent steps reached the temporal endpoint but failed the old three-step persistence count. The minimal correction is now present and tested. It does not justify claiming the physical trial is solved. Recent post-fix camera inspection showed near-bottom-edge hips and low confidence; no supervised descent was performed and no alert was created in that diagnostic check.

Do not confuse an older acknowledged CONFIRMED_FALL latch with a new event. Do not describe baseline_unstable observed while latched as proof of failed fresh admission. Establish fresh state and a valid trace first.

# 18. Next development plan

These are proposed future actions, not changes implemented while writing this handbook.

| Order / goal | Files or evidence involved | Acceptance criteria and test |
| --- | --- | --- |
| 1. Establish valid observations | `camera.py`, pose output, actual framing | Whole person remains visible standing and on bed; record joint quality, box geometry, and intervals. Do not rely solely on a finite coordinate. |
| 2. Confirm fresh readiness | `GRUInference`, `TransitionEvidence`, status endpoint | Old episode acknowledged/rearmed; buffer reaches 60; no repeated observation-gap resets; baseline can arm before the trial. |
| 3. Capture a labeled trial | Diagnostic snapshots plus consented recording if appropriate | Align activity timing with transition rejection, suspicion, and confirmation. Preserve the first failure rather than only the final lying frame. |
| 4. Fix only reproducible defects | Existing source and a regression matching the trace | Add failing test, smallest justified correction, positive and negative tests. Preserve model/scaler/schema unless a separate evidence-based change is approved. |
| 5. Prove one fresh camera event | Worker, adapter, `/api/falls` | New UUID, simulated=false, confirmation after required valid inactivity, one record despite repetition. |
| 6. Evaluate normal activities | Gate/verifier and labeled observation plan | Measure false alarms and misses across sessions. Keep unobservable trials in the report. |
| 7. Prove both interfaces and rearm | Dashboard, Flutter, acknowledgment/reset routes | Same new ID in both interfaces; acknowledgment persists; rearm leaves history but starts fresh detection. |
| 8. Finish demonstration evidence | Tests, handbook, presentation, Android if in scope | Repeatable script, recorded limits, source-linked results, four members able to explain their modules. |
| 9. Plan deployment separately | Storage, auth, notification/hospital ports | Durable data, access control, consent/retention policy, real provider contracts, reliability testing. Not required to pretend the academic mock is production-ready. |

Thresholds should not be tuned on the final test set or on a single successful demonstration. Any future change should be evaluated against both fall-like and ordinary activities at representative observation rates. Improvements in synthetic pass counts are useful regression evidence, not a substitute for field evaluation.

# 19. Implementation slide and presentation script

## 19.1 One-slide content

**Title:** From observed movement to a reviewable caregiver event

**Main flow:** Webcam -> YOLO Pose -> 20 ordered features -> saved scaling and 60-frame GRU -> transition plus quiet gate -> three-second verification -> FastAPI event -> dashboard / Flutter -> acknowledgment -> mock hospital response.

**Three implementation decisions:** raw verification separate from imputed model input; one confirmed event latched until explicit rearm; both interfaces use the same event repository and IDs.

**Evidence footer:** 281 Python tests and 56 subtests passed in latest recorded full run; earlier Flutter analyze clean and 17 tests passed. Synthetic checks are not live accuracy. Hospital response is mock-only. Fresh real-camera fall success remains Not verified.

## 19.2 A 60-90-second explanation

"Our project is an AI-powered elderly fall-detection and caregiver-response prototype. The laptop camera supplies frames to YOLO Pose, which estimates body landmarks. We calculate twenty features in the same order used during training. A saved scaler and causal filling prepare sixty observations for a GRU model, which produces a fall-window score.

"We do not create an alert from the score alone. A separate gate checks observed movement and a changed body configuration. Once an eligible low-motion candidate appears, the verifier requires three seconds of valid inactivity. It then creates one event ID and latches that episode, preventing repeated alerts from repeated frames.

"FastAPI stores the event in a shared in-memory repository. Our browser dashboard and Flutter application poll the same API. A caregiver can acknowledge the event, select a fictional hospital, and record a mock response. Acknowledgment and camera rearm are separate actions. Our automated workflow is tested, but we are still validating fresh real-camera fall detection and do not claim real hospital dispatch or medical certification."

## 19.3 A three-minute technical explanation

"The system has an observation layer, a decision layer, and a response layer. In observation, OpenCV reads images and YOLO Pose estimates keypoints and a bounding box. We select the first person by default, so the current demonstration is single-person. Shoulder, hip, knee, and ankle centers, torso angle, box geometry, confidence, and raw frame differences form twenty features.

"For inference, the saved training scaler transforms the features in their canonical order. The live buffer is causal: missing values are filled from past information and stored medians, without rewriting earlier rows using future frames. After sixty rows, the GRU produces one score. Raw motion is retained separately because filled model values cannot prove that an unseen person stayed still.

"The decision layer combines a score of at least 0.30 with transition evidence and a quiet frame. The onset code has an original geometry route and a stable-baseline temporal route. We recently corrected a low-frame-rate mismatch: two measured downward steps can already capture a complete descent, so requiring a third moving step could reject the subsequent stillness. The endpoint and coherence checks still apply.

"PostFallVerifier then observes inactivity for three seconds. Missing observations, long gaps, or renewed movement cancel an unconfirmed candidate. Confirmation emits a UUID once and remains latched. A worker retains failed deliveries for retry, and repositories reject duplicate or conflicting event identities.

"In the response layer, FastAPI exposes typed JSON contracts. Both UIs display the same stored events. Their current camera diagnostics are different from historical event values. The caregiver acknowledges, requests mock hospital options, selects one, and records a mock response. Nothing is dispatched externally. Explicit rearm resets model history while preserving the historical event.

"Our tests verify the code contracts, artifact consistency, synthetic temporal behavior, and HTTP workflow. The notebook also contains window-level test metrics, which are not real-camera event accuracy. Our remaining priority is a supervised, correctly framed live trial with a new event ID visible in both interfaces, followed by false-positive testing on normal activities."

## 19.4 Five-minute demonstration schedule

| Time | Action and words to use |
| --- | --- |
| 0:00-0:45 | Show architecture and disclose prototype status. "The score, verification, and emergency workflow are separate stages." |
| 0:45-1:30 | Show backend health/status and both clients using localhost:8001. "Running means frames are processed, not that the model has already verified a fall." |
| 1:30-2:15 | Show 60-frame readiness and diagnostics. Explain raw versus scaled features and the old-latch message. |
| 2:15-3:15 | If a supervised camera trial has been validated beforehand, show its new event ID. Otherwise explicitly use the separate demo mode and say "This tests application workflow, not AI detection." Never silently switch to simulation. |
| 3:15-4:15 | Open the same event in dashboard and Flutter; acknowledge, request mock hospitals, select, record mock response. |
| 4:15-5:00 | Show historical record, explain rearm for camera events, then show tests and known limitations. Avoid an unsafe live fall just to meet a presentation timer. |

## 19.5 Exact honest answers

"Our 92.75% figure is a historical result on 69 overlapping test windows at threshold 0.30, not deployment accuracy."

"The current hospital service uses fictional data and records a mock request; no ambulance is dispatched."

"The recent code correction passes synthetic regressions. A genuine fresh camera fall-to-alert result has not yet been demonstrated, so we do not claim it is solved."

"An acknowledgment records caregiver review. Rearm is the separate action that starts a new detector episode."

"We cannot claim missing pose data is inactivity. If the person is clipped or occluded, we need better observations rather than a forced alert."

# 20. Faculty viva question bank

These 120 questions are study prompts grounded in this implementation. Practice answering without reading, then open the referenced file. Examples are illustrations unless identified as recorded results.

## 20.1 A. Problem statement and project objectives

### Q1. What problem does your project address?
It helps a caregiver notice a possible fall when they are not continuously watching a person. The prototype connects camera analysis to a reviewable event and a caregiver response workflow; it cannot guarantee that every fall will be detected.

### Q2. What is your main objective?
The intended result is one fresh event after qualifying movement and sustained low motion, followed by matching alerts in the dashboard and Flutter. End-to-end success must be proved with a new event ID, not merely a high model score.

### Q3. Why is an alert more useful than only a classification?
A classification says something about model input; an alert gives a caregiver an incident to review and acknowledge. Our event repository and UI connect the AI result to that action.

### Q4. Is this a medical diagnosis system?
No. It is an academic monitoring prototype that estimates movement patterns. It does not diagnose injury, determine whether a person needs treatment, or replace direct supervision.

### Q5. Who is the current user?
The implemented client is a caregiver using the browser dashboard or Flutter application. The current demo identity is not a production authenticated patient-caregiver relationship.

### Q6. Does the project prevent falls?
It attempts to detect and report an incident after relevant movement. Prevention, risk prediction, and environmental intervention are outside the implemented scope.

### Q7. What is the difference between detection and verification?
Detection combines a GRU score and movement evidence to identify a candidate. Verification checks subsequent valid low-motion observations for the configured duration before emitting an event.

### Q8. What is distinctive about the implementation?
It separates model preprocessing from raw-motion checks, uses onset evidence, and preserves a confirmed episode until explicit rearm. These are concrete engineering features, not evidence of research novelty or superiority over other systems.

### Q9. What is the most important unresolved result?
A successful supervised fresh real-camera fall-to-alert demonstration remains unverified. The stored dataset evaluation and synthetic software tests do not establish that result.

### Q10. What is a responsible real-world use case?
As a supervised research prototype, it could help study caregiver alert workflows in a controlled room. Deployment around vulnerable people would require stronger validation, privacy controls, and reliable response arrangements.

Sources for A: E1-E3, E10; Chapters 1 and 17.

## 20.2 B. System architecture

### Q11. Describe the complete architecture in one sentence.
Webcam frames become pose features, a scaled 60-frame sequence produces a GRU score, raw movement gates and post-fall verification produce an event, and FastAPI exposes that event to both clients and the mock response workflow.

### Q12. Why does the architecture branch after feature extraction?
The model needs filled and scaled inputs, but the verifier needs real observed motion and missingness. Treating an imputed coordinate as an observation could incorrectly suggest inactivity.

### Q13. Where does the webcam run?
The backend camera worker processes the configured source. Flutter does not independently run YOLO or the GRU in this architecture; it retrieves backend state through HTTP.

### Q14. Is the system distributed across multiple servers?
The documented local demo uses one FastAPI process and a background camera worker, plus separate clients. A distributed event broker or shared production database is not implemented.

### Q15. What is the input to the GRU?
One inference batch contains 60 chronological observations with 20 ordered features each, giving shape `(1, 60, 20)`. These are numeric feature rows, not RGB image tensors.

### Q16. What is the output of the entire pipeline?
The valuable output is a confirmed event with an ID and workflow state. Intermediate outputs include keypoints, raw features, a probability, transition diagnostics, and verifier state.

### Q17. What happens if pose detection fails?
The system must handle missing observations, and invalid raw data must not count as verified stillness. A lost observation can cancel suspicion or reset live history depending on the condition; confirmed episodes remain latched.

### Q18. Why keep API and AI modules separate?
It allows camera/inference logic to be tested separately from HTTP validation and UI requests. It also helps locate a failure: no event in the repository is different from an event that a client cannot display.

### Q19. Does the app stream camera video to Flutter?
The current interface receives status and event data. It does not implement the mockup's apparent live camera preview as a real backend video stream.

### Q20. Can multiple Uvicorn workers improve this local setup safely?
Not automatically. Multiple processes would have separate in-memory repositories and could compete for the same webcam. The documented camera demo uses one worker.

Sources for B: `src/api/app.py`, `src/api/camera.py`, E1-E5.

## 20.3 C. Computer vision and YOLO Pose

### Q21. What is computer vision?
It is software that extracts useful information from images or video. Here it estimates person boxes and body keypoints so later stages can reason about posture and movement.

### Q22. What does YOLO Pose provide?
The Ultralytics pose model returns detected-person geometry and body keypoints. It is not itself the trained fall-classification GRU.

### Q23. What is a bounding box?
It is a rectangle around a detected person, described by coordinates. Its width and height feed our features, so a wrong or clipped box can distort posture and displacement calculations.

### Q24. Is person confidence the probability of a fall?
No. Person confidence concerns the pose detector's person detection. The GRU fall score is a separate output based on a sequence of features.

### Q25. What does increasing image y mean?
Image y normally increases downward from the top edge. A positive hip-y difference therefore indicates downward pixel movement, provided the observation belongs to the same person and is valid.

### Q26. Which keypoints are important here?
The paired shoulders, hips, knees, and ankles are averaged into centers. The COCO indices used are shoulders 5/6, hips 11/12, knees 13/14, and ankles 15/16, using zero-based indices.

### Q27. Does the default camera mode track a guaranteed identity?
No. The default first-person selection assigns a simple track identifier and does not prove persistent identity. Optional tracking exists, but the default must not be described as robust multi-person identity tracking.

### Q28. Why is clipping near the frame boundary dangerous?
The estimated center or box can be displaced by an incomplete body view. This may corrupt raw deltas and baseline stability, even if the model produces a large probability.

### Q29. Are individual low-confidence joints filtered out by the live extractor?
The inspected extraction path does not apply a new per-joint confidence filter before its paired-coordinate calculations. Zero or inaccurate keypoints are therefore a known concern; changing that behavior also requires checking compatibility with training features.

### Q30. How should you improve observations before changing thresholds?
Keep the entire person and landing area visible, stabilize the camera, and check detection confidence, box dimensions, keypoint centers, and observation intervals. A larger model score is not a substitute for valid geometry.

Sources for C: `src/core/fall_detection/camera.py`; Chapter 4.

## 20.4 D. Feature extraction

### Q31. What is a feature?
A feature is a numeric description of an observation, such as hip-center y or box height. Our GRU receives 20 such values per frame in a fixed order.

### Q32. Why is feature order important?
Each input position has a learned meaning. Swapping hip velocity and person confidence would preserve the array shape but change its meaning and invalidate inference.

### Q33. How is a shoulder center calculated?
It is the coordinate-wise average of the left and right shoulder keypoints. The same pair-center idea is used for hips, knees, and ankles.

### Q34. How is torso angle represented?
The inspected calculation uses the shoulder-to-hip displacement with `atan2(abs(dx), abs(dy))`, converted to degrees. It is an angle relative to the vertical direction, not a signed compass heading.

### Q35. What is aspect ratio?
Here it is bounding-box width divided by height. A wider, shorter box may indicate a more horizontal posture, but a box alone cannot prove a fall.

### Q36. Is hip vertical velocity measured in metres per second?
No. This feature is a difference in image pixels between consecutive observations. The stored feature schema does not divide this delta by elapsed seconds or convert pixels to physical distance.

### Q37. What is hip vertical acceleration in this schema?
It is a difference between consecutive vertical-velocity feature values. The first observations may lack enough history to calculate it; it is not a calibrated physical acceleration.

### Q38. Why can the first row contain missing motion values?
A difference requires a previous observation, and an acceleration difference requires additional history. The preprocessing path handles missing model inputs, while raw validity remains relevant to the verifier.

### Q39. Are raw and scaled motion values interchangeable?
No. A StandardScaler changes a feature's numerical units using training mean and spread. The verifier's motion thresholds apply to the expected raw features, not arbitrary standardized values.

### Q40. Can we add a twenty-first feature quickly?
It would change the saved model's input contract and require coordinated dataset, scaler, and model work. It is not a safe local fix to the existing 20-feature deployment.

Sources for D: `src/core/fall_detection/model_schema.py`, `camera.py`, `preprocessing.py`; Chapter 5's exact ordered table.

## 20.5 E. Dataset and preprocessing

### Q41. Which dataset was used?
The notebook downloads the Kaggle UR Fall Detection dataset reference recorded in Chapter 6. The repository contains extracted features and training artifacts; original source video/image sequences were not found in the inspected project locations.

### Q42. How are labels represented?
Fall sequences receive label 1 and ADL sequences receive label 0 in the extraction notebook. A sequence label is not a precise annotation of the fall-onset frame.

### Q43. What does ADL mean?
Activities of daily living, meaning the dataset's non-fall activity class. It does not mean the dataset exhaustively covers every ordinary activity or every possible false alarm.

### Q44. How large is the extracted feature file?
The inspected CSV contains 11,936 rows and 24 columns, covering 70 sequences: 30 fall and 40 ADL. Only 20 columns form the model feature schema; the other columns carry metadata/labels.

### Q45. Why are only 65 sequences used after filtering?
The notebook applies a minimum person-detection proportion of 70 percent. Five ADL sequences are removed by that step, leaving 30 fall and 35 ADL sequences.

### Q46. How are the data split?
The retained sequences are split into 45 training, 9 validation, and 11 test sequences. The saved windows number 341, 64, and 69 respectively; sequence counts and window counts are different quantities.

### Q47. What does StandardScaler do?
For each feature it subtracts the training mean and divides by the training standard deviation. The live code loads the saved scaler rather than fitting a new scaler to each camera session.

### Q48. Why must preprocessing use training statistics?
Using test or future observations to fit transformations leaks information and changes the deployment contract. The inspected scaler is fitted to 7,386 training rows, not the entire CSV.

### Q49. Are offline and online missing-value handling identical?
No. The notebook interpolates within complete sequences, whereas live processing cannot read future frames and uses causal filling. The recovered training medians support that live path, but this difference remains important when interpreting performance.

### Q50. Does 60 frames mean two seconds?
Only if all 60 usable observations arrive at a steady 30 per second. At five observations per second it is about 12 seconds; gaps and resets can make warmup longer or prevent it from finishing.

Sources for E: E6-E7, `preprocessing.py`; Chapter 6. Follow-up practice: explain why 69 test windows are not 69 independent people.

## 20.6 F. GRU and model training

### Q51. What is a neural network?
It is a parameterized function that learns useful relationships from labeled examples. Training adjusts weights; inference uses saved weights on new input without retraining.

### Q52. Why use a recurrent model?
The order of movement matters: standing then descending differs from being stationary in a low posture. A recurrent model processes a sequence while carrying a learned internal representation.

### Q53. What is a GRU?
A gated recurrent unit is a recurrent-network layer with mechanisms controlling how information is retained or updated. Our saved network contains a 64-unit GRU followed by a 32-unit GRU, with other layers between/after them.

### Q54. Explain the update gate simply.
It controls how much previous information and new candidate information contribute to the next hidden representation. It is learned from data; it is not our manually configured fall-probability threshold.

### Q55. Explain the reset gate simply.
It controls how much previous context is used while constructing new candidate information. Think of it as allowing old context to matter less when a new pattern begins, without claiming the gate literally detects a fall.

### Q56. What training settings were found?
The notebook uses Adam at 0.001, binary cross-entropy, batch size 16, and a maximum of 50 epochs with callbacks and class weights. The stored run stopped at epoch 23 and restored its best validation-loss epoch, 13.

### Q57. What is the deployed probability threshold?
The saved selected threshold is 0.30. Meeting it is necessary for starting suspicion in the current path but is insufficient without transition eligibility and quietness.

### Q58. Why not call 0.998 a 99.8 percent certainty of injury?
It is a sigmoid model score from the learned classification task, not a calibrated medical probability. Domain changes and corrupted features can produce confident errors; the model does not classify injury severity.

### Q59. Are TensorFlow and PyTorch both involved?
The training notebook uses TensorFlow/Keras. The current live loader uses Keras with a PyTorch backend by default and loads the saved model without compilation; this differs from saying the live application runs TensorFlow.

### Q60. What result should you quote for the selected threshold?
The historical test output at 0.30 reports 54 true negatives, 5 false positives, 0 false negatives, and 10 true positives over 69 windows. Quote its window-level context and limitations along with accuracy about 92.75 percent, precision about 66.67 percent, recall 100 percent, and F1 0.80.

Sources for F: `Fall_Detection_Dataset.ipynb`, saved model config, `gru_inference.py`; Chapter 7. Follow-up: explain why this recall does not establish live-camera recall.

## 20.7 G. Temporal transitions and verification

### Q61. Why can a high score coexist with no alert?
The sequence may have a high fall score while movement evidence is unsupported, motion is not quiet, verification has not completed, or an old episode is latched. Inspect the actual condition, not only the score.

### Q62. What is a baseline?
It is a short, sufficiently stable reference history used by the temporal route. The route needs at least three observations spanning 0.5 seconds before treating the reference as ready.

### Q63. What does baseline_unstable mean?
The reference observations exceed configured stability limits, so the temporal route cannot rely on that baseline. It can arise from real movement or poor pose estimates; the reason alone does not prove a code defect.

### Q64. How do geometry and temporal routes differ?
The geometry route compares eligible observations for sufficiently large displacement and posture changes. The temporal route additionally checks a stable baseline, coherent persistent movement, and endpoint changes over an episode.

### Q65. What recent mismatch was corrected?
The temporal persistence requirement now accepts two qualifying downward steps when its other safeguards are met. At sparse webcam observation rates, a short descent may contain only two steps; that regression is verified synthetically, not by a new real fall recording.

### Q66. Why not accept a single downward jump?
A one-step jump may be pose jitter or a selection discontinuity. The temporal route retains persistence, coherence, endpoint change, and other evidence requirements rather than accepting probability alone.

### Q67. Why require quietness before suspicion?
The current design starts its post-fall verification when an eligible candidate is sufficiently still. Supported movement evidence is briefly retained so a transition can be followed by a quiet observation.

### Q68. What happens during the three-second verification?
The verifier checks valid low-motion observations. Missing observations, excessive motion, or excessive observation gaps can cancel suspicion; unseen time must not be counted as verified inactivity.

### Q69. What does awaiting_reset mean?
The verifier has already confirmed an episode and is holding that state. It is not creating a new fall on every frame, and acknowledgment alone does not clear the detector latch.

### Q70. Does lying still guarantee confirmation?
No. The current code has no explicit absolute lying classifier, and stillness without a qualifying transition must not start an event. After a candidate, valid observations and the timing rules are still required.

Sources for G: `transition.py`, `gru_inference.py`, `post_fall.py`; Chapters 8-9. Follow-up: trace high probability + awaiting_reset + event_created=false without inventing a new event.

## 20.8 H. FastAPI and REST APIs

### Q71. What is FastAPI doing here?
It exposes backend state and caregiver operations over HTTP and serves the browser dashboard. The application is assembled in `src/api/app.py` by `create_app()`.

### Q72. What is Uvicorn?
It is the ASGI server process that runs the FastAPI application. Port 8001 is the chosen local demonstration port, not a property of the trained model.

### Q73. What does /api/system/status return?
It provides system/camera status and live diagnostic information. It must be read separately from `/api/falls`, which represents stored fall events rather than only the current frame.

### Q74. What does request validation accomplish?
Pydantic models check the expected request structure and identifiers before service logic executes. Invalid input can receive a validation error rather than being silently interpreted as a valid caregiver action.

### Q75. What is CORS?
Cross-origin resource sharing is a browser mechanism governing whether JavaScript from one origin can read another origin's responses. A working HTTP endpoint can still be unreadable to Flutter Web if the response lacks matching CORS headers.

### Q76. What origins are permitted locally?
The middleware permits the configured HTTP localhost/127.0.0.1 development-origin pattern with optional ports. It avoids unrestricted `*` origins and does not turn CORS into authentication.

### Q77. Why is HTTP 409 useful?
It indicates that an operation conflicts with current workflow state, such as attempting an invalid transition. It is different from HTTP 404 for an unknown resource or 422 for invalid request data.

### Q78. Is the backend authenticated?
Production authentication and authorization are not implemented. A client-supplied caregiver identifier is not proof of identity, so public exposure would require security work.

### Q79. Is every GET endpoint completely side-effect free?
No. The existing hospital-list workflow can initialize response state during retrieval. Describe the actual code and identify that behavior as a design limitation rather than assuming ideal REST semantics.

### Q80. Why use the existing reset endpoint instead of restarting?
Explicit reset checks workflow preconditions and preserves historical events in the running process. Restarting discards in-memory state and therefore cannot demonstrate preservation of that history.

Sources for H: `src/api/app.py`, `models.py`, `camera.py`; Chapter 10's endpoint table and Chapter 15's exact commands.

## 20.9 I. Flutter and dashboard

### Q81. Why have two interfaces?
The dashboard provides a browser caregiver view, while Flutter provides a reusable application interface. Both consume the same backend event IDs, which allows their displays to be compared during a test.

### Q82. What is a Flutter widget?
A widget describes a piece of interface, such as text, a button, or a screen layout. Widgets rebuild from application state; they should not invent medical or detection state independently of the backend.

### Q83. What is provider used for?
The Flutter implementation uses provider-based state access so widgets can observe session state. `CareSession` coordinates refreshes and actions rather than each screen creating its own unrelated event store.

### Q84. Why separate API service and repository?
The API service handles HTTP communication and URL rules, while repositories expose domain operations to the application. This makes widget/state tests possible with controlled test data and reduces duplicated request handling.

### Q85. How frequently do the clients refresh?
The dashboard schedules polling about two seconds after refresh completion. Flutter schedules normal polling about three seconds after completion, with backoff on errors; neither interval is a hard end-to-end alert guarantee.

### Q86. Is Flutter demo login real server authentication?
No. It stores a local caregiver identity for the demo workflow. Secure local storage does not supply missing backend authorization, and the entered identity is not a verified account.

### Q87. Why does emulator localhost differ from browser localhost?
The Android emulator's loopback refers to the emulator itself, so the project default uses `10.0.2.2` for the host. Flutter Web running on the laptop can use `http://localhost:8001`; a physical phone normally needs the laptop's reachable network address.

### Q88. What should a latched confirmed state show?
When the running camera reports `CONFIRMED_FALL` with `awaiting_reset`, both corrected status presentations say "Previous fall confirmed - awaiting camera rearm" (the UI uses an em dash). Stored event state and current probability remain separate.

### Q89. Does an empty alert list prove the person is safe?
No. It means no matching active event is available in that client state. The camera may be warming up, disconnected, missing the person, or rejecting a candidate; these diagnostics must remain visible separately.

### Q90. Has the Android application been proven on a physical device?
That is not verified by the inspected evidence. Flutter analysis, widget tests, and the earlier Web workflow check are narrower results and should be described accurately.

Sources for I: `mobile/lib/`, `mobile/test/`, `src/api/static/js/app.js`; Chapters 11-12.

## 20.10 J. Repository and event lifecycle

### Q91. Which database does the prototype use?
It uses in-memory repositories rather than a persistent SQL database. Repository classes provide an interface for storing and retrieving domain records, but process exit loses those records.

### Q92. Why give each event a unique ID?
The ID lets the repository and both clients refer to the same incident and helps prevent duplicate processing. A successful new-camera test must create a new ID rather than redisplay an old record.

### Q93. What does event_created=false mean?
It reports that the current verifier result did not emit a new event. An older stored event may still exist, and the verifier may still display its confirmed latch.

### Q94. Can an event probability differ from the live probability?
Yes. The event records its own creation-time information, while live probability changes on later observations. A confirmed event can also carry a score below the suspicion-start threshold because a lower finite score alone does not cancel an existing suspicion.

### Q95. What prevents repeated events from the same confirmed episode?
The verifier emits an event only on the transition to confirmed and then remains latched. The worker also retains delivery/deduplication state so repeated frames or retries do not deliberately create a fresh incident each time.

### Q96. What does acknowledgment change?
It records caregiver acknowledgment of the stored event. It does not reset the verifier or automatically certify that the person is medically safe.

### Q97. Is acknowledgment idempotent?
Repeating it for the same event with the same caregiver is supported without creating a new incident. A conflicting caregiver acknowledgment is handled as a conflict rather than silently changing the original record.

### Q98. What is retry delivery?
If delivery fails, the camera worker keeps a pending event and retries at the configured interval. This is in-memory retry behavior, not a durable queue that survives process failure.

### Q99. What must happen before rearm?
The existing action checks that the camera is running, required confirmed episodes are acknowledged, and pending delivery does not block the operation. Follow the existing endpoint and inspect its response instead of manually clearing state.

### Q100. Is RESPONSE_RECORDED proof of an ambulance dispatch?
No. It means the mock emergency service recorded its response request in the prototype. No actual hospital or ambulance service is contacted by that workflow.

Sources for J: `src/caregiver/`, `src/hospital/`, `src/api/camera.py`, `post_fall.py`; Chapters 9 and 13.

## 20.11 K. Testing and evaluation

### Q101. What is a unit test?
It checks a small behavior in isolation, such as whether a feature or state transition is calculated correctly for controlled input. It does not by itself test camera visibility or a real person's movement.

### Q102. What is an integration test?
It checks collaborating components, such as camera-worker event delivery through an API repository. An integration test may still substitute the model or camera, so its fixtures must be inspected before claiming hardware coverage.

### Q103. What is the latest recorded Python result?
The immediately preceding implementation session recorded 281 passed tests and 56 subtests, with four dependency warnings. The focused run recorded 199 passed and 16 subtests; these results are historical to this documentation generation, not newly executed by it.

### Q104. What did the sparse-descent regressions prove?
They showed the expected software response to constructed qualifying two-step descent traces and protected negative/state-lifecycle cases. They do not prove that YOLO will produce those traces from a real standing-to-bed action.

### Q105. What is a false positive?
It is a positive result on a negative example at the stated evaluation level. In live use, an alert during a normal activity is an event-level false alarm; the notebook's false-positive windows are a different unit.

### Q106. What is a false negative?
It is a missed positive example. A missed real fall matters greatly, but the historical test's zero false-negative windows does not establish zero missed real falls.

### Q107. What do precision and recall measure?
Precision is `TP/(TP+FP)`: how many positive predictions are correct. Recall is `TP/(TP+FN)`: how many positive examples are found; both require a defined labeled dataset and evaluation unit.

### Q108. What is F1-score?
It is the harmonic mean `2PR/(P+R)` of precision and recall when defined. It summarizes their balance but does not measure alert delivery latency or clinical usefulness.

### Q109. How would you prove one successful camera trial?
Record event IDs before rearm, verify a fresh baseline and valid observations, conduct a supervised safe protocol, then show one new non-simulated event ID in the API and both clients. Preserve the trace and check that repeated frames do not create another ID.

### Q110. What must a stronger evaluation include?
Independent labeled trials, normal activities, multiple viewpoints and participants, misses and false alarms, latency, and observation-quality failures. Report the full trial set, not just a selected successful demonstration.

Sources for K: `tests/`, E6, E8-E10; Chapter 16.

## 20.12 L. Limitations, security, privacy, ethics, and future scope

### Q111. What is the biggest deployment limitation?
Real-camera event performance is not yet established under the intended conditions. Production readiness also needs persistence, authentication, privacy controls, failure monitoring, and a real response arrangement.

### Q112. Why is CORS not a security login?
CORS controls browser response access for origins; it does not verify a caregiver or stop all non-browser requests. Backend authorization must be implemented separately before exposing sensitive operations publicly.

### Q113. What privacy concern comes with a room camera?
It may capture private daily activities and bystanders. A responsible plan needs informed consent, access restrictions, a retention policy, and clear decisions about what images or features are stored.

### Q114. Does processing locally remove every privacy risk?
No. Local logs, screenshots, network exposure, and access to the machine can still reveal information. The current prototype should not be presented as audited for privacy or security.

### Q115. Can we ask an elderly person to fall for testing?
Do not use vulnerable people or actual uncontrolled falls to demonstrate the prototype. Use a risk-reviewed supervised protocol, a capable consenting adult, appropriate padding, and stop if unsafe; replayed labeled recordings are preferable when available.

### Q116. Can the model distinguish intentional lying down perfectly?
That has not been established. Transition safeguards reject some constructed normal motions, but an intentional rapid descent can resemble a fall; the pipeline does not infer intent.

### Q117. What is dataset bias?
It is a mismatch between the examples used to train/evaluate and the conditions where the system is used. Camera viewpoint, subjects, fall styles, and pose quality may differ, so the learned score may not generalize.

### Q118. Should we lower every threshold after a failed demo?
No. First locate the earliest failing condition in a recorded trace and reproduce it. Threshold changes can increase false alarms and must be justified by labeled evidence, not a desire to force a notification.

### Q119. What future work should come first?
Validate full-body framing and pose quality, then establish a fresh camera event and normal-activity safeguards. Persistent storage and stronger security are important next steps, but they do not fix missing movement evidence.

### Q120. What should you say if faculty ask whether it is ready for hospitals?
"The caregiver workflow and mock hospital selection are implemented, but actual hospital integration and reliable real-world detection are not verified. This is an academic prototype with a concrete validation plan." That answer is more defensible than equating a demo status with a deployed service.

Sources for L: current limitations in Chapters 1, 17, and 18. Safety/privacy statements are project planning guidance, not certification or clinical validation.

# 21. Suggested division for four teammates

This is a **proposed presentation and learning split**. The repository evidence does not establish that these were the team's historical development responsibilities. Do not claim authorship based on this table.

## 21.1 Member 1: vision, features, and data pipeline

Study how a frame becomes person geometry; pixel coordinates and clipping; the ordered 20 features; raw motion differences; dataset sequence labels; and the difference between offline interpolation and causal live filling. Be able to calculate a hip center and a vertical delta on paper.

Key files: `src/core/fall_detection/camera.py`, `model_schema.py`, `preprocessing.py`; `colab_reference/Fall_Detection_Dataset.ipynb`; `scripts/validate_gru_artifacts.py`. Read the feature and preprocessing tests listed in Chapter 16. Own the feature-order explanation during the presentation, not modifications to the saved schema.

Likely questions: Why are keypoints more useful here than only boxes? What happens when one joint is wrong? What are the feature units? Why must train and live inputs match? Why are source-image labels different from frame-level onset labels?

**Short explanation:** "YOLO Pose gives us person geometry. We calculate 20 ordered spatial and movement features, preserve raw values for verification, and prepare a causal scaled sequence for the model. Poor visibility can corrupt this input, so framing and missing-data handling matter before classification."

Deliverable for rehearsal: a drawn skeleton, one worked feature calculation, and a correct `(1,60,20)` diagram. Handoff to Member 2: explain precisely which array the GRU receives.

## 21.2 Member 2: GRU, training, and evaluation

Study the two GRU layers, sequence order, reset/update-gate intuition, training settings, class weights, callbacks, saved artifacts, threshold selection, and confusion-matrix calculations. Know why the saved input length is 60 observations rather than a guaranteed fixed duration.

Key files: the notebook, `models/fall_detection/` and `colab_reference/` model/scaler artifacts, `src/core/fall_detection/gru_inference.py`, and `scripts/validate_gru_artifacts.py`. Distinguish TensorFlow/Keras notebook training from the current Keras/PyTorch inference backend.

Likely questions: Why GRU rather than a single frame? What does 0.30 control? Why can precision be lower than recall? Are the test windows independent events? Is the model score calibrated? Was the camera trial included in training metrics?

**Short explanation:** "The saved GRU learns temporal patterns from 60 feature rows. Its sigmoid output is a score, and the selected threshold is 0.30. The stored evaluation is window-level; live event reliability additionally depends on pose quality, transition gates, and verification, so we report those limits separately."

Deliverable for rehearsal: draw the saved layer sequence and calculate precision, recall, and F1 from the selected-threshold test confusion matrix. Handoff to Member 3: explain why a large score still needs movement evidence.

## 21.3 Member 3: transition, verification, and event creation

Study baseline readiness/stability, geometry and temporal routes, two-step persistence, coherence, endpoint changes, pending evidence, quietness, and the three-state verifier. Be able to explain every combination of `transition_supported`, `candidate_allowed`, `state`, `reason`, and `event_created` without confusing an old episode with a new event.

Key files: `src/core/fall_detection/transition.py`, `gru_inference.py`, `src/core/fall_verification/post_fall.py`, `src/api/camera.py`, `tests/core/test_sparse_descent.py`, and `tests/api/test_camera_integration.py`.

Likely questions: Why did a high probability not alert? What cancels suspicion? Why does missing pose not prove stillness? What did the two-step fix prove? Why must acknowledgment and rearm be separate? How is duplicate emission prevented?

**Short explanation:** "We require a qualifying movement episode as well as the model score. Once an eligible candidate is quiet, the verifier checks three seconds of valid low motion. It emits one event and stays latched until explicit rearm; acknowledging the event is a separate caregiver action."

Deliverable for rehearsal: walk through a successful synthetic trace, a rejected sitting/bending trace, a missing-observation cancellation, and a latched old event. Handoff to Member 4: provide one event ID and explain its lifecycle.

## 21.4 Member 4: API, both clients, and mock response

Study the app factory, camera lifecycle, HTTP endpoints and validation, repositories, status/event separation, CORS, polling, Flutter session state, acknowledgment, rearm, hospital selection, and mock response recording. Understand localhost differences before the demo.

Key files: `src/api/app.py`, `camera.py`, `context.py`, `models.py`; `src/caregiver/`; `src/hospital/`; `src/api/templates/dashboard.html`; `src/api/static/js/app.js`; `mobile/lib/` and `mobile/test/`.

Likely questions: Where is the database? Is login authenticated? Why can an API work in PowerShell but fail in Chrome? Do both clients use the same event? Does a response record dispatch an ambulance? Why does the old event remain after rearm?

**Short explanation:** "FastAPI exposes a shared in-memory event workflow to the dashboard and Flutter. The caregiver acknowledges an incident, selects from fictional hospitals, and records a mock response. Both clients refer to the same event ID; this is a working local workflow, not production authentication or emergency dispatch."

Deliverable for rehearsal: show exact startup commands, inspect status/events, explain an error response, and demonstrate the mock workflow with its simulation label visible.

## 21.5 Shared preparation

Every member must know the architecture, the current unverified real-camera result, the selected threshold and verification duration, the difference between acknowledgment and rearm, and the mock nature of hospital operations. Swap roles once in rehearsal: each person should answer another member's basic questions.

Use a 15-minute practice round: four two-minute explanations, four minutes of cross-questions, and three minutes verifying commands and evidence. When unsure, say "Needs confirmation" and identify the file or experiment that would resolve the question. Do not guess a metric or invent an integration.

# 22. Glossary and quick revision

## 22.1 Glossary: vision and machine learning

| Term | Meaning in this project |
| --- | --- |
| Computer vision | Extracting structured information from images; here, person geometry. |
| YOLO | You Only Look Once; the model family used through Ultralytics for pose estimation. |
| Pose estimation | Predicting body-keypoint locations from an image. |
| Keypoint | A predicted body landmark such as a shoulder or hip. |
| Skeleton | The visual connections between body landmarks, not an anatomical measurement. |
| Bounding box | Rectangle around the detected person; width and height become features. |
| Confidence | A detector score; person confidence is separate from the GRU fall score. |
| Occlusion | Part of the person is hidden behind an object or another person. |
| Clipping | Part of the person extends beyond the image boundary. |
| Track ID | Identifier assigned to a selected/tracked person; default first-person selection does not guarantee identity. |
| Feature | A numeric input descriptor, one of the ordered 20 values per observation. |
| Schema | The exact names, order, and expected structure of those values. |
| Raw feature | Value before live filling and scaling; used for observed-motion reasoning. |
| NaN | A floating-point missing/invalid numeric marker, not a measured zero. |
| Imputation | Filling a missing value using a defined rule. |
| Causal preprocessing | Processing that uses current/past information, without future frames. |
| Interpolation | Estimating values between observations; offline interpolation may use later observations. |
| Median | Middle value of ordered observations; used as a robust fill/reference statistic. |
| Scaler | Saved transformation that standardizes model inputs using training statistics. |
| Standard deviation | A measure of spread used by StandardScaler. |
| Tensor | A numeric array with dimensions; model batch input is `(1,60,20)`. |
| Sequence / temporal window | Ordered group of observations; the saved model uses 60 rows. |
| Sliding window | The newest 60 observations replace older observations as time advances. |
| Stride | Step between offline windows; the notebook uses 15 rows. |
| Warmup | Collecting enough valid history before a complete model window is available. |
| RNN | Recurrent neural network, which processes ordered inputs with a hidden representation. |
| GRU | Gated recurrent unit; the temporal neural-network layer used by the saved model. |
| Hidden state | Internal learned representation within a recurrent computation. |
| Update/reset gate | Learned controls over retaining or using previous recurrent context. |
| Sigmoid | Function mapping a value into the interval 0 to 1 for the model output. |
| Inference | Applying saved model weights to a new input without training them. |
| Loss | Training objective measuring prediction error; here binary cross-entropy. |
| Optimizer | Method updating weights during training; the notebook uses Adam. |
| Epoch | One training pass through the training samples. |
| Batch | Group of samples processed together during training or inference. |
| Dropout | Training regularization that temporarily drops selected activations. |
| Batch normalization | Learned-network layer normalizing intermediate activations using its parameters/statistics. |
| Class weights | Training weights compensating for unequal class representation. |
| Threshold | Decision cutoff; model suspicion starts only at or above 0.30 plus other conditions. |
| Domain shift | Difference between training data and new camera conditions. |
| Data leakage | Evaluation information influencing training/preprocessing inappropriately. |
| ADL | Activities of daily living; the notebook's non-fall class. |

## 22.2 Glossary: live pipeline and application

| Term | Meaning in this project |
| --- | --- |
| Baseline | Stable recent pose reference for the temporal onset route. |
| Transition / onset | Evidence of a qualifying movement episode, not merely a static low pose. |
| Geometry route | Evidence based on displacement and posture changes between eligible observations. |
| Temporal route | Evidence based on baseline, persistent coherent motion, and endpoint changes. |
| Candidate | Observation eligible to start suspicion after the required gates. |
| Quiet gate | Checks that raw motion falls within configured limits. |
| Verifier | State machine observing post-candidate inactivity before confirmation. |
| State machine | Logic whose next result depends on both input and its current named state. |
| Latch | Preserving a confirmed state so repeated frames do not emit new incidents. |
| Rearm | Explicit action clearing detector episode/history for new detection. |
| Acknowledgment | Caregiver review recorded against an event; not detector reset. |
| Event ID | Unique identifier tying one incident to repository and client actions. |
| Deduplication | Preventing repeated delivery/frames from duplicating one incident. |
| Idempotent | Repeating the same supported operation has the same effect as doing it once. |
| Observation interval | Elapsed time between processed observations; not nominal camera FPS. |
| Monotonic clock | Elapsed-time clock suitable for durations, independent of wall-clock adjustments. |
| Latency | Delay between an input/action and its observable result. |
| API | Application programming interface; here primarily HTTP endpoints for clients. |
| HTTP | Request/response protocol used by the browser and Flutter API service. |
| REST | Resource-oriented API design approach; actual project endpoints still have specific stateful behavior. |
| JSON | Structured text representation used for API data. |
| FastAPI | Python framework assembling the routes and request handling. |
| Pydantic | Validation library used for typed API request structures. |
| ASGI / Uvicorn | Python web-application interface / server that hosts this FastAPI application. |
| CORS | Browser cross-origin response-access rules; not user authentication. |
| Origin | Scheme, host, and port identifying a browser page's source. |
| Repository | Object providing storage/retrieval operations; current event storage is in memory. |
| Mock / simulated | Controlled substitute for a real-world service or detection, explicitly labeled. |
| Flutter / Dart | UI toolkit / programming language used for the caregiver client. |
| Widget | Flutter's interface building block. |
| Provider | Mechanism used to make observable application state available to widgets. |
| Polling | Repeated client requests to refresh backend state. |
| Backoff | Increasing delay after errors before retrying requests. |
| Authentication | Verifying who a user is; production backend identity verification is missing. |
| Authorization | Deciding what that verified user may do; not supplied by demo login. |
| Precision | Fraction of positive predictions that are correct at a stated evaluation level. |
| Recall | Fraction of actual positives found at a stated evaluation level. |
| F1-score | Harmonic mean of precision and recall. |
| Confusion matrix | Counts of true/false positives and negatives. |
| Synthetic test | Controlled generated inputs, not evidence of real-world camera accuracy. |
| Regression test | Test preserving desired behavior after a defect correction. |

<!-- pagebreak -->

## 22.3 One-page architecture summary

**Read top to bottom. Keep raw observations separate from scaled model input.**

| Stage | What to say | Main source |
| --- | --- | --- |
| 1. Capture and pose | OpenCV supplies frames; YOLO supplies selected-person geometry. | `camera.py` |
| 2. Ordered features | Extract 20 spatial/motion values with explicit missingness. | `camera.py`, `model_schema.py` |
| 3. Model branch | Causally fill, apply saved scaler, form `(1,60,20)`, run saved GRU. | `preprocessing.py`, `gru_inference.py` |
| 4. Evidence branch | Check raw geometry and temporal onset; require a quiet eligible candidate. | `transition.py`, `gru_inference.py` |
| 5. Verification | At score >=0.30, begin suspicion; confirm after 3 seconds valid low motion. | `post_fall.py` |
| 6. Event delivery | Emit a unique event once, retain/retry delivery, store event history. | `src/api/camera.py`, caregiver services |
| 7. Client alerts | Dashboard and Flutter poll the same backend and display the same event ID. | `app.js`, Flutter `CareSession` |
| 8. Caregiver action | Acknowledge; select a fictional hospital; record a mock response. | caregiver/hospital services |
| 9. Fresh episode | Use explicit camera reset after required acknowledgment; preserve history. | existing reset action |

**Three distinctions:** probability is not confirmation; acknowledgment is not rearm; a mock response is not ambulance dispatch.

**Proving a new event:** compare the event-ID set before and after a supervised trial. Require one new non-simulated ID and matching client displays. `CONFIRMED_FALL` with `awaiting_reset` can belong to an old episode.

**Current boundary:** software tests and stored window metrics are available. Successful fresh real-camera detection after the recent correction remains **Not verified**.

<!-- pagebreak -->

## 22.4 One-page project facts sheet

| Fact | Current evidence-backed value |
| --- | --- |
| Input and pose | Configurable webcam/file source; Ultralytics YOLO Pose |
| Model input | 20 ordered features x 60 chronological observations; batch `(1,60,20)` |
| GRU layers | 64 units returning sequences, then 32 units; saved supporting layers |
| Training / live runtime | TensorFlow/Keras notebook / Keras using PyTorch by default |
| Selected score threshold | 0.30; not a sufficient alert condition |
| Verification | 3 seconds valid low motion; maximum observation gap 0.5 seconds |
| Reset policy | One confirmed event per latched episode; explicit rearm |
| Dataset before filtering | 70 sequences, 11,936 extracted rows; 30 fall / 40 ADL |
| Dataset after filtering | 65 sequences; 45 train / 9 validation / 11 test |
| Saved windows | 341 train / 64 validation / 69 test, each `(60,20)` |
| Historical test at 0.30 | TN54, FP5, FN0, TP10; window accuracy 92.75%, F1 0.80 |
| Latest recorded Python suite | 281 passed, 56 subtests, four warnings; preceding code session |
| Earlier Flutter evidence | Analyze clean; 17 tests passed; Web workflow checked |
| API entry point | `src/api/app.py`; `src.api.app:app` |
| Local backend | `http://localhost:8001`, one camera-owning process |
| Storage | In-memory repositories; no persistent event database |
| Clients | Static web dashboard and Flutter caregiver application |
| Hospital workflow | Fictional catalog and mock request recording; no real dispatch |
| Unverified | Fresh real-camera fall-to-alert; physical Android run; field performance |

**Evidence reminder:** counts and metrics describe different test levels. Never turn the notebook's 100% window recall into a claim of 100% real-life fall detection.

<!-- pagebreak -->

## 22.5 The most important 25 viva questions: short answers

| Question | Short answer |
| --- | --- |
| 1. What is the project? | A camera-to-caregiver fall-monitoring prototype with a mock response workflow. |
| 2. What is the architecture? | Pose, features, GRU plus raw onset evidence, verifier, API, clients. |
| 3. What does YOLO do? | Detects person geometry and keypoints, not the final verified fall. |
| 4. What does the GRU receive? | A scaled batch of 60 ordered rows with 20 features each. |
| 5. Why sequence order? | Movement direction and progression depend on chronology. |
| 6. Why the saved scaler? | Live numerical representation must match the trained input contract. |
| 7. What is causal filling? | Missing-value handling using available current/past information. |
| 8. What is the threshold? | 0.30, plus transition and quietness requirements. |
| 9. Why not alert at 0.998? | Score alone cannot establish a valid movement episode or confirmation. |
| 10. Why a baseline? | To compare movement against a sufficiently stable recent pose. |
| 11. What changed recently? | Temporal persistence accepts two qualifying steps with other safeguards. |
| 12. What does quiet mean? | Raw motion is within the verifier's configured limits. |
| 13. How long to verify? | Three seconds of valid inactivity after eligible suspicion starts. |
| 14. Does missing pose mean still? | No; missing observations cannot prove inactivity. |
| 15. Why awaiting_reset? | A prior confirmed episode remains latched. |
| 16. Acknowledge vs rearm? | Record review vs explicitly prepare a new detector episode. |
| 17. How prove a new alert? | Show one new non-simulated event ID and matching API/client records. |
| 18. Which database? | In-memory repositories, not a persistent SQL database. |
| 19. Why CORS? | Permit browser clients on allowed local origins to read API responses. |
| 20. Is login secure authentication? | No; current caregiver login is a local demo identity flow. |
| 21. How do clients update? | HTTP polling of the same backend. |
| 22. Is hospital dispatch real? | No; hospital selection and response recording are mocks. |
| 23. What do 281 tests prove? | The tested software behaviors, not real-camera accuracy. |
| 24. What does 92.75% mean? | Historical window-level test accuracy at the selected threshold. |
| 25. What is the next proof needed? | A safe supervised fresh camera event with preserved diagnostics. |

## 22.6 Demo-day checklist

- Start one webcam-enabled backend process on port 8001. Confirm `/api/health` and `/api/system/status` respond.
- Open the dashboard and Flutter Web against that same URL. Check saved Flutter server settings if the build-time URL appears ignored.
- Keep the entire person and test area visible. Inspect pose quality and observation gaps before attempting movement.
- List existing event IDs. Acknowledge eligible old incidents using the actual API/UI, then explicitly rearm.
- Verify fresh detector history; allow the GRU buffer and baseline to become ready. Do not infer readiness from elapsed wall time alone.
- If performing a physical trial, use a supervised, risk-reviewed, padded protocol with a capable consenting adult. Stop if unsafe; never ask a vulnerable person to fall.
- Capture the diagnostics and compare event IDs. Verify exactly one new non-simulated record, both client displays, and no repeated event while latched.
- Demonstrate acknowledgment and explicit rearm as different actions. Show the original event remains historical.
- Label any fallback demo injection as simulated. Explain that hospital response recording is always mock in this prototype.
- Keep a screenshot or trace of the result, including failures. Do not claim a successful camera event if only the mock workflow worked.

## 22.7 Limitations to communicate honestly

The camera-to-event objective is not yet proven under the requested real standing-to-bed scenario after the recent correction. Original source images/videos were not found in the inspected project locations, limiting end-to-end replay from original pixels. Dataset window results do not measure real-world event recall or false alarms. Invalid/clipped pose geometry, variable timing, missing detections, and dataset shift remain risks.

The current path does not explicitly classify a sustained absolute lying posture. Default person selection does not guarantee identity continuity in crowds. Event storage and retry state are volatile. Demo identity is not production authentication. Hospital data and response services are mocks, and Android physical-device behavior is unverified. These are clear boundaries, not reasons to hide the working software components.

## 22.8 Ten things every teammate must know

1. The architecture has a scaled model branch and a raw-observation verification branch.
2. The feature order and saved scaler/weights form a fixed model contract.
3. Sixty observations are not a guaranteed number of seconds.
4. A high GRU score alone must not create an alert.
5. Transition evidence and valid three-second inactivity are required by the current design.
6. Missing or clipped pose data can invalidate evidence; it must not count as stillness.
7. An old confirmed latch is different from a newly created event.
8. Acknowledgment records review; explicit rearm prepares the next episode.
9. Both clients use the same backend event IDs, while hospital response remains simulated.
10. Synthetic tests, historical window metrics, and real-camera trials prove different things. State which evidence you have.

**Final study task:** Each teammate should explain a single incident from pixel coordinates to a caregiver's mock response, identify every important source module, and state what evidence is still missing. That is a stronger demonstration of understanding than memorizing an accuracy number.
