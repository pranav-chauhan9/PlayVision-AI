
import os
import cv2
import json
import numpy as np
import subprocess
import imageio_ffmpeg

from pathlib import Path
from typing import Callable
from collections import defaultdict
from ultralytics import YOLO
from app.core.config import settings


# --------------------------------------------------
# VIDEO METADATA
# --------------------------------------------------

def inspect_video(path: str) -> dict:
    """Read basic metadata from an uploaded video."""

    cap = cv2.VideoCapture(path)

    if not cap.isOpened():
        raise ValueError(
            "The uploaded file could not be opened as a video."
        )

    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 0
        frames = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

    finally:
        cap.release()

    duration = frames / fps if fps > 0 else None

    return {
        "fps": float(fps),
        "frame_count": int(frames),
        "width": width,
        "height": height,
        "duration_seconds": duration
    }


# --------------------------------------------------
# YOLO MODEL STATUS
# --------------------------------------------------

def model_status() -> tuple[bool, str]:
    """Check whether the configured YOLO model can be loaded."""

    if not settings.yolo_model_path:
        return False, "YOLO_MODEL_PATH is not configured."

    if not os.path.isfile(settings.yolo_model_path):
        return False, "Configured YOLO model file was not found."

    try:
        YOLO(settings.yolo_model_path)
        return True, "YOLO model loaded successfully."

    except Exception as exc:
        return False, f"YOLO could not be loaded: {exc}"


# --------------------------------------------------
# HEATMAP GENERATION
# --------------------------------------------------

def generate_heatmap(
    accumulator: np.ndarray,
    background: np.ndarray,
    output_path: str
) -> None:
    """Generate a player-density heatmap."""

    Path(output_path).parent.mkdir(
        parents=True,
        exist_ok=True
    )

    if accumulator.shape != background.shape[:2]:
        raise ValueError(
            "Heatmap and background dimensions do not match."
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

    success = cv2.imwrite(
        output_path,
        result
    )

    if not success or not os.path.isfile(output_path):
        raise RuntimeError(
            "Could not save heatmap image."
        )


# --------------------------------------------------
# H.264 VIDEO CONVERSION
# --------------------------------------------------

def convert_to_h264(video_path: str) -> None:
    """
    Convert processed video to browser-compatible H.264 MP4.

    Replace the original only after successful conversion
    and complete decoding verification.
    """

    output_file = Path(video_path)

    if not output_file.is_file():
        raise FileNotFoundError(
            f"Video for conversion not found: {video_path}"
        )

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

        if (
            not h264_file.is_file()
            or h264_file.stat().st_size == 0
        ):
            raise RuntimeError(
                "H.264 conversion produced an empty file."
            )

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
                "H.264 verification failed: "
                + verification.stderr
            )

        os.replace(
            h264_file,
            output_file
        )

        print(
            f"H.264 conversion successful: {output_file}"
        )

    finally:

        if h264_file.exists():
            h264_file.unlink()


# --------------------------------------------------
# PLAYER TRAJECTORY EXPORT
# --------------------------------------------------

def save_player_trajectories(
    output_file: Path,
    trajectories: dict,
    fps: float,
    width: int,
    height: int
) -> tuple[str, int]:
    """
    Save per-player frame positions to a JSON file.

    Each position contains:
    - Frame number
    - Timestamp
    - X coordinate
    - Y coordinate
    """

    trajectory_file = output_file.with_name(
        output_file.stem + "_trajectories.json"
    )

    temporary_file = trajectory_file.with_name(
        trajectory_file.name + ".tmp"
    )

    trajectory_data = {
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
                trajectory_data,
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

    trajectory_points_count = sum(
        len(points)
        for points in trajectories.values()
    )

    return (
        str(trajectory_file),
        trajectory_points_count
    )


# --------------------------------------------------
# YOLO DETECTION AND BYTE TRACK TRACKING
# --------------------------------------------------

def detect_video(
    input_path: str,
    output_path: str,
    heatmap_path: str | None = None,
    progress_callback: Callable[[int], None] | None = None
) -> dict:
    """
    Run YOLO detection with persistent ByteTrack IDs.

    Generates:
    - Annotated H.264 output video
    - Player-density heatmap
    - Player tracking statistics
    - Per-player movement trajectory JSON
    """

    # Check YOLO model.
    ready, message = model_status()

    if not ready:
        raise RuntimeError(message)

    if not os.path.isfile(input_path):
        raise FileNotFoundError(
            f"Input video not found: {input_path}"
        )

    model = YOLO(settings.yolo_model_path)

    # Open input video.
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
        cap.get(cv2.CAP_PROP_FRAME_WIDTH)
    )

    height = int(
        cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    )

    if width <= 0 or height <= 0:
        cap.release()

        raise ValueError(
            "Invalid video dimensions."
        )

    # Prepare output directory.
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

    # Create temporary OpenCV video.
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

    # Processing counters.
    frame_count = 0
    last_reported_progress = -1

    total_detections = 0
    people_detected = 0
    balls_detected = 0
    player_positions_count = 0

    tracked_player_ids = set()

    player_detection_counts = defaultdict(int)

    # NEW: Store player positions across frames.
    player_trajectories = defaultdict(list)

    # Heatmap accumulator.
    heatmap_accumulator = np.zeros(
        (height, width),
        dtype=np.float32
    )

    background = None

    try:

        while True:

            success, frame = cap.read()

            if not success:
                break

            if background is None:
                background = frame.copy()

            # YOLO detection with persistent ByteTrack.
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

                coordinates = (
                    boxes.xyxy.cpu().tolist()
                )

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

                    x1, y1, x2, y2 = map(
                        int,
                        box
                    )

                    # COCO class 0 = person.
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

                        # Estimate player position
                        # using the bottom-center of the box.
                        x = int((x1 + x2) / 2)
                        y = int(y2)

                        x = max(
                            0,
                            min(width - 1, x)
                        )

                        y = max(
                            0,
                            min(height - 1, y)
                        )

                        # NEW: Save trajectory point.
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

                        # Update heatmap.
                        cv2.circle(
                            heatmap_accumulator,
                            (x, y),
                            15,
                            1.0,
                            -1
                        )

                        player_positions_count += 1

                        # Draw player bounding box.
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

                    # COCO class 32 = sports ball.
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

            # Write annotated frame.
            writer.write(annotated_frame)

            frame_count += 1

            # Report processing progress.
            if progress_callback and total_frames > 0:

                progress = min(
                    99,
                    int(
                        (frame_count / total_frames) * 100
                    )
                )

                if progress != last_reported_progress:

                    progress_callback(progress)

                    last_reported_progress = progress

    finally:

        cap.release()
        writer.release()

    # Validate processed frames.
    if frame_count == 0 or background is None:
        raise RuntimeError(
            "No video frames were processed."
        )

    if (
        not output_file.is_file()
        or output_file.stat().st_size == 0
    ):
        raise RuntimeError(
            "Processed video was not saved correctly."
        )

    # Generate player heatmap.
    generate_heatmap(
        heatmap_accumulator,
        background,
        str(heatmap_file)
    )

    # NEW: Save trajectory data.
    trajectory_path, trajectory_points_count = (
        save_player_trajectories(
            output_file=output_file,
            trajectories=player_trajectories,
            fps=fps,
            width=width,
            height=height
        )
    )

    # Convert output to H.264 and verify it.
    convert_to_h264(
        str(output_file)
    )

    # Prepare tracking statistics.
    tracking_counts = {
        str(track_id): int(count)
        for track_id, count in player_detection_counts.items()
    }

    if progress_callback:
        progress_callback(100)

    # Return analysis results.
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
