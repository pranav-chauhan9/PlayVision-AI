# PlayVision AI
AI-powered sports video analytics starter.

## Requirements
- Node.js 20+
- Python 3.10+
- MongoDB (optional for local demo; configure `MONGODB_URI` to enable persistence)

## Run backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
API docs: http://127.0.0.1:8000/docs

## Run frontend
```bash
cd frontend
npm install
npm run dev
```
Open the Vite URL shown in the terminal. The frontend expects the API at `http://127.0.0.1:8000`.

## AI model setup
The backend supports optional YOLO inference. Install the `ai` dependencies with:
```bash
pip install -r requirements-ai.txt
```
Set `YOLO_MODEL_PATH` to a compatible model file. A standard COCO model can detect people, but sports-ball detection quality may require a sports-trained model. Until a model is configured, uploads are stored and analysis status clearly reports that AI inference is not configured; no synthetic analytics are generated.

## Notes
- This is a runnable MVP foundation, not a claim that every advanced analytics feature is already complete.
- Speed in km/h requires camera calibration / field mapping. Without calibration, only image-plane movement can be estimated.
- Configure secrets through environment variables. Never commit `.env` files or model weights.
