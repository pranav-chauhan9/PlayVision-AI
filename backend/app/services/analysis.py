import os
import cv2
import json
import gc
import subprocess
import imageio_ffmpeg
import numpy as np
import threading

from pathlib import Path
from typing import Callable
from collections import defaultdict

from ultralytics import YOLO
from app.core.config import settings


# ==================================================
# YOLO MODEL CACHE
# ==================================================

_MODEL = None
_MODEL_PATH = None
_MODEL_LOCK = threading.Lock()


def get_yolo_model_path() -> Path | None:
    if not settings.yolo_model_path:
        return None

    configured_path = Path(settings.yolo_model_path)

    possible_paths = [
        configured_path,
        Path(__file__).resolve().parents[2] / configured_path,
        Path(__file__).resolve().parents[3] / configured_path,
    ]

    for path in possible_paths:
        if path.is_file():
            return path.resolve()

    return None


def get_yolo_model():
    global _MODEL, _MODEL_PATH

    model_path = get_yolo_model_path()

    if model_path is None:
        raise RuntimeError(
            "YOLO model file was not found. "
            f"Configured path: {settings.yolo_model_path}"
        )

    with _MODEL_LOCK:
        if _MODEL is not None and _MODEL_PATH == model_path:
            return _MODEL

        print(
            "[YOLO] Loading model:",
            str(model_path),
            flush=True
        )

        _MODEL = YOLO(str(model_path))
        _MODEL_PATH = model_path

        print(
            "[YOLO] Model loaded successfully.",
            flush=True
        )

        print(
            "[YOLO DEBUG] Model classes:",
            _MODEL.names,
            flush=True
        )

        return _MODEL


def reset_tracker(model) -> None:
    try:
        predictor = getattr(model, "predictor", None)
        trackers = getattr(predictor, "trackers", None)

        if trackers:
            for tracker in trackers:
                if hasattr(tracker, "reset"):
                    tracker.reset()

        print("[YOLO] Tracker state reset.", flush=True)

    except Exception as exc:
        print(
            f"[YOLO WARNING] Tracker reset failed: {exc}",
            flush=True
        )


# ==================================================
# VIDEO METADATA
# ==================================================

def inspect_video(path: str) -> dict:
    cap = cv2.VideoCapture(path)

    if not cap.isOpened():
        raise ValueError(
            "The uploaded video could not be opened."
        )

    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 0
        frames = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0

        width = int(
            cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0
        )

        height = int(
            cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0
        )

    finally:
        cap.release()

    return {
        "fps": float(fps),
        "frame_count": int(frames),
        "width": width,
        "height": height,
        "duration_seconds": (
            frames / fps if fps > 0 else None
        )
    }


# ==================================================
# MODEL STATUS
# ==================================================

def model_status() -> tuple[bool, str]:
    try:
        model = get_yolo_model()

        if model is None:
            return False, "YOLO model could not be loaded."

        return True, "YOLO model loaded successfully."

    except Exception as exc:
        return False, f"YOLO could not be loaded: {exc}"


# ==================================================
# HEATMAP GENERATION
# ==================================================

def generate_heatmap(
    accumulator: np.ndarray,
    background: np.ndarray,
    output_path: str
) -> None:

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    if accumulator.shape != background.shape[:2]:
        raise ValueError(
            "Heatmap dimensions do not match."
        )

    if not np.any(accumulator):

        result = background.copy()

        cv2.putText(
            result,
            "No player positions detected",
            (30, 50),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 0, 255),
            2,
            cv2.LINE_AA
        )

    else:

        normalized = cv2.normalize(
            accumulator,
            None,
            0,
            255,
            cv2.NORM_MINMAX
        ).astype(np.uint8)

        blurred = cv2.GaussianBlur(
            normalized,
            (0, 0),
            sigmaX=20,
            sigmaY=20
        )

        colored = cv2.applyColorMap(
            blurred,
            cv2.COLORMAP_TURBO
        )

        result = cv2.addWeighted(
            background,
            0.55,
            colored,
            0.45,
            0
        )

    if not cv2.imwrite(str(output), result):
        raise RuntimeError(
            "Could not save heatmap."
        )


# ==================================================
# H264 CONVERSION
# ==================================================

def convert_to_h264(video_path: str) -> None:
    output_file = Path(video_path)

    print("[H264] Starting conversion...", flush=True)
    print(f"[H264] Input file: {output_file}", flush=True)

    if not output_file.is_file():
        raise FileNotFoundError(
            f"H264 input file not found: {video_path}"
        )

    input_size = output_file.stat().st_size
    print(
        f"[H264] Input size: {input_size / (1024 * 1024):.2f} MB",
        flush=True
    )

    h264_file = output_file.with_name(
        output_file.stem + "_h264.mp4"
    )

    ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
    print(f"[H264] FFmpeg executable: {ffmpeg_path}", flush=True)

    try:
        command = [
            ffmpeg_path,
            "-y",
            "-i", str(output_file),
            "-map", "0:v:0",
            "-an",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "25",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            "-f", "mp4",
            str(h264_file)
        ]

        print("[H264] FFmpeg process started.", flush=True)

        try:
            subprocess.run(
                command,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=1800
            )
            print(
                "[H264] FFmpeg conversion process finished.",
                flush=True
            )

        except subprocess.TimeoutExpired as exc:
            print(
                "[H264 ERROR] FFmpeg conversion timed out after 1800 seconds.",
                flush=True
            )
            raise RuntimeError(
                "H264 conversion timed out."
            ) from exc

        except subprocess.CalledProcessError as exc:
            print(
                "[H264 ERROR] FFmpeg conversion failed.",
                flush=True
            )
            print(
                (exc.stderr or "")[-6000:],
                flush=True
            )
            raise RuntimeError(
                "FFmpeg conversion failed."
            ) from exc

        if not h264_file.is_file():
            raise RuntimeError(
                "H264 output file was not created."
            )

        h264_size = h264_file.stat().st_size
        print(
            f"[H264] Converted file size: {h264_size / (1024 * 1024):.2f} MB",
            flush=True
        )

        if h264_size == 0:
            raise RuntimeError(
                "H264 conversion produced an empty file."
            )

        print("[H264] Starting output verification...", flush=True)

        verification = subprocess.run(
            [
                ffmpeg_path,
                "-v", "error",
                "-i", str(h264_file),
                "-f", "null",
                "-"
            ],
            capture_output=True,
            text=True,
            timeout=300
        )

        if verification.returncode != 0:
            error_output = verification.stderr or "No FFmpeg error output."
            raise RuntimeError(
                "H264 verification failed: " + error_output[-6000:]
            )

        print("[H264] Output verification successful.", flush=True)

        os.replace(h264_file, output_file)

        print(
            f"[H264] Conversion completed successfully: {output_file}",
            flush=True
        )

    except Exception as exc:
        print(
            f"[H264 ERROR] {type(exc).__name__}: {exc}",
            flush=True
        )
        raise

    finally:
        if h264_file.exists():
            h264_file.unlink()
# ==================================================
# TRAJECTORY EXPORT
# ==================================================

def save_player_trajectories(
    output_file: Path,
    trajectories: dict,
    fps: float,
    width: int,
    height: int
) -> tuple[str, int]:

    trajectory_file = output_file.with_name(
        output_file.stem + "_trajectories.json"
    )

    temporary_file = trajectory_file.with_name(
        trajectory_file.name + ".tmp"
    )

    data = {
        "fps": float(fps),
        "frame_width": width,
        "frame_height": height,
        "tracking_algorithm": "ByteTrack",
        "players": dict(trajectories)
    }

    try:

        with open(
            temporary_file,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                data,
                file,
                separators=(",", ":")
            )

        os.replace(
            temporary_file,
            trajectory_file
        )

    finally:

        if temporary_file.exists():
            temporary_file.unlink()

    count = sum(
        len(points)
        for points in trajectories.values()
    )

    return str(trajectory_file), count


# ==================================================
# VIDEO DETECTION AND TRACKING
# ==================================================

def detect_video(
    input_path: str,
    output_path: str,
    heatmap_path: str | None = None,
    progress_callback: Callable[[int], None] | None = None
) -> dict:

    print("========== ANALYSIS STARTED ==========", flush=True)
    print("[ANALYSIS] Input:", input_path, flush=True)

    if not os.path.isfile(input_path):
        raise FileNotFoundError(input_path)

    model = get_yolo_model()

    print(
        "[YOLO DEBUG] Model classes:",
        model.names,
        flush=True
    )

    print(
        "[YOLO DEBUG] Model path:",
        _MODEL_PATH,
        flush=True
    )

    reset_tracker(model)

    cap = cv2.VideoCapture(input_path)

    if not cap.isOpened():
        raise ValueError(
            "Could not open input video."
        )

    fps = cap.get(cv2.CAP_PROP_FPS) or 25

    if fps <= 0:
        fps = 25

    total_frames = int(
        cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
    )

    width = int(
        cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0
    )

    height = int(
        cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0
    )

    if width <= 0 or height <= 0:
        cap.release()
        raise ValueError(
            "Invalid video dimensions."
        )

    output_file = Path(output_path)
    output_file.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    if heatmap_path is None:
        heatmap_path = str(
            output_file.with_name(
                output_file.stem + "_heatmap.png"
            )
        )

    heatmap_file = Path(heatmap_path)
    heatmap_file.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    writer = cv2.VideoWriter(
        str(output_file),
        cv2.VideoWriter_fourcc(*"mp4v"),
        fps,
        (width, height)
    )

    if not writer.isOpened():
        cap.release()
        raise RuntimeError(
            "Could not create output video."
        )

    heatmap_scale = min(
        1.0,
        1280.0 / max(width, height)
    )

    heatmap_width = max(
        1,
        int(width * heatmap_scale)
    )

    heatmap_height = max(
        1,
        int(height * heatmap_scale)
    )

    heatmap_accumulator = np.zeros(
        (heatmap_height, heatmap_width),
        dtype=np.uint16
    )

    background = None

    frame_count = 0
    last_reported_progress = -1

    total_detections = 0
    people_detected = 0
    balls_detected = 0
    player_positions_count = 0

    tracked_player_ids = set()

    player_detection_counts = defaultdict(int)
    player_trajectories = defaultdict(list)

    print(
        "[ANALYSIS] Total frames:",
        total_frames,
        flush=True
    )

    print(
        "[ANALYSIS] Resolution:",
        width,
        "x",
        height,
        flush=True
    )

    print(
        "[ANALYSIS] FPS:",
        fps,
        flush=True
    )

    print(
        "[ANALYSIS] Heatmap resolution:",
        heatmap_width,
        "x",
        heatmap_height,
        flush=True
    )

    print(
        "[ANALYSIS] YOLO inference size: 640",
        flush=True
    )

    try:

        while True:

            success, frame = cap.read()

            if not success:
                break

            if background is None:

                if heatmap_scale < 1.0:

                    background = cv2.resize(
                        frame,
                        (heatmap_width, heatmap_height),
                        interpolation=cv2.INTER_AREA
                    )

                else:
                    background = frame.copy()

            # ======================================
            # YOLO DETECTION + BYTETRACK
            # ======================================

            results = model.track(
                source=frame,
                persist=True,
                tracker="bytetrack.yaml",
                conf=0.15,
                imgsz=640,
                device="cpu",
                classes=[0, 32],
                max_det=150,
                verbose=False
            )

            result = results[0]
            boxes = result.boxes

            # ======================================
            # FIRST 10 FRAME DIAGNOSTICS
            # ======================================

            if frame_count < 10:

                if boxes is not None and len(boxes) > 0:

                    detected_classes = (
                        boxes.cls.detach()
                        .cpu()
                        .numpy()
                        .astype(int)
                        .tolist()
                    )

                    print(
                        f"[YOLO DEBUG] Frame {frame_count + 1}: "
                        f"{len(detected_classes)} detections, "
                        f"classes={detected_classes}",
                        flush=True
                    )

                else:

                    print(
                        f"[YOLO DEBUG] Frame {frame_count + 1}: "
                        "No detections",
                        flush=True
                    )

            # ======================================
            # PROCESS DETECTIONS
            # ======================================

            if boxes is not None and len(boxes) > 0:

                classes = (
                    boxes.cls.detach()
                    .cpu()
                    .numpy()
                    .astype(int)
                )

                coordinates = (
                    boxes.xyxy.detach()
                    .cpu()
                    .numpy()
                )

                if boxes.id is not None:

                    track_ids = (
                        boxes.id.detach()
                        .cpu()
                        .numpy()
                        .astype(int)
                        .tolist()
                    )

                else:
                    track_ids = [None] * len(classes)

                total_detections += len(classes)

                for class_id, box, track_id in zip(
                    classes,
                    coordinates,
                    track_ids
                ):

                    x1, y1, x2, y2 = map(
                        int,
                        box.tolist()
                    )

                    x1 = max(0, min(width - 1, x1))
                    x2 = max(0, min(width - 1, x2))
                    y1 = max(0, min(height - 1, y1))
                    y2 = max(0, min(height - 1, y2))

                    # ==================================
                    # PLAYER DETECTION
                    # ==================================

                    if class_id == 0:

                        people_detected += 1

                        if track_id is not None:

                            track_id = int(track_id)

                            tracked_player_ids.add(
                                track_id
                            )

                            player_detection_counts[
                                track_id
                            ] += 1

                        x = max(
                            0,
                            min(
                                width - 1,
                                int((x1 + x2) / 2)
                            )
                        )

                        y = max(
                            0,
                            min(height - 1, y2)
                        )

                        if track_id is not None:

                            player_trajectories[
                                str(track_id)
                            ].append({
                                "frame": frame_count + 1,
                                "time_seconds": round(
                                    frame_count / fps,
                                    3
                                ),
                                "x": x,
                                "y": y
                            })

                        hx = min(
                            heatmap_width - 1,
                            max(
                                0,
                                int(x * heatmap_scale)
                            )
                        )

                        hy = min(
                            heatmap_height - 1,
                            max(
                                0,
                                int(y * heatmap_scale)
                            )
                        )

                        heatmap_radius = max(
                            2,
                            int(15 * heatmap_scale)
                        )

                        cv2.circle(
                            heatmap_accumulator,
                            (hx, hy),
                            heatmap_radius,
                            1,
                            -1
                        )

                        player_positions_count += 1

                        cv2.rectangle(
                            frame,
                            (x1, y1),
                            (x2, y2),
                            (0, 255, 0),
                            2
                        )

                        label = (
                            f"Player ID: {track_id}"
                            if track_id is not None
                            else "Player"
                        )

                        cv2.putText(
                            frame,
                            label,
                            (x1, max(20, y1 - 10)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.6,
                            (0, 255, 0),
                            2
                        )

                    # ==================================
                    # SPORTS BALL DETECTION
                    # ==================================

                    elif class_id == 32:

                        balls_detected += 1

                        cv2.rectangle(
                            frame,
                            (x1, y1),
                            (x2, y2),
                            (0, 165, 255),
                            2
                        )

                        cv2.putText(
                            frame,
                            "Sports Ball",
                            (x1, max(20, y1 - 10)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.6,
                            (0, 165, 255),
                            2
                        )

            # ======================================
            # SAVE PROCESSED FRAME
            # ======================================

            writer.write(frame)

            frame_count += 1

            # ======================================
            # PROGRESS CALLBACK
            # ======================================

            if progress_callback and total_frames > 0:

                progress = min(
                    99,
                    max(
                        1,
                        int(
                            frame_count * 100 / total_frames
                        )
                    )
                )

                if progress != last_reported_progress:

                    progress_callback(progress)

                    last_reported_progress = progress

            if frame_count == 1:

                print(
                    "[ANALYSIS] First frame processed.",
                    flush=True
                )

            if frame_count % 25 == 0:

                print(
                    f"[ANALYSIS] Processed "
                    f"{frame_count}/{total_frames} frames | "
                    f"People: {people_detected} | "
                    f"Tracked IDs: {len(tracked_player_ids)}",
                    flush=True
                )

                gc.collect()

            del boxes
            del result
            del results
            del frame

    except Exception as exc:

        print(
            f"[ANALYSIS ERROR] Frame processing failed: {exc}",
            flush=True
        )

        raise

    finally:

        cap.release()
        writer.release()
        gc.collect()

    # ==============================================
    # VERIFY PROCESSING
    # ==============================================

    print(
        "[ANALYSIS] Frame processing finished:",
        frame_count,
        flush=True
    )

    print(
        "[ANALYSIS SUMMARY] Total detections:",
        total_detections,
        flush=True
    )

    print(
        "[ANALYSIS SUMMARY] People detections:",
        people_detected,
        flush=True
    )

    print(
        "[ANALYSIS SUMMARY] Sports ball detections:",
        balls_detected,
        flush=True
    )

    print(
        "[ANALYSIS SUMMARY] Unique tracked players:",
        len(tracked_player_ids),
        flush=True
    )

    if frame_count == 0 or background is None:

        raise RuntimeError(
            "No video frames were processed."
        )

    if (
        not output_file.is_file()
        or output_file.stat().st_size == 0
    ):

        raise RuntimeError(
            "Processed video was not saved."
        )

    # ==============================================
    # GENERATE HEATMAP
    # ==============================================

    print(
        "[ANALYSIS] Generating heatmap...",
        flush=True
    )

    generate_heatmap(
        heatmap_accumulator,
        background,
        str(heatmap_file)
    )

    # ==============================================
    # SAVE TRAJECTORIES
    # ==============================================

    print(
        "[ANALYSIS] Saving player trajectories...",
        flush=True
    )

    trajectory_path, trajectory_points_count = (
        save_player_trajectories(
            output_file,
            player_trajectories,
            fps,
            width,
            height
        )
    )

    # ==============================================
    # CONVERT VIDEO
    # ==============================================

    print(
        "[ANALYSIS] Converting output to H264...",
        flush=True
    )

    convert_to_h264(str(output_file))

    tracking_counts = {
        str(track_id): int(count)
        for track_id, count
        in player_detection_counts.items()
    }

    if progress_callback:
        progress_callback(100)

    print(
        "[ANALYSIS SUMMARY] Trajectory points:",
        trajectory_points_count,
        flush=True
    )

    print(
        "[ANALYSIS SUMMARY] Player positions:",
        player_positions_count,
        flush=True
    )

    print(
        "========== ANALYSIS COMPLETED ==========",
        flush=True
    )

    result_data = {
        "frames_processed": frame_count,
        "total_detections": total_detections,
        "people_detections": people_detected,
        "sports_ball_detections": balls_detected,
        "player_positions_count": player_positions_count,
        "unique_tracked_players": len(tracked_player_ids),
        "player_tracking_counts": tracking_counts,
        "tracking_algorithm": "ByteTrack",
        "trajectory_path": trajectory_path,
        "trajectory_points_count": trajectory_points_count,
        "heatmap_path": str(heatmap_file),
        "output_path": str(output_file)
    }

    del heatmap_accumulator
    del background

    gc.collect()

    return result_data
