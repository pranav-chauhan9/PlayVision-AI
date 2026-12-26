
import uuid
import asyncio
import traceback

from pathlib import Path
from datetime import datetime, timezone

from fastapi import (
    FastAPI,
    UploadFile,
    File,
    HTTPException,
    BackgroundTasks
)

from fastapi.middleware.cors import CORSMiddleware

from fastapi.responses import (
    FileResponse,
    RedirectResponse,
    Response
)

from app.core.config import settings
from app import database

from app.storage import (
    upload_file_to_b2,
    download_file_from_b2,
    generate_presigned_url,
    get_file_content_from_b2
)

from app.services.analysis import (
    inspect_video,
    model_status,
    detect_video
)


# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

app = FastAPI(
    title="PlayVision AI API",
    version="0.8.1",
    description=(
        "Sports Video Analytics API with YOLO, "
        "ByteTrack, Heatmaps, Player Trajectories "
        "and Backblaze B2 Storage"
    )
)


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://playvision-ai-portfolio.vercel.app"
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# --------------------------------------------------
# STORAGE HELPERS
# --------------------------------------------------

def get_video_extension(filename: str) -> str:

    suffix = Path(filename).suffix.lower()

    allowed = {
        ".mp4",
        ".avi",
        ".mov",
        ".mkv"
    }

    if suffix not in allowed:

        raise HTTPException(
            status_code=400,
            detail=(
                "Unsupported format. "
                "Upload MP4, AVI, MOV or MKV."
            )
        )

    return suffix


def create_storage_path(
    video_id: str,
    suffix: str
) -> Path:

    directory = Path(settings.upload_dir)

    directory.mkdir(
        parents=True,
        exist_ok=True
    )

    return directory / f"{video_id}{suffix}"


async def create_private_url(
    object_key: str
):

    """Generate a temporary private B2 download URL."""

    try:

        return await asyncio.to_thread(
            generate_presigned_url,
            object_key,
            3600
        )

    except Exception as exc:

        print(
            f"B2 URL ERROR: {exc}",
            flush=True
        )

        raise HTTPException(
            status_code=502,
            detail="Unable to access stored file."
        )


# --------------------------------------------------
# STARTUP AND SHUTDOWN
# --------------------------------------------------

@app.on_event("startup")
async def startup():

    Path(settings.upload_dir).mkdir(
        parents=True,
        exist_ok=True
    )

    await database.connect_db()

    print(
        "[STARTUP] PlayVision AI backend started.",
        flush=True
    )


@app.on_event("shutdown")
async def shutdown():

    print(
        "[SHUTDOWN] Closing database connection.",
        flush=True
    )

    await database.close_db()


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/api/health")
async def health():

    return {
        "status": "ok",
        "database_connected": database.db is not None,
        "storage": "backblaze_b2"
    }


# --------------------------------------------------
# YOLO MODEL STATUS
# --------------------------------------------------

@app.get("/api/model/status")
async def get_model_status():

    ready, message = model_status()

    return {
        "configured": ready,
        "message": message
    }


# --------------------------------------------------
# VIDEO UPLOAD
# --------------------------------------------------

@app.post("/api/videos/upload")
async def upload_video(
    file: UploadFile = File(...)
):

    if database.db is None:

        raise HTTPException(
            status_code=503,
            detail="MongoDB is not connected."
        )

    original_filename = (
        file.filename or "video.mp4"
    )

    suffix = get_video_extension(
        original_filename
    )

    video_id = str(uuid.uuid4())

    destination = create_storage_path(
        video_id,
        suffix
    )

    original_b2_key = (
        f"videos/{video_id}/original{suffix}"
    )

    limit = (
        settings.max_upload_mb *
        1024 *
        1024
    )

    size = 0

    try:

        # Save incoming upload temporarily.
        with destination.open("wb") as out:

            while True:

                chunk = await file.read(
                    1024 * 1024
                )

                if not chunk:
                    break

                size += len(chunk)

                if size > limit:

                    raise HTTPException(
                        status_code=413,
                        detail=(
                            f"File exceeds "
                            f"{settings.max_upload_mb} MB limit."
                        )
                    )

                out.write(chunk)

        if size == 0:

            raise HTTPException(
                status_code=400,
                detail="Uploaded video is empty."
            )

        print(
            f"[UPLOAD] Validating video: {video_id}",
            flush=True
        )

        # Validate video.
        metadata = await asyncio.to_thread(
            inspect_video,
            str(destination)
        )

        print(
            f"[UPLOAD] Video validation successful: {video_id}",
            flush=True
        )

        # Upload original video to B2.
        await asyncio.to_thread(
            upload_file_to_b2,
            str(destination),
            original_b2_key
        )

        print(
            "[UPLOAD] Original video uploaded to B2:",
            original_b2_key,
            flush=True
        )

        record = {
            "_id": video_id,

            "filename": original_filename,

            "path": str(
                destination.resolve()
            ),

            "original_b2_key": original_b2_key,

            "status": "uploaded",

            "analysis_status": "not_started",

            "progress": 0,

            "upload_date": datetime.now(
                timezone.utc
            ),

            "file_size": size,

            "storage_provider": "backblaze_b2",

            **metadata
        }

        await database.db.videos.insert_one(
            record
        )

        print(
            f"[UPLOAD] MongoDB record created: {video_id}",
            flush=True
        )

    except HTTPException:

        destination.unlink(
            missing_ok=True
        )

        raise

    except Exception as exc:

        destination.unlink(
            missing_ok=True
        )

        print(
            f"[UPLOAD ERROR] {exc}",
            flush=True
        )

        traceback.print_exc()

        raise HTTPException(
            status_code=502,
            detail=(
                f"Video upload or B2 storage failed: {exc}"
            )
        )

    finally:

        await file.close()

    return {
        "id": video_id,
        "filename": original_filename,
        "status": "uploaded",
        "analysis_status": "not_started",
        "progress": 0,
        "metadata": metadata,
        "message": (
            "Video uploaded successfully to "
            "Backblaze storage."
        )
    }


# --------------------------------------------------
# BACKGROUND VIDEO ANALYSIS
# --------------------------------------------------

async def run_detection(
    video_id: str,
    input_path: str,
    output_path: str,
    heatmap_path: str
):

    print(
        f"[ANALYSIS] Background task started: {video_id}",
        flush=True
    )

    try:

        # Update MongoDB status.
        update_result = await database.db.videos.update_one(
            {"_id": video_id},
            {
                "$set": {
                    "analysis_status": "processing",
                    "progress": 0,
                    "analysis_started_at": (
                        datetime.now(timezone.utc)
                    )
                }
            }
        )

        if update_result.matched_count == 0:

            raise RuntimeError(
                f"Video record not found: {video_id}"
            )

        print(
            f"[ANALYSIS] MongoDB status set to processing: {video_id}",
            flush=True
        )

        loop = asyncio.get_running_loop()

        def report_progress(value: int):

            async def save_progress():

                await database.db.videos.update_one(
                    {"_id": video_id},
                    {
                        "$set": {
                            "progress": value
                        }
                    }
                )

            future = asyncio.run_coroutine_threadsafe(
                save_progress(),
                loop
            )

            future.result()

            print(
                f"[ANALYSIS] Progress {value}%: {video_id}",
                flush=True
            )

        # ------------------------------------------
        # YOLO AND BYTETRACK PROCESSING
        # ------------------------------------------

        print(
            f"[ANALYSIS DEBUG] Starting YOLO for video: {video_id}",
            flush=True
        )

        print(
            f"[ANALYSIS DEBUG] Input path: {input_path}",
            flush=True
        )

        print(
            f"[ANALYSIS DEBUG] Output path: {output_path}",
            flush=True
        )

        result = await asyncio.to_thread(
            detect_video,
            input_path,
            output_path,
            heatmap_path,
            report_progress
        )

        print(
            f"[ANALYSIS DEBUG] YOLO finished for video: {video_id}",
            flush=True
        )

        if not isinstance(result, dict):

            raise RuntimeError(
                "Video analysis returned an invalid result."
            )

        # ------------------------------------------
        # VERIFY OUTPUT FILES
        # ------------------------------------------

        if not Path(output_path).is_file():

            raise FileNotFoundError(
                "Processed video was not generated."
            )

        if not Path(heatmap_path).is_file():

            raise FileNotFoundError(
                "Heatmap was not generated."
            )

        print(
            f"[ANALYSIS] Output files verified: {video_id}",
            flush=True
        )

        # ------------------------------------------
        # UPLOAD PROCESSED VIDEO TO B2
        # ------------------------------------------

        output_b2_key = (
            f"videos/{video_id}/processed/detected.mp4"
        )

        print(
            f"[B2] Uploading processed video: {video_id}",
            flush=True
        )

        await asyncio.to_thread(
            upload_file_to_b2,
            output_path,
            output_b2_key
        )

        print(
            f"[B2] Processed video uploaded: {video_id}",
            flush=True
        )

        # ------------------------------------------
        # UPLOAD HEATMAP TO B2
        # ------------------------------------------

        heatmap_b2_key = (
            f"videos/{video_id}/processed/heatmap.png"
        )

        print(
            f"[B2] Uploading heatmap: {video_id}",
            flush=True
        )

        await asyncio.to_thread(
            upload_file_to_b2,
            heatmap_path,
            heatmap_b2_key
        )

        print(
            f"[B2] Heatmap uploaded: {video_id}",
            flush=True
        )

        # ------------------------------------------
        # UPLOAD TRAJECTORY JSON TO B2
        # ------------------------------------------

        trajectory_path = result.get(
            "trajectory_path"
        )

        trajectory_b2_key = None

        if trajectory_path:

            trajectory_file = Path(
                trajectory_path
            )

            if trajectory_file.is_file():

                trajectory_b2_key = (
                    f"videos/{video_id}/processed/trajectories.json"
                )

                print(
                    f"[B2] Uploading trajectory JSON: {video_id}",
                    flush=True
                )

                await asyncio.to_thread(
                    upload_file_to_b2,
                    str(trajectory_file),
                    trajectory_b2_key
                )

                result["trajectory_path"] = (
                    trajectory_b2_key
                )

                print(
                    f"[B2] Trajectory JSON uploaded: {video_id}",
                    flush=True
                )

            else:

                print(
                    "[WARNING] Trajectory file not found:",
                    trajectory_path,
                    flush=True
                )

                result["trajectory_path"] = None

        else:

            print(
                f"[WARNING] No trajectory path returned: {video_id}",
                flush=True
            )

        # ------------------------------------------
        # SAVE B2 OBJECT KEYS
        # ------------------------------------------

        result["output_b2_key"] = (
            output_b2_key
        )

        result["heatmap_b2_key"] = (
            heatmap_b2_key
        )

        result["trajectory_b2_key"] = (
            trajectory_b2_key
        )

        # ------------------------------------------
        # SAVE COMPLETED ANALYSIS TO MONGODB
        # ------------------------------------------

        print(
            f"[ANALYSIS] Saving completed result: {video_id}",
            flush=True
        )

        completion_result = await database.db.videos.update_one(
            {"_id": video_id},
            {
                "$set": {
                    "analysis_status": "completed",

                    "progress": 100,

                    "analysis_completed_at": (
                        datetime.now(timezone.utc)
                    ),

                    "analysis_result": result,

                    "output_b2_key": output_b2_key,

                    "heatmap_b2_key": heatmap_b2_key,

                    # Existing frontend compatibility.
                    "output_path": output_b2_key,

                    "heatmap_path": heatmap_b2_key,

                    "storage_provider": "backblaze_b2"
                },

                "$unset": {
                    "analysis_error": ""
                }
            }
        )

        if completion_result.matched_count == 0:

            raise RuntimeError(
                "Unable to save completed analysis to MongoDB."
            )

        print(
            f"[ANALYSIS COMPLETED] Video: {video_id}",
            flush=True
        )

    except Exception as exc:

        print(
            f"[ANALYSIS DEBUG] Exception type: {type(exc).__name__}",
            flush=True
        )

        print(
            f"[ANALYSIS ERROR] Video {video_id}: {exc}",
            flush=True
        )

        traceback.print_exc()

        try:

            await database.db.videos.update_one(
                {"_id": video_id},
                {
                    "$set": {
                        "analysis_status": "failed",

                        "analysis_error": str(exc),

                        "analysis_completed_at": (
                            datetime.now(timezone.utc)
                        )
                    }
                }
            )

            print(
                f"[ANALYSIS] Failure status saved: {video_id}",
                flush=True
            )

        except Exception as db_exc:

            print(
                f"[ANALYSIS ERROR] Could not save failure status: {db_exc}",
                flush=True
            )

            traceback.print_exc()


# --------------------------------------------------
# START VIDEO ANALYSIS
# --------------------------------------------------

@app.post("/api/analysis/{video_id}/start")
async def start_analysis(
    video_id: str,
    background_tasks: BackgroundTasks
):

    print(
        f"[START REQUEST] Received analysis request: {video_id}",
        flush=True
    )

    if database.db is None:

        raise HTTPException(
            status_code=503,
            detail="MongoDB is not connected."
        )

    record = await database.db.videos.find_one(
        {"_id": video_id}
    )

    if not record:

        print(
            f"[START ERROR] Video not found: {video_id}",
            flush=True
        )

        raise HTTPException(
            status_code=404,
            detail="Video not found."
        )

    current_status = record.get(
        "analysis_status",
        "not_started"
    )

    print(
        f"[START REQUEST] Current status: {current_status}",
        flush=True
    )

    if current_status in {
        "queued",
        "processing"
    }:

        raise HTTPException(
            status_code=409,
            detail="Analysis is already running."
        )

    ready, message = model_status()

    if not ready:

        print(
            f"[START ERROR] YOLO model unavailable: {message}",
            flush=True
        )

        raise HTTPException(
            status_code=503,
            detail=message
        )

    original_b2_key = record.get(
        "original_b2_key"
    )

    filename = record.get(
        "filename",
        "video.mp4"
    )

    suffix = Path(filename).suffix.lower()

    input_path = record.get("path")

    # ------------------------------------------
    # RECOVER ORIGINAL VIDEO FROM B2
    # ------------------------------------------

    if (
        not input_path
        or not Path(input_path).is_file()
    ):

        if not original_b2_key:

            raise HTTPException(
                status_code=404,
                detail={
                    "message": (
                        "Original video is unavailable. "
                        "This may be an older upload that "
                        "was not stored in Backblaze."
                    ),
                    "video_id": video_id
                }
            )

        destination = create_storage_path(
            video_id,
            suffix or ".mp4"
        )

        try:

            print(
                f"[B2] Recovering original video: {video_id}",
                flush=True
            )

            await asyncio.to_thread(
                download_file_from_b2,
                original_b2_key,
                str(destination)
            )

            input_path = str(
                destination.resolve()
            )

            await database.db.videos.update_one(
                {"_id": video_id},
                {
                    "$set": {
                        "path": input_path
                    }
                }
            )

            print(
                f"[B2] Original video recovered: {video_id}",
                flush=True
            )

        except Exception as exc:

            print(
                f"[B2 DOWNLOAD ERROR] {exc}",
                flush=True
            )

            traceback.print_exc()

            raise HTTPException(
                status_code=502,
                detail=(
                    "Unable to recover original video "
                    "from Backblaze."
                )
            )

    # ------------------------------------------
    # OUTPUT PATHS
    # ------------------------------------------

    output_path = str(
        Path(settings.upload_dir) /
        f"{video_id}_detected.mp4"
    )

    heatmap_path = str(
        Path(settings.upload_dir) /
        f"{video_id}_heatmap.png"
    )

    # ------------------------------------------
    # UPDATE STATUS
    # ------------------------------------------

    await database.db.videos.update_one(
        {"_id": video_id},
        {
            "$set": {
                "analysis_status": "queued",

                "progress": 0,

                "analysis_error": None
            },

            "$unset": {
                "analysis_result": "",

                "output_path": "",

                "heatmap_path": "",

                "output_b2_key": "",

                "heatmap_b2_key": "",

                "analysis_completed_at": ""
            }
        }
    )

    print(
        f"[START REQUEST] Analysis queued: {video_id}",
        flush=True
    )

    # ------------------------------------------
    # SCHEDULE BACKGROUND TASK
    # ------------------------------------------

    background_tasks.add_task(
        run_detection,
        video_id,
        input_path,
        output_path,
        heatmap_path
    )

    print(
        f"[START REQUEST] Background task scheduled: {video_id}",
        flush=True
    )

    return {
        "video_id": video_id,

        "analysis_status": "queued",

        "progress": 0,

        "message": (
            "YOLO detection, heatmap and "
            "player trajectory generation started."
        )
    }


# --------------------------------------------------
# ANALYSIS STATUS
# --------------------------------------------------

@app.get("/api/analysis/{video_id}/status")
async def get_analysis_status(video_id: str):

    if database.db is None:

        raise HTTPException(
            status_code=503,
            detail="MongoDB is not connected."
        )

    record = await database.db.videos.find_one(
        {"_id": video_id}
    )

    if not record:

        raise HTTPException(
            status_code=404,
            detail="Video not found."
        )

    completed = (
        record.get("analysis_status") == "completed"
    )

    analysis_result = (
        record.get("analysis_result") or {}
    )

    output_available = bool(
        record.get("output_b2_key")
        or record.get("output_path")
    )

    heatmap_available = bool(
        record.get("heatmap_b2_key")
        or record.get("heatmap_path")
    )

    trajectory_available = bool(
        analysis_result.get("trajectory_b2_key")
        or analysis_result.get("trajectory_path")
    )

    return {
        "video_id": video_id,

        "analysis_status": record.get(
            "analysis_status",
            "not_started"
        ),

        "progress": record.get("progress", 0),

        "analysis_result": analysis_result,

        "analysis_error": record.get(
            "analysis_error"
        ),

        "output_url": (
            f"/api/videos/{video_id}/output"
            if completed and output_available
            else None
        ),

        "heatmap_url": (
            f"/api/videos/{video_id}/heatmap"
            if completed and heatmap_available
            else None
        ),

        "trajectory_url": (
            f"/api/videos/{video_id}/trajectories"
            if completed and trajectory_available
            else None
        )
    }


# --------------------------------------------------
# PROCESSED VIDEO
# --------------------------------------------------

@app.get("/api/videos/{video_id}/output")
async def get_processed_video(video_id: str):

    if database.db is None:

        raise HTTPException(
            status_code=503,
            detail="MongoDB is not connected."
        )

    record = await database.db.videos.find_one(
        {"_id": video_id}
    )

    if not record:

        raise HTTPException(
            status_code=404,
            detail="Video not found."
        )

    output_b2_key = record.get(
        "output_b2_key"
    )

    if output_b2_key:

        url = await create_private_url(
            output_b2_key
        )

        return RedirectResponse(
            url=url,
            status_code=307
        )

    # Backward compatibility for old local files.
    output_path = record.get("output_path")

    if output_path:

        video_file = Path(output_path)

        if video_file.is_file():

            return FileResponse(
                path=str(video_file),
                media_type="video/mp4",
                headers={
                    "Content-Disposition": "inline"
                }
            )

    raise HTTPException(
        status_code=404,
        detail="Processed video not available."
    )


# --------------------------------------------------
# PLAYER HEATMAP
# --------------------------------------------------

@app.get("/api/videos/{video_id}/heatmap")
async def get_video_heatmap(video_id: str):

    if database.db is None:

        raise HTTPException(
            status_code=503,
            detail="MongoDB is not connected."
        )

    record = await database.db.videos.find_one(
        {"_id": video_id}
    )

    if not record:

        raise HTTPException(
            status_code=404,
            detail="Video not found."
        )

    heatmap_b2_key = record.get(
        "heatmap_b2_key"
    )

    if heatmap_b2_key:

        url = await create_private_url(
            heatmap_b2_key
        )

        return RedirectResponse(
            url=url,
            status_code=307
        )

    # Backward compatibility.
    heatmap_path = record.get("heatmap_path")

    if heatmap_path:

        heatmap_file = Path(heatmap_path)

        if heatmap_file.is_file():

            return FileResponse(
                path=str(heatmap_file),
                media_type="image/png",
                headers={
                    "Content-Disposition": "inline"
                }
            )

    raise HTTPException(
        status_code=404,
        detail="Heatmap not available."
    )


# --------------------------------------------------
# PLAYER MOVEMENT TRAJECTORIES
# --------------------------------------------------

@app.get("/api/videos/{video_id}/trajectories")
async def get_player_trajectories(video_id: str):

    if database.db is None:

        raise HTTPException(
            status_code=503,
            detail="MongoDB is not connected."
        )

    record = await database.db.videos.find_one(
        {"_id": video_id}
    )

    if not record:

        raise HTTPException(
            status_code=404,
            detail="Video not found."
        )

    if record.get("analysis_status") != "completed":

        raise HTTPException(
            status_code=409,
            detail="Video analysis is not completed."
        )

    analysis_result = (
        record.get("analysis_result") or {}
    )

    trajectory_b2_key = analysis_result.get(
        "trajectory_b2_key"
    )

    # ------------------------------------------
    # READ JSON DIRECTLY FROM PRIVATE B2
    # ------------------------------------------

    if trajectory_b2_key:

        try:

            trajectory_content = await asyncio.to_thread(
                get_file_content_from_b2,
                trajectory_b2_key
            )

            print(
                "[B2] Trajectory JSON retrieved:",
                video_id,
                flush=True
            )

            return Response(
                content=trajectory_content,
                media_type="application/json",
                headers={
                    "Cache-Control": "no-store"
                }
            )

        except Exception as exc:

            print(
                f"[B2 TRAJECTORY ERROR] {exc}",
                flush=True
            )

            traceback.print_exc()

            raise HTTPException(
                status_code=502,
                detail=(
                    "Unable to retrieve trajectory "
                    "data from storage."
                )
            )

    # ------------------------------------------
    # BACKWARD COMPATIBILITY FOR LOCAL FILES
    # ------------------------------------------

    trajectory_path = analysis_result.get(
        "trajectory_path"
    )

    if trajectory_path:

        trajectory_file = Path(
            trajectory_path
        )

        if trajectory_file.is_file():

            return FileResponse(
                path=str(trajectory_file),
                media_type="application/json",
                headers={
                    "Content-Disposition": "inline"
                }
            )

    raise HTTPException(
        status_code=404,
        detail=(
            "Trajectory data not available. "
            "Analyze this video again."
        )
    )


# --------------------------------------------------
# LIST UPLOADED VIDEOS
# --------------------------------------------------

@app.get("/api/videos")
async def list_videos():

    if database.db is None:

        raise HTTPException(
            status_code=503,
            detail="MongoDB is not connected."
        )

    cursor = (
        database.db.videos
        .find(
            {},
            {
                "path": 0,
                "output_path": 0,
                "heatmap_path": 0,
                "original_b2_key": 0,
                "output_b2_key": 0,
                "heatmap_b2_key": 0
            }
        )
        .sort(
            "upload_date",
            -1
        )
        .limit(50)
    )

    rows = await cursor.to_list(
        length=50
    )

    for row in rows:

        row["id"] = row.pop("_id")

        row.setdefault(
            "progress",
            0
        )

    return rows
