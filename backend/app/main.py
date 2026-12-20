
import uuid
import asyncio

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
from fastapi.responses import FileResponse

from app.core.config import settings
from app import database
from app.services.analysis import (
    inspect_video,
    model_status,
    detect_video
)


app = FastAPI(
    title="PlayVision AI API",
    version="0.7.0",
    description=(
        "Sports Video Analytics API with YOLO, "
        "ByteTrack, Heatmaps and Player Trajectories"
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
# STARTUP AND SHUTDOWN
# --------------------------------------------------

@app.on_event("startup")
async def startup():

    Path(settings.upload_dir).mkdir(
        parents=True,
        exist_ok=True
    )

    await database.connect_db()


@app.on_event("shutdown")
async def shutdown():

    await database.close_db()


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/api/health")
async def health():

    return {
        "status": "ok",
        "database_connected": database.db is not None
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
async def upload_video(file: UploadFile = File(...)):

    if database.db is None:
        raise HTTPException(
            status_code=503,
            detail="MongoDB is not connected."
        )

    allowed = {
        ".mp4",
        ".avi",
        ".mov",
        ".mkv"
    }

    original_filename = file.filename or "video.mp4"
    suffix = Path(original_filename).suffix.lower()

    if suffix not in allowed:
        raise HTTPException(
            status_code=400,
            detail="Unsupported format. Upload MP4, AVI, MOV or MKV."
        )

    video_id = str(uuid.uuid4())

    destination = (
        Path(settings.upload_dir) /
        f"{video_id}{suffix}"
    )

    # Ensure upload directory exists.
    destination.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    limit = settings.max_upload_mb * 1024 * 1024
    size = 0

    try:

        with destination.open("wb") as out:

            while True:

                chunk = await file.read(1024 * 1024)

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

        metadata = inspect_video(str(destination))

        print("\n========== VIDEO UPLOAD DEBUG ==========")
        print("VIDEO ID:", video_id)
        print("SAVED PATH:", destination.resolve())
        print("FILE EXISTS:", destination.is_file())
        print("FILE SIZE:", destination.stat().st_size)
        print("========================================\n")

    except HTTPException:

        destination.unlink(missing_ok=True)
        raise

    except Exception as exc:

        destination.unlink(missing_ok=True)

        raise HTTPException(
            status_code=400,
            detail=f"Video validation failed: {exc}"
        )

    finally:

        await file.close()

    record = {
        "_id": video_id,
        "filename": original_filename,
        "path": str(destination.resolve()),
        "status": "uploaded",
        "analysis_status": "not_started",
        "progress": 0,
        "upload_date": datetime.now(timezone.utc),
        **metadata
    }

    await database.db.videos.insert_one(record)

    return {
        "id": video_id,
        "filename": original_filename,
        "status": "uploaded",
        "analysis_status": "not_started",
        "progress": 0,
        "metadata": metadata,
        "message": "Video uploaded successfully."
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

    try:

        await database.db.videos.update_one(
            {"_id": video_id},
            {
                "$set": {
                    "analysis_status": "processing",
                    "progress": 0,
                    "analysis_started_at": datetime.now(timezone.utc)
                }
            }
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

        result = await asyncio.to_thread(
            detect_video,
            input_path,
            output_path,
            heatmap_path,
            report_progress
        )

        result["output_path"] = output_path
        result["heatmap_path"] = heatmap_path

        await database.db.videos.update_one(
            {"_id": video_id},
            {
                "$set": {
                    "analysis_status": "completed",
                    "progress": 100,
                    "analysis_completed_at": datetime.now(timezone.utc),
                    "analysis_result": result,
                    "output_path": output_path,
                    "heatmap_path": heatmap_path
                },
                "$unset": {
                    "analysis_error": ""
                }
            }
        )

    except Exception as exc:

        print(
            f"ANALYSIS ERROR for {video_id}: {exc}"
        )

        await database.db.videos.update_one(
            {"_id": video_id},
            {
                "$set": {
                    "analysis_status": "failed",
                    "analysis_error": str(exc),
                    "analysis_completed_at": datetime.now(timezone.utc)
                }
            }
        )


# --------------------------------------------------
# START VIDEO ANALYSIS
# --------------------------------------------------

@app.post("/api/analysis/{video_id}/start")
async def start_analysis(
    video_id: str,
    background_tasks: BackgroundTasks
):

    if database.db is None:
        raise HTTPException(
            status_code=503,
            detail="MongoDB is not connected."
        )

    record = await database.db.videos.find_one(
        {"_id": video_id}
    )

    print("\n========== VIDEO STORAGE DEBUG ==========")
    print("VIDEO ID:", video_id)
    print("RECORD FOUND:", record is not None)

    if not record:
        print("ERROR: MongoDB video record not found.")
        print("========================================\n")

        raise HTTPException(
            status_code=404,
            detail="Video not found."
        )

    input_path = record.get("path")

    print("STORED PATH:", input_path)
    print("CURRENT DIRECTORY:", Path.cwd())

    file_exists = (
        Path(input_path).is_file()
        if input_path
        else False
    )

    print("FILE EXISTS:", file_exists)

    if input_path:
        print(
            "RESOLVED PATH:",
            Path(input_path).resolve()
        )

    print("========================================\n")

    if not input_path or not file_exists:

        raise HTTPException(
            status_code=404,
            detail={
                "message": "Original video file not found.",
                "video_id": video_id,
                "stored_path": input_path,
                "current_directory": str(Path.cwd()),
                "file_exists": file_exists
            }
        )

    if record.get("analysis_status") in {
        "queued",
        "processing"
    }:
        raise HTTPException(
            status_code=409,
            detail="Analysis is already running."
        )

    ready, message = model_status()

    if not ready:
        raise HTTPException(
            status_code=503,
            detail=message
        )

    output_path = str(
        Path(settings.upload_dir) /
        f"{video_id}_detected.mp4"
    )

    heatmap_path = str(
        Path(settings.upload_dir) /
        f"{video_id}_heatmap.png"
    )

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
                "analysis_completed_at": ""
            }
        }
    )

    background_tasks.add_task(
        run_detection,
        video_id,
        input_path,
        output_path,
        heatmap_path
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

    analysis_result = record.get("analysis_result") or {}

    return {
        "video_id": video_id,
        "analysis_status": record.get(
            "analysis_status",
            "not_started"
        ),
        "progress": record.get("progress", 0),
        "analysis_result": analysis_result,
        "analysis_error": record.get("analysis_error"),

        "output_url": (
            f"/api/videos/{video_id}/output"
            if completed and record.get("output_path")
            else None
        ),

        "heatmap_url": (
            f"/api/videos/{video_id}/heatmap"
            if completed and record.get("heatmap_path")
            else None
        ),

        "trajectory_url": (
            f"/api/videos/{video_id}/trajectories"
            if completed and analysis_result.get("trajectory_path")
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

    output_path = record.get("output_path")

    if not output_path:
        raise HTTPException(
            status_code=404,
            detail="Processed video not available."
        )

    video_file = Path(output_path)

    if not video_file.is_file():
        raise HTTPException(
            status_code=404,
            detail="Processed video file not found."
        )

    return FileResponse(
        path=str(video_file),
        media_type="video/mp4",
        headers={
            "Content-Disposition": "inline"
        }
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

    heatmap_path = record.get("heatmap_path")

    if not heatmap_path:
        raise HTTPException(
            status_code=404,
            detail="Heatmap not available."
        )

    heatmap_file = Path(heatmap_path)

    if not heatmap_file.is_file():
        raise HTTPException(
            status_code=404,
            detail="Heatmap image file not found."
        )

    return FileResponse(
        path=str(heatmap_file),
        media_type="image/png",
        headers={
            "Content-Disposition": "inline"
        }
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

    analysis_result = record.get("analysis_result") or {}

    trajectory_path = analysis_result.get("trajectory_path")

    if not trajectory_path:
        raise HTTPException(
            status_code=404,
            detail=(
                "Trajectory data not available. "
                "Analyze this video again."
            )
        )

    trajectory_file = Path(trajectory_path)

    if not trajectory_file.is_file():
        raise HTTPException(
            status_code=404,
            detail=(
                "Trajectory JSON file not found. "
                "Analyze this video again."
            )
        )

    return FileResponse(
        path=str(trajectory_file),
        media_type="application/json",
        headers={
            "Content-Disposition": "inline"
        }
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
                "heatmap_path": 0
            }
        )
        .sort("upload_date", -1)
        .limit(50)
    )

    rows = await cursor.to_list(length=50)

    for row in rows:

        row["id"] = row.pop("_id")

        row.setdefault("progress", 0)

    return rows
