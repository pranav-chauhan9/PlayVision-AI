
# PlayVision AI
### AI-Powered Sports Analytics & Player Tracking System

**See the Game. Understand the Play.**

PlayVision AI is a sports video analytics platform designed to process match footage using computer vision and deep learning. It provides a foundation for player detection, tracking, trajectory visualization, and match analysis.

## Key Features

- Video upload and processing
- Player detection using YOLO
- Object tracking with ByteTrack
- Player trajectory visualization
- Player heatmap generation
- Video-based analytics dashboard
- REST API powered by FastAPI

> Feature availability depends on the backend implementation and configured AI model.

## Technology Stack

### Frontend
- React.js
- Vite
- Tailwind CSS
- Recharts
- Axios
- Lucide React

### Backend
- Python
- FastAPI
- Uvicorn
- OpenCV
- PyTorch
- Ultralytics YOLO
- ByteTrack

### Database
- MongoDB
- Motor / PyMongo

## Project Structure

```text
PlayVision-AI/
├── backend/
│   ├── app/
│   │   ├── core/
│   │   ├── services/
│   │   ├── database.py
│   │   ├── main.py
│   │   └── schemas.py
│   ├── requirements.txt
│   └── requirements-ai.txt
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── PlayerComparison.jsx
│   │   ├── PlayerHeatmap.jsx
│   │   ├── TrajectoryViewer.jsx
│   │   ├── main.jsx
│   │   └── style.css
│   ├── package.json
│   └── vite.config.js
│
├── .gitignore
└── README.md
```

## Installation & Setup

### Prerequisites
- Python 3.10+
- Node.js 20+
- MongoDB (if database persistence is enabled)

### 1. Clone Repository

```bash
git clone https://github.com/pranav-chauhan9/PlayVision-AI.git
cd PlayVision-AI
```

### 2. Backend Setup

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Configure your environment variables using `.env.example`.

Start the backend:

```bash
uvicorn app.main:app --reload
```

API documentation:

http://127.0.0.1:8000/docs

### 3. Frontend Setup

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the local Vite URL displayed in your terminal.

### 4. AI Model Setup

Install AI dependencies:

```bash
cd backend
pip install -r requirements-ai.txt
```

Configure `YOLO_MODEL_PATH` with the path to your compatible model.

## Project Goals

- Improve sports video understanding using computer vision.
- Visualize player movement and trajectories.
- Build an interactive sports analytics dashboard.
- Explore AI-powered performance analysis.

## Current Development Status

PlayVision AI is under active development. Features and analytics are being implemented and tested incrementally.

## Future Improvements

- Advanced player statistics
- Team formation analysis
- Improved ball tracking
- Tactical analysis
- Enhanced player comparison

## Author

**Pranav Chauhan**

GitHub: [@pranav-chauhan9](https://github.com/pranav-chauhan9)

---

If you find this project interesting, consider giving it a star!
