
import os
import cv2
import json
import subprocess
import imageio_ffmpeg
import numpy as np

from pathlib import Path
from typing import Callable
from collections import defaultdict

from ultralytics import YOLO
from app.core.config import settings


# --------------------------------------------------
# YOLO MODEL PATH
# --------------------------------------------------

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


# --------------------------------------------------
# VIDEO METADATA
# --------------------------------------------------

def inspect_video(path: str) -> dict:
    cap = cv2.VideoCapture(path)

    if not cap.isOpened():
        raise ValueError("The uploaded file could not be opened.")

    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 0
        frames = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    finally:
        cap.release()

    return {
        "fps": float(fps),
        "frame_count": int(frames),
        "width": width,
        "height": height,
        "duration_seconds": frames / fps if fps > 0 else None
    }


# --------------------------------------------------
# MODEL STATUS
# --------------------------------------------------

def model_status() -> tuple[bool, str]:
    model_path = get_yolo_model_path()

    if model_path is None:
        return False, (
            "YOLO model file was not found. "
            f"Configured path: {settings.yolo_model_path}"
        )

    try:
        YOLO(str(model_path))
        return True, "YOLO model loaded successfully."
    except Exception as exc:
        return False, f"YOLO could not be loaded: {exc}"


# --------------------------------------------------
# HEATMAP
# --------------------------------------------------

def generate_heatmap(
    accumulator: np.ndarray,
    background: np.ndarray,
    output_path: str
) -> None:

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    if accumulator.shape != background.shape[:2]:
        raise ValueError("Heatmap dimensions do not match.")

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
        raise RuntimeError("Could not save heatmap.")


# --------------------------------------------------
# H264 CONVERSION
# --------------------------------------------------

def convert_to_h264(video_path: str) -> None:

    output_file = Path(video_path)

    if not output_file.is_file():
        raise FileNotFoundError(video_path)

    h264_file = output_file.with_name(
        output_file.stem + "_h264.mp4"
    )

    ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()

    try:
        subprocess.run(
            [
                ffmpeg_path,
                "-y",
                "-i", str(output_file),
                "-map", "0:v:0",
                "-an",
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "23",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                "-f", "mp4",
                str(h264_file)
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )

        if not h264_file.is_file() or h264_file.stat().st_size == 0:
            raise RuntimeError("H264 conversion produced an empty file.")

        verification = subprocess.run(
            [
                ffmpeg_path,
                "-v", "error",
                "-i", str(h264_file),
                "-f", "null",
                "-"
            ],
            capture_output=True,
            text=True
        )

        if verification.returncode != 0:
            raise RuntimeError(
                "H264 verification failed: " + verification.stderr
            )

        os.replace(h264_file, output_file)

        print("H264 conversion completed:", output_file)

    finally:
        if h264_file.exists():
            h264_file.unlink()


# --------------------------------------------------
# TRAJECTORY EXPORT
# --------------------------------------------------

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
        with open(temporary_file, "w", encoding="utf-8") as file:
            json.dump(data, file, separators=(",", ":"))

        os.replace(temporary_file, trajectory_file)

    finally:
        if temporary_file.exists():
            temporary_file.unlink()

    count = sum(len(points) for points in trajectories.values())

    return str(trajectory_file), count


# --------------------------------------------------
# VIDEO DETECTION
# --------------------------------------------------

def detect_video(
    input_path: str,
    output_path: str,
    heatmap_path: str | None = None,
    progress_callback: Callable[[int], None] | None = None
) -> dict:

    print("========== ANALYSIS STARTED ==========")
    print("Input:", input_path)

    model_path = get_yolo_model_path()

    if model_path is None:
        raise RuntimeError("YOLO model file was not found.")

    print("Loading YOLO model:", model_path)

    # Load the model once for this analysis.
    model = YOLO(str(model_path))

    print("YOLO model loaded successfully.")

    if not os.path.isfile(input_path):
        raise FileNotFoundError(input_path)

    cap = cv2.VideoCapture(input_path)

    if not cap.isOpened():
        raise ValueError("Could not open input video.")

    fps = cap.get(cv2.CAP_PROP_FPS) or 25

    if fps <= 0:
        fps = 25

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    if width <= 0 or height <= 0:
        cap.release()
        raise ValueError("Invalid video dimensions.")

    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    if heatmap_path is None:
        heatmap_path = str(
            output_file.with_name(output_file.stem + "_heatmap.png")
        )

    heatmap_file = Path(heatmap_path)
    heatmap_file.parent.mkdir(parents=True, exist_ok=True)

    writer = cv2.VideoWriter(
        str(output_file),
        cv2.VideoWriter_fourcc(*"mp4v"),
        fps,
        (width, height)
    )

    if not writer.isOpened():
        cap.release()
        raise RuntimeError("Could not create output video.")

    frame_count = 0
    last_reported_progress = -1

    total_detections = 0
    people_detected = 0
    balls_detected = 0
    player_positions_count = 0

    tracked_player_ids = set()
    player_detection_counts = defaultdict(int)
    player_trajectories = defaultdict(list)

    heatmap_accumulator = np.zeros(
        (height, width),
        dtype=np.float32
    )

    background = None

    print("Video processing started.")
    print("Total frames:", total_frames)
    print("Resolution:", width, "x", height)
    print("FPS:", fps)

    try:
        while True:

            success, frame = cap.read()

            if not success:
                break

            if background is None:
                background = frame.copy()

            results = model.track(
                source=frame,
                persist=True,
                tracker="bytetrack.yaml",
                conf=0.25,
                verbose=False
            )

            result = results[0]
            boxes = result.boxes

            annotated_frame = frame.copy()

            if boxes is not None and len(boxes) > 0:

                classes = boxes.cls.cpu().tolist()
                coordinates = boxes.xyxy.cpu().tolist()

                track_ids = (
                    boxes.id.int().cpu().tolist()
                    if boxes.id is not None
                    else [None] * len(classes)
                )

                total_detections += len(classes)

                for class_id, box, track_id in zip(
                    classes,
                    coordinates,
                    track_ids
                ):

                    class_id = int(class_id)
                    x1, y1, x2, y2 = map(int, box)

                    if class_id == 0:

                        people_detected += 1

                        if track_id is not None:
                            track_id = int(track_id)
                            tracked_player_ids.add(track_id)
                            player_detection_counts[track_id] += 1

                        x = max(0, min(width - 1, int((x1 + x2) / 2)))
                        y = max(0, min(height - 1, y2))

                        if track_id is not None:
                            player_trajectories[str(track_id)].append({
                                "frame": frame_count + 1,
                                "time_seconds": round(frame_count / fps, 3),
                                "x": x,
                                "y": y
                            })

                        cv2.circle(
                            heatmap_accumulator,
                            (x, y),
                            15,
                            1.0,
                            -1
                        )

                        player_positions_count += 1

                        cv2.rectangle(
                            annotated_frame,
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
                            annotated_frame,
                            label,
                            (x1, max(20, y1 - 10)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.6,
                            (0, 255, 0),
                            2
                        )

                    elif class_id == 32:

                        balls_detected += 1

                        cv2.rectangle(
                            annotated_frame,
                            (x1, y1),
                            (x2, y2),
                            (0, 165, 255),
                            2
                        )

                        cv2.putText(
                            annotated_frame,
                            "Sports Ball",
                            (x1, max(20, y1 - 10)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.6,
                            (0, 165, 255),
                            2
                        )

            writer.write(annotated_frame)
            frame_count += 1

            if progress_callback and total_frames > 0:

                progress = min(
                    99,
                    int(frame_count * 100 / total_frames)
                )

                if progress != last_reported_progress:
                    progress_callback(progress)
                    last_reported_progress = progress

            if frame_count % 25 == 0:
                print(
                    f"Processed {frame_count}/{total_frames} frames"
                )

    finally:
        cap.release()
        writer.release()

    print("Frame processing finished:", frame_count)

    if frame_count == 0 or background is None:
        raise RuntimeError("No video frames were processed.")

    if not output_file.is_file() or output_file.stat().st_size == 0:
        raise RuntimeError("Processed video was not saved.")

    print("Generating heatmap...")

    generate_heatmap(
        heatmap_accumulator,
        background,
        str(heatmap_file)
    )

    print("Saving player trajectories...")

    trajectory_path, trajectory_points_count = (
        save_player_trajectories(
            output_file,
            player_trajectories,
            fps,
            width,
            height
        )
    )

    print("Converting output to H264...")

    convert_to_h264(str(output_file))

    tracking_counts = {
        str(track_id): int(count)
        for track_id, count in player_detection_counts.items()
    }

    if progress_callback:
        progress_callback(100)

    print("========== ANALYSIS COMPLETED ==========")

    return {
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
