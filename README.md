
# PlayVision AI ⚽

### AI-Powered Sports Analytics & Player Tracking System

**See the Game. Understand the Play.**

PlayVision AI is an intelligent sports video analytics platform that uses deep learning and computer vision to analyze sports footage, detect players, track their movements, and visualize match activity.

---

## 📸 Application Screenshots

### Dashboard
![Dashboard](docs/screenshots/Dashboard.png)

### Video Analysis
![Video Analysis](docs/screenshots/Video-Analysis.png)

### Player Tracking
![Player Tracking](docs/screenshots/Player-Tracking.png)

### Player Heatmap
![Heatmap](docs/screenshots/Heatmap.png)

---

## ✨ Features

- Sports video upload and processing
- Player detection using YOLO
- Object tracking using ByteTrack
- Player trajectory visualization
- Player heatmap generation
- Interactive analytics dashboard
- REST API using FastAPI
- MongoDB database integration

---

## 🛠️ Technology Stack

**Frontend**
- React.js
- Vite
- Tailwind CSS
- Recharts
- Axios
- Lucide React

**Backend**
- Python
- FastAPI
- Uvicorn
- OpenCV
- PyTorch
- Ultralytics YOLO
- ByteTrack

**Database**
- MongoDB
- Motor / PyMongo

---

## 🏗️ System Architecture

```text
             SPORTS VIDEO
                   |
                   v
             REACT FRONTEND
                   |
                   v
                FASTAPI
                   |
                   v
           VIDEO PROCESSING
                   |
                   v
              YOLO MODEL
           Object Detection
                   |
                   v
               BYTETRACK
            Object Tracking
                   |
                   v
            ANALYTICS ENGINE
                   |
          +--------+--------+
          |        |        |
          v        v        v
        Player  Trajectory  Heatmap
       Detection Tracking  Generation
          |        |        |
          +--------+--------+
                   |
                   v
                MONGODB
                   |
                   v
            ANALYTICS DASHBOARD
```

---

## 📂 Project Structure

```text
PlayVision-AI/
│
├── backend/
│   ├── app/
│   │   ├── core/
│   │   ├── services/
│   │   │   └── analysis.py
│   │   ├── __init__.py
│   │   ├── database.py
│   │   ├── main.py
│   │   └── schemas.py
│   ├── .env.example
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
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── postcss.config.js
│   ├── tailwind.config.js
│   └── vite.config.js
│
├── docs/
│   └── screenshots/
│       ├── Dashboard.png
│       ├── Video-Analysis.png
│       ├── Player-Tracking.png
│       └── Heatmap.png
│
├── .gitignore
└── README.md
```

---

## ⚙️ Installation and Setup

### Prerequisites

- Python 3.10+
- Node.js and npm
- MongoDB
- Git

### 1. Clone Repository

```bash
git clone https://github.com/pranav-chauhan9/PlayVision-AI.git

cd PlayVision-AI
```

### 2. Backend Setup

```powershell
cd backend

python -m venv .venv

.venv\Scripts\activate

pip install -r requirements.txt
```

### 3. Environment Configuration

Create your environment file:

```powershell
Copy-Item .env.example .env
```

Configure your MongoDB connection string and other required environment variables in `.env`.

Never upload actual credentials to GitHub.

### 4. Install AI Dependencies

```powershell
pip install -r requirements-ai.txt
```

Configure the YOLO model path according to your backend configuration.

Model weights are not included in this repository.

### 5. Start Backend

```powershell
uvicorn app.main:app --reload
```

Backend:

http://127.0.0.1:8000

API Documentation:

http://127.0.0.1:8000/docs

### 6. Frontend Setup

Open another terminal:

```powershell
cd frontend

npm install

npm run dev
```

Frontend:

http://localhost:5173

---

## 🔬 Core Technologies

### YOLO Object Detection
Used to detect players and relevant objects in sports footage.

### ByteTrack
Associates object detections across video frames to maintain tracking identities.

### OpenCV
Supports video processing, frame extraction, and computer vision operations.

### FastAPI
Provides backend REST API services.

### React
Powers the interactive dashboard and analytics interface.

---

## 🚀 Development Roadmap

| Feature | Status |
|---|---|
| React Dashboard | Implemented |
| Video Upload | Implemented |
| YOLO Detection | Implemented |
| ByteTrack Integration | Implemented |
| Player Trajectories | In Development |
| Player Heatmaps | Implemented |
| Player Comparison | In Development |
| Team Formation Analysis | Planned |
| Tactical Insights | Planned |

*Statuses should be updated as implementation and testing progress.*

---

## 🔮 Future Enhancements

- Advanced player performance metrics
- Improved ball tracking
- Team formation recognition
- Automated tactical insights
- Enhanced player comparison
- Detailed match statistics
- Improved tracking visualization

---

## 🎯 Project Objectives

1. Apply deep learning to sports video analysis.
2. Explore object detection and tracking.
3. Visualize player movement using computer vision.
4. Develop an interactive sports analytics platform.
5. Gain practical full-stack AI development experience.

---

## 👨‍💻 Author

**Pranav Chauhan**

B.Tech Computer Science & Engineering

GitHub: [@pranav-chauhan9](https://github.com/pranav-chauhan9)

Project: [PlayVision AI](https://github.com/pranav-chauhan9/PlayVision-AI)

---

## ⭐ Support

If you find PlayVision AI interesting, consider giving the repository a star!

Contributions, suggestions, and feedback are welcome.

---

**PlayVision AI — See the Game. Understand the Play.**
