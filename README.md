
# PlayVision AI
### AI-Powered Sports Analytics & Player Tracking System

**See the Game. Understand the Play.**

PlayVision AI is an intelligent sports video analytics platform that uses computer vision and deep learning to analyze sports footage. It combines YOLO-based object detection, ByteTrack tracking, and visual analytics to help users understand player movements and match activity.

---

## 📸 Application Screenshots

### Dashboard
![PlayVision AI Dashboard](docs/screenshots/Dashboard.png)

### Video Analysis
![Video Analysis](docs/screenshots/Video-Analysis.png)

### Player Tracking
![Player Tracking](docs/screenshots/Player-Tracking.png)

### Heatmap Analysis
![Heatmap Analysis](docs/screenshots/Heatmap.png)

---

## 🚀 Features

- **Video Upload:** Upload sports videos for analysis.
- **Object Detection:** Detect players and relevant objects using YOLO.
- **Player Tracking:** Track detected players across video frames using ByteTrack.
- **Player Trajectories:** Visualize recorded player movement data.
- **Heatmap Generation:** Generate visual representations of player activity.
- **Analytics Dashboard:** View video analysis information and results.
- **Match History:** Access previously uploaded and processed videos.

*Feature availability depends on the current implementation and analysis results.*

---

## 🛠️ Technology Stack

| Component | Technologies |
|---|---|
| Frontend | React, Vite, JavaScript |
| Styling | CSS, Tailwind CSS |
| Backend | Python, FastAPI |
| Object Detection | YOLO |
| Object Tracking | ByteTrack |
| Computer Vision | OpenCV |
| Data Processing | NumPy, Pandas |
| Database | MongoDB Atlas |
| API Communication | Axios |
| Visualization | Recharts |

---

## 🏗️ System Architecture

PlayVision AI follows a frontend-backend architecture.

```text
                  USER
                    |
                    v
            REACT + VITE
              FRONTEND
                    |
                    v
             FASTAPI SERVER
                    |
          +---------+---------+
          |                   |
          v                   v
     VIDEO UPLOAD        MONGODB ATLAS
          |
          v
     YOLO DETECTION
          |
          v
    BYTETRACK TRACKING
          |
          v
    PLAYER ANALYTICS
          |
       +--+---------+
       |            |
       v            v
   TRAJECTORIES   HEATMAPS
       |            |
       +------+-----+
              |
              v
       ANALYSIS RESULTS
              |
              v
        REACT DASHBOARD
```

---

## 📂 Project Structure

```text
PlayVision-AI/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── routes/
│   │   ├── services/
│   │   └── ...
│   │
│   ├── uploads/
│   ├── .env.example
│   ├── requirements.txt
│   └── requirements-ai.txt
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── ...
│   │
│   ├── public/
│   ├── package.json
│   └── ...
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

### 1. Clone the Repository

```bash
git clone https://github.com/pranav-chauhan9/PlayVision-AI.git
```

```bash
cd PlayVision-AI
```

### 2. Backend Setup

```bash
cd backend
```

Create a Python virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\activate
```

Install backend dependencies:

```bash
pip install -r requirements.txt
```

Install additional AI dependencies if required:

```bash
pip install -r requirements-ai.txt
```

### 3. Configure Environment Variables

Create your local `.env` file:

```powershell
Copy-Item .env.example .env
```

Configure the required database connection and other settings in `.env`.

**Important:** Never upload your actual `.env` file, database credentials, or private API keys to GitHub.

### 4. Start the Backend

From the `backend` directory:

```bash
uvicorn app.main:app --reload
```

Backend address:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

### 5. Frontend Setup

Open a second terminal:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Start the frontend:

```bash
npm run dev
```

Open the local URL displayed in the terminal, usually:

```text
http://localhost:5173
```

---

## 🎯 Supported Video Formats

- MP4
- AVI
- MOV
- MKV

Video processing depends on the configured backend environment and available model weights.

---

## 🔬 Core Technologies

### YOLO
Used for detecting players and relevant objects in sports videos.

### ByteTrack
Used to associate detections across video frames and maintain tracking identities.

### OpenCV
Used for video reading, frame processing, and computer vision operations.

### FastAPI
Provides backend APIs for video uploads, processing, and analysis results.

### MongoDB Atlas
Provides cloud database storage for application data.

---

## 🗺️ Future Improvements

- Advanced tactical analysis
- Player performance comparison
- Improved player movement analytics
- Team formation analysis
- Advanced match statistics
- Enhanced real-time analytics

---

## 👨‍💻 Author

**Pranav Chauhan**

B.Tech – Computer Science and Engineering

GitHub: [@pranav-chauhan9](https://github.com/pranav-chauhan9)

Project Repository: [PlayVision AI](https://github.com/pranav-chauhan9/PlayVision-AI)

---

## ⭐ Support

If you find this project interesting, consider giving the repository a star on GitHub!

**PlayVision AI — See the Game. Understand the Play.**
