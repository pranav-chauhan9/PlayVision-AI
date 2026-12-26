
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import axios from 'axios'
import {
  Activity, BarChart3, CircleHelp, Clock3, FileVideo, Goal,
  LayoutDashboard, Menu, Search, Settings, ShieldCheck,
  Upload, Users, Video, Zap, Play, Eye, RefreshCw,
  AlertCircle, X, Download
} from 'lucide-react'

import TrajectoryViewer from './TrajectoryViewer'

// ==========================================
// API CONFIGURATION
// ==========================================

const API = (
  import.meta.env.VITE_API_URL ||
  (import.meta.env.PROD
    ? 'https://playvision-ai-backend.onrender.com'
    : 'http://127.0.0.1:8000')
).replace(/\/$/, '')

const REQUEST_TIMEOUT = 20000
const MAX_FILE_SIZE = 500 * 1024 * 1024
const ALLOWED_EXTENSIONS = ['mp4', 'avi', 'mov', 'mkv']

const nav = [
  ['Overview', LayoutDashboard],
  ['Upload Match', Upload],
  ['Match Analysis', BarChart3],
  ['Player Tracking', Users],
  ['Heatmaps', Activity],
  ['Team Formation', Goal],
  ['Ball Tracking', Video],
  ['Match History', Clock3]
]

const VIDEO_STATUS = {
  not_started: 'Not started',
  queued: 'Queued',
  processing: 'Processing',
  completed: 'Completed',
  failed: 'Failed'
}

function getVideoId(video) {
  return video?.id || video?._id || ''
}

function getVideoUrl(videoId, endpoint) {
  return `${API}/api/videos/${encodeURIComponent(videoId)}/${endpoint}`
}

function getDetectionCount(value) {
  const count = Number(value)
  return Number.isFinite(count) ? count : 0
}

function getErrorMessage(error, fallback) {
  return (
    error?.response?.data?.detail ||
    error?.response?.data?.message ||
    error?.message ||
    fallback
  )
}

// ==========================================
// MAIN APPLICATION
// ==========================================

export default function App() {
  const [file, setFile] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [dragging, setDragging] = useState(false)
  const [message, setMessage] = useState('')
  const [messageError, setMessageError] = useState(false)

  const [videos, setVideos] = useState([])
  const [searchQuery, setSearchQuery] = useState('')

  const [health, setHealth] = useState('Checking backend...')
  const [model, setModel] = useState('Checking model...')
  const [modelReady, setModelReady] = useState(false)
  const [apiOnline, setApiOnline] = useState(false)
  const [checkingBackend, setCheckingBackend] = useState(false)

  const [activePage, setActivePage] = useState('Overview')
  const [mobileOpen, setMobileOpen] = useState(false)
  const [startingId, setStartingId] = useState(null)

  const [selectedVideo, setSelectedVideo] = useState(null)
  const [selectedTrackingVideo, setSelectedTrackingVideo] = useState(null)

  // Prevent overlapping refresh requests.
  const refreshInProgress = useRef(false)

  // ==========================================
  // FILTERED DATA
  // ==========================================

  const filteredVideos = useMemo(() => {
    const query = searchQuery.trim().toLowerCase()

    return videos.filter(video =>
      (video.filename || '').toLowerCase().includes(query)
    )
  }, [videos, searchQuery])

  const filteredCompleted = useMemo(
    () => filteredVideos.filter(
      video => video.analysis_status === 'completed'
    ),
    [filteredVideos]
  )

  const videosWithHeatmaps = useMemo(
    () => filteredVideos.filter(
      video => video.analysis_result?.heatmap_path
    ),
    [filteredVideos]
  )

  const peopleTotal = useMemo(
    () => filteredVideos.reduce(
      (sum, video) =>
        sum + getDetectionCount(
          video.analysis_result?.people_detections
        ),
      0
    ),
    [filteredVideos]
  )

  const ballTotal = useMemo(
    () => filteredVideos.reduce(
      (sum, video) =>
        sum + getDetectionCount(
          video.analysis_result?.sports_ball_detections
        ),
      0
    ),
    [filteredVideos]
  )

  // ==========================================
  // NAVIGATION
  // ==========================================

  function navigateTo(label) {
    setActivePage(label)
    setMobileOpen(false)
    setMessage('')
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  // ==========================================
  // BACKEND REFRESH
  // ==========================================

  const refresh = useCallback(async () => {
    if (refreshInProgress.current) return

    refreshInProgress.current = true
    setCheckingBackend(true)

    try {
      const results = await Promise.allSettled([
        axios.get(`${API}/api/health`, {
          timeout: REQUEST_TIMEOUT
        }),
        axios.get(`${API}/api/model/status`, {
          timeout: REQUEST_TIMEOUT
        }),
        axios.get(`${API}/api/videos`, {
          timeout: REQUEST_TIMEOUT
        })
      ])

      const [healthResult, modelResult, videosResult] = results

      // BACKEND HEALTH
      if (healthResult.status === 'fulfilled') {
        const healthData = healthResult.value.data

        if (healthData?.status === 'ok') {
          setApiOnline(true)

          setHealth(
            healthData.database_connected === true
              ? 'Database connected'
              : 'API online · database offline'
          )
        } else {
          setApiOnline(false)
          setHealth('Backend returned an unexpected response')
        }
      } else {
        console.error(
          'Backend health check failed:',
          healthResult.reason
        )

        setApiOnline(false)
        setHealth('Backend offline')
      }

      // YOLO MODEL STATUS
      if (modelResult.status === 'fulfilled') {
        const modelData = modelResult.value.data

        setModel(
          modelData?.message || 'YOLO model status received'
        )

        setModelReady(modelData?.configured === true)
      } else {
        console.error(
          'YOLO model check failed:',
          modelResult.reason
        )

        setModel('Unable to check YOLO model status')
        setModelReady(false)
      }

      // VIDEO LIST
      if (videosResult.status === 'fulfilled') {
        const videoData = videosResult.value.data

        if (Array.isArray(videoData)) {
          setVideos(videoData)
        } else {
          console.error('Videos API returned an invalid response:', videoData)
        }
      } else {
        console.error(
          'Could not load videos:',
          videosResult.reason
        )
      }
    } catch (error) {
      console.error('Backend refresh error:', error)

      setApiOnline(false)
      setHealth('Backend offline')
      setModel('Unable to check YOLO model status')
      setModelReady(false)
    } finally {
      refreshInProgress.current = false
      setCheckingBackend(false)
    }
  }, [])

  useEffect(() => {
    refresh()
  }, [refresh])

  // Refresh while analysis is running.
  useEffect(() => {
    const processing = videos.some(video =>
      ['queued', 'processing'].includes(video.analysis_status)
    )

    if (!processing) return

    const timer = setInterval(() => {
      refresh()
    }, 3000)

    return () => clearInterval(timer)
  }, [videos, refresh])

  // ==========================================
  // FILE VALIDATION
  // ==========================================

  function handleVideoSelection(selectedFile) {
    if (!selectedFile) return

    const extension = selectedFile.name
      .split('.')
      .pop()
      .toLowerCase()

    if (!ALLOWED_EXTENSIONS.includes(extension)) {
      setFile(null)
      setMessage('Unsupported format. Select MP4, AVI, MOV or MKV.')
      setMessageError(true)
      return
    }

    if (selectedFile.size > MAX_FILE_SIZE) {
      setFile(null)
      setMessage('Maximum file size is 500 MB.')
      setMessageError(true)
      return
    }

    if (selectedFile.size === 0) {
      setFile(null)
      setMessage('The selected file is empty.')
      setMessageError(true)
      return
    }

    setFile(selectedFile)
    setMessage('')
    setMessageError(false)
  }

  function handleDragOver(event) {
    event.preventDefault()
    if (!uploading) setDragging(true)
  }

  function handleDragLeave(event) {
    event.preventDefault()
    setDragging(false)
  }

  function handleDrop(event) {
    event.preventDefault()
    setDragging(false)

    if (uploading) return

    handleVideoSelection(event.dataTransfer.files?.[0])
  }

  // ==========================================
  // VIDEO UPLOAD
  // ==========================================

  async function upload(event) {
    event.preventDefault()

    if (!file) {
      setMessage('Please select a video first.')
      setMessageError(true)
      return
    }

    setUploading(true)
    setMessage('')
    setMessageError(false)

    const body = new FormData()
    body.append('file', file)

    try {
      const response = await axios.post(
        `${API}/api/videos/upload`,
        body,
        {
          timeout: 0
        }
      )

      const metadata = response.data?.metadata || {}

      setMessage(
        `Uploaded successfully: ${response.data?.filename || file.name} · ` +
        `${metadata.width || '?'} × ${metadata.height || '?'}`
      )

      setFile(null)

      const input = document.getElementById('video-file')
      if (input) input.value = ''

      await refresh()
    } catch (error) {
      console.error('Upload error:', error)

      setMessage(
        getErrorMessage(error, 'Upload failed. Check the backend.')
      )

      setMessageError(true)
    } finally {
      setUploading(false)
    }
  }

  // ==========================================
  // START VIDEO ANALYSIS
  // ==========================================

  async function startAnalysis(videoId) {
    if (!videoId) return

    setStartingId(videoId)
    setMessage('')
    setMessageError(false)

    try {
      const response = await axios.post(
        `${API}/api/analysis/${encodeURIComponent(videoId)}/start`,
        {},
        { timeout: REQUEST_TIMEOUT }
      )

      setMessage(
        response.data?.message || 'Analysis started.'
      )

      await refresh()
    } catch (error) {
      console.error('Analysis start error:', error)

      setMessage(
        getErrorMessage(error, 'Could not start analysis.')
      )

      setMessageError(true)
    } finally {
      setStartingId(null)
    }
  }

  // ==========================================
  // VIDEO ACTIONS
  // ==========================================

  function watchVideo(videoId) {
    setSelectedVideo(videoId)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  function closeVideo() {
    setSelectedVideo(null)
  }

  function viewHeatmap(videoId) {
    if (!videoId) return

    window.open(
      getVideoUrl(videoId, 'heatmap'),
      '_blank',
      'noopener,noreferrer'
    )
  }

  // ==========================================
  // UPLOAD SECTION
  // ==========================================

  function UploadSection() {
    return (
      <section className="panel upload-panel">
        <div className="panel-title">
          <div>
            <h3>Upload match footage</h3>
            <p>Add a sports video for AI-powered object detection.</p>
          </div>
          <span className="step">01 / INPUT</span>
        </div>

        <form
          className={`dropzone ${dragging ? 'dragging' : ''}`}
          onSubmit={upload}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
        >
          <input
            id="video-file"
            type="file"
            accept=".mp4,.avi,.mov,.mkv"
            disabled={uploading}
            onChange={event =>
              handleVideoSelection(event.target.files?.[0])
            }
          />

          <label htmlFor="video-file">
            <div className="upload-icon">
              <Upload size={23} />
            </div>

            <b>
              {dragging
                ? 'Release to add your video'
                : file
                  ? file.name
                  : 'Drop your match video here'}
            </b>

            <span>
              {file
                ? `${(file.size / 1024 / 1024).toFixed(1)} MB · Ready to upload`
                : 'or click to browse files'}
            </span>

            <small>MP4, AVI, MOV or MKV · Maximum 500 MB</small>
          </label>

          <button
            className="primary"
            type="submit"
            disabled={!file || uploading}
          >
            {uploading ? 'Uploading...' : 'Upload video'}
            <span>→</span>
          </button>
        </form>

        {message && (
          <div className={`notice ${messageError ? 'error' : ''}`}>
            {message}
          </div>
        )}
      </section>
    )
  }

  // ==========================================
  // VIDEO TABLE
  // ==========================================

  function VideoTable({ items }) {
    if (!items.length) {
      return (
        <div className="empty">
          <div><FileVideo size={25} /></div>
          <b>No videos found</b>
          <span>
            {searchQuery
              ? 'Try another filename.'
              : 'Upload a match video to get started.'}
          </span>
        </div>
      )
    }

    return (
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>VIDEO</th>
              <th>UPLOAD</th>
              <th>ANALYSIS</th>
              <th>DETECTIONS</th>
              <th>ACTIONS</th>
            </tr>
          </thead>

          <tbody>
            {items.map(video => {
              const videoId = getVideoId(video)
              const status = video.analysis_status || 'not_started'
              const result = video.analysis_result || {}

              return (
                <tr key={videoId}>
                  <td>
                    <FileVideo size={17} />
                    {video.filename}
                  </td>

                  <td>
                    <span className="tag">
                      {video.status || 'Uploaded'}
                    </span>
                  </td>

                  <td className="analysis-cell">
                    <AnalysisStatus status={status} />
                    <ProgressBar
                      value={video.progress}
                      status={status}
                    />
                  </td>

                  <td>
                    {result.total_detections != null
                      ? `${result.total_detections} total`
                      : '—'}
                  </td>

                  <td>
                    <div className="action-buttons">
                      {(status === 'not_started' || status === 'failed') && (
                        <button
                          className="primary"
                          disabled={!modelReady || startingId === videoId}
                          onClick={() => startAnalysis(videoId)}
                        >
                          <Play size={14} />
                          {startingId === videoId
                            ? 'Starting...'
                            : 'Analyze'}
                        </button>
                      )}

                      {(status === 'queued' || status === 'processing') && (
                        <span className="processing-label">
                          Analysis running...
                        </span>
                      )}

                      {status === 'completed' && (
                        <button
                          className="outline"
                          onClick={() => watchVideo(videoId)}
                        >
                          <Eye size={14} />
                          Watch
                        </button>
                      )}

                      {result.heatmap_path && (
                        <button
                          className="outline"
                          onClick={() => viewHeatmap(videoId)}
                        >
                          <Activity size={14} />
                          Heatmap
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    )
  }

  // ==========================================
  // ANALYSIS RESULT CARDS
  // ==========================================

  function ResultCards({ items }) {
    if (!items.length) {
      return (
        <div className="empty">
          <div><BarChart3 size={25} /></div>
          <b>No analysis results found</b>
          <span>
            {searchQuery
              ? 'Try another filename.'
              : 'No completed video analyses are available yet.'}
          </span>
        </div>
      )
    }

    return (
      <div className="results-list">
        {items.map(video => {
          const videoId = getVideoId(video)
          const result = video.analysis_result || {}

          const people = getDetectionCount(result.people_detections)
          const ball = getDetectionCount(result.sports_ball_detections)
          const total = getDetectionCount(result.total_detections)

          return (
            <div className="result-item" key={videoId}>
              <div className="result-header">
                <div>
                  <b>{video.filename}</b>
                  <small>{result.frames_processed || 0} frames processed</small>
                </div>
                <span className="completed-badge">✓ Completed</span>
              </div>

              <div className="detection-grid">
                <div className="detection-card">
                  <Users size={18} />
                  <strong>{people.toLocaleString()}</strong>
                  <span>People</span>
                </div>

                <div className="detection-card">
                  <Activity size={18} />
                  <strong>{ball.toLocaleString()}</strong>
                  <span>Sports balls</span>
                </div>

                <div className="detection-card">
                  <BarChart3 size={18} />
                  <strong>{total.toLocaleString()}</strong>
                  <span>Total detections</span>
                </div>
              </div>

              <div className="action-buttons">
                <button
                  className="outline"
                  onClick={() => watchVideo(videoId)}
                >
                  <Play size={14} />
                  Watch video
                </button>

                {result.heatmap_path && (
                  <button
                    className="primary"
                    onClick={() => viewHeatmap(videoId)}
                  >
                    <Activity size={14} />
                    View heatmap
                  </button>
                )}
              </div>
            </div>
          )
        })}
      </div>
    )
  }

  // ==========================================
  // OVERVIEW PAGE
  // ==========================================

  function OverviewPage() {
    return (
      <>
        <section className="welcome">
          <div>
            <div className="eyebrow">
              <Zap size={14} />
              INTELLIGENCE, IN EVERY FRAME
            </div>

            <h1>
              See the game.
              <br />
              <em>Understand the play.</em>
            </h1>

            <p>
              Turn match footage into sports insights with computer vision.
            </p>
          </div>

          <div className="welcome-mark">
            <div className="orbit orbit-one" />
            <div className="orbit orbit-two" />
            <Activity size={66} />
            <span>AI</span>
          </div>
        </section>

        <div className="section-heading">
          <div>
            <h2>Performance overview</h2>
            <p>Your sports analytics workspace at a glance.</p>
          </div>

          <button
            className="outline"
            onClick={refresh}
            disabled={checkingBackend}
          >
            <RefreshCw size={15} />
            {checkingBackend ? 'Refreshing...' : 'Refresh data'}
          </button>
        </div>

        <section className="stats">
          <Stat
            icon={FileVideo}
            label="MATCH VIDEOS"
            value={videos.length.toString().padStart(2, '0')}
            note="Uploaded to workspace"
          />

          <Stat
            icon={Users}
            label="PEOPLE DETECTIONS"
            value={peopleTotal.toLocaleString()}
            note="Matching search results"
          />

          <Stat
            icon={Activity}
            label="BALL DETECTIONS"
            value={ballTotal.toLocaleString()}
            note="Matching search results"
          />

          <Stat
            icon={Clock3}
            label="COMPLETED ANALYSES"
            value={filteredCompleted.length.toString().padStart(2, '0')}
            note="Matching completed analyses"
          />
        </section>

        <section className="grid-main">
          <div className="panel">
            <div className="panel-title">
              <div>
                <h3>Quick actions</h3>
                <p>Choose what you want to do next.</p>
              </div>
            </div>

            <div className="quick-actions">
              <button
                className="primary"
                onClick={() => navigateTo('Upload Match')}
              >
                <Upload size={16} /> Upload Match
              </button>

              <button
                className="outline"
                onClick={() => navigateTo('Match Analysis')}
              >
                <BarChart3 size={16} /> View Analysis
              </button>

              <button
                className="outline"
                onClick={() => navigateTo('Match History')}
              >
                <Clock3 size={16} /> Match History
              </button>
            </div>
          </div>

          <div className="panel pipeline">
            <div className="panel-title">
              <div>
                <h3>Analysis pipeline</h3>
                <p>Current implementation status.</p>
              </div>
              <span className="step">AI ENGINE</span>
            </div>

            <div className="pipeline-list">
              <Pipeline
                n="01"
                title="Object detection"
                desc="YOLO · Players and ball"
                state={modelReady ? 'Model ready' : 'Model unavailable'}
              />

              <Pipeline
                n="02"
                title="Player tracking"
                desc="ByteTrack · Persistent IDs"
                state="Implemented"
              />

              <Pipeline
                n="03"
                title="Movement analytics"
                desc="Trajectory visualization"
                state="Trajectory viewer"
              />

              <Pipeline
                n="04"
                title="Tactical insights"
                desc="Formation · Team positioning"
                state="Not implemented"
              />
            </div>
          </div>
        </section>

        <section className="panel matches">
          <div className="panel-title">
            <div>
              <h3>Recent match uploads</h3>
              <p>Latest matching videos from your workspace.</p>
            </div>

            <button
              className="outline"
              onClick={() => navigateTo('Match History')}
            >
              View all
            </button>
          </div>

          {VideoTable({ items: filteredVideos.slice(0, 5) })}
        </section>
      </>
    )
  }

  // ==========================================
  // UPLOAD PAGE
  // ==========================================

  function UploadPage() {
    return (
      <>
        <PageHeading
          title="Upload Match"
          subtitle="Add match footage to your PlayVision workspace."
        />

        {UploadSection()}

        <div className="panel matches">
          <div className="panel-title">
            <div>
              <h3>Uploaded videos</h3>
              <p>Your existing match footage.</p>
            </div>
          </div>

          {VideoTable({ items: filteredVideos })}
        </div>
      </>
    )
  }

  // ==========================================
  // MATCH ANALYSIS PAGE
  // ==========================================

  function AnalysisPage() {
    return (
      <>
        <PageHeading
          title="Match Analysis"
          subtitle="YOLO object detection results from processed videos."
        />

        <section className="stats">
          <Stat
            icon={FileVideo}
            label="COMPLETED"
            value={filteredCompleted.length.toString()}
            note="Matching completed analyses"
          />

          <Stat
            icon={Users}
            label="PEOPLE"
            value={peopleTotal.toLocaleString()}
            note="Person detections"
          />

          <Stat
            icon={Activity}
            label="BALL"
            value={ballTotal.toLocaleString()}
            note="Sports ball detections"
          />

          <Stat
            icon={BarChart3}
            label="TOTAL VIDEOS"
            value={filteredVideos.length.toString()}
            note="Matching uploaded videos"
          />
        </section>

        <section className="panel matches">
          <div className="panel-title">
            <div>
              <h3>Detection results</h3>
              <p>Processed video summaries.</p>
            </div>

            <button
              className="outline"
              onClick={refresh}
              disabled={checkingBackend}
            >
              <RefreshCw size={14} />
              Refresh
            </button>
          </div>

          {ResultCards({ items: filteredCompleted })}
        </section>
      </>
    )
  }

  // ==========================================
  // PLAYER TRACKING PAGE
  // ==========================================

  function PlayerPage() {
    const trackedVideos = filteredCompleted.filter(video => {
      const counts =
        video.analysis_result?.player_tracking_counts || {}

      return Object.keys(counts).length > 0
    })

    const selectedMatch = videos.find(
      video => String(getVideoId(video)) === String(selectedTrackingVideo)
    )

    const trackingData =
      selectedMatch?.analysis_result?.player_tracking_counts || {}

    const playerEntries = Object.entries(trackingData)
      .sort((a, b) =>
        getDetectionCount(b[1]) - getDetectionCount(a[1])
      )

    const totalPlayers = playerEntries.length
    const totalFrames = Number(selectedMatch?.frame_count) || 0

    return (
      <>
        <PageHeading
          title="Player Tracking"
          subtitle="Explore individual player IDs, movement trajectories and tracking statistics using ByteTrack."
        />

        {!selectedTrackingVideo ? (
          <>
            <section className="stats">
              <Stat
                icon={Users}
                label="PERSON DETECTIONS"
                value={peopleTotal.toLocaleString()}
                note="YOLO person detections"
              />

              <Stat
                icon={Activity}
                label="TRACKED PLAYERS"
                value={trackedVideos.reduce(
                  (sum, video) =>
                    sum + getDetectionCount(
                      video.analysis_result?.unique_tracked_players
                    ),
                  0
                ).toLocaleString()}
                note="Across completed videos"
              />

              <Stat
                icon={FileVideo}
                label="TRACKED MATCHES"
                value={trackedVideos.length.toString()}
                note="Videos with tracking data"
              />
            </section>

            <div className="panel matches">
              <div className="panel-title">
                <div>
                  <h3>Available tracking sessions</h3>
                  <p>Select a match to explore its tracked players.</p>
                </div>

                <button
                  className="outline"
                  onClick={refresh}
                  disabled={checkingBackend}
                >
                  <RefreshCw size={14} />
                  Refresh
                </button>
              </div>

              {trackedVideos.length === 0 ? (
                <div className="empty">
                  <div><Users size={25} /></div>
                  <b>No tracking data available</b>
                  <span>
                    Complete video analysis with ByteTrack first.
                  </span>
                </div>
              ) : (
                <div className="results-list">
                  {trackedVideos.map(video => {
                    const videoId = getVideoId(video)
                    const result = video.analysis_result || {}

                    return (
                      <div className="result-item" key={videoId}>
                        <div className="result-header">
                          <div>
                            <b>{video.filename}</b>
                            <small>
                              {result.frames_processed || 0} frames processed
                            </small>
                          </div>

                          <span className="completed-badge">
                            ✓ Tracking available
                          </span>
                        </div>

                        <div className="detection-grid">
                          <div className="detection-card">
                            <Users size={18} />
                            <strong>
                              {result.unique_tracked_players || 0}
                            </strong>
                            <span>Unique players</span>
                          </div>

                          <div className="detection-card">
                            <Activity size={18} />
                            <strong>
                              {getDetectionCount(
                                result.player_positions_count
                              ).toLocaleString()}
                            </strong>
                            <span>Player detections</span>
                          </div>

                          <div className="detection-card">
                            <Video size={18} />
                            <strong>
                              {result.tracking_algorithm || 'Unknown'}
                            </strong>
                            <span>Algorithm</span>
                          </div>
                        </div>

                        <button
                          className="primary"
                          onClick={() => setSelectedTrackingVideo(videoId)}
                        >
                          <Eye size={15} />
                          View Player Tracking
                        </button>
                      </div>
                    )
                  })}
                </div>
              )}
            </div>
          </>
        ) : (
          <div className="panel matches">
            <div className="panel-title">
              <div>
                <h3>Individual Player Tracking</h3>
                <p>{selectedMatch?.filename || 'Selected match'}</p>
              </div>

              <button
                className="outline"
                onClick={() => setSelectedTrackingVideo(null)}
              >
                ← Back to matches
              </button>
            </div>

            {!selectedMatch ? (
              <div className="empty">
                <b>Selected video not found</b>
                <span>Refresh the video list or select another match.</span>
              </div>
            ) : totalPlayers === 0 ? (
              <div className="empty">
                <b>Tracking information unavailable</b>
                <span>No individual tracking records were found.</span>
              </div>
            ) : (
              <>
                <div className="detection-grid">
                  <div className="detection-card">
                    <Users size={18} />
                    <strong>{totalPlayers}</strong>
                    <span>Unique tracking IDs</span>
                  </div>

                  <div className="detection-card">
                    <Activity size={18} />
                    <strong>
                      {getDetectionCount(
                        selectedMatch.analysis_result?.player_positions_count
                      ).toLocaleString()}
                    </strong>
                    <span>Total player detections</span>
                  </div>

                  <div className="detection-card">
                    <Video size={18} />
                    <strong>{totalFrames || '—'}</strong>
                    <span>Video frames</span>
                  </div>
                </div>

                <div className="notice">
                  Tracking algorithm:{' '}
                  {selectedMatch.analysis_result?.tracking_algorithm || 'ByteTrack'}
                </div>

                <TrajectoryViewer
                  videoId={getVideoId(selectedMatch)}
                  apiUrl={API}
                />

                <div className="panel-title" style={{ marginTop: '25px' }}>
                  <div>
                    <h3>Individual player statistics</h3>
                    <p>Detection counts and estimated frame coverage.</p>
                  </div>
                </div>

                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>PLAYER ID</th>
                        <th>DETECTIONS</th>
                        <th>FRAME COVERAGE</th>
                      </tr>
                    </thead>

                    <tbody>
                      {playerEntries.map(([playerId, count]) => {
                        const detections = getDetectionCount(count)

                        const percentage = totalFrames > 0
                          ? (detections / totalFrames) * 100
                          : 0

                        return (
                          <tr key={playerId}>
                            <td>
                              <span className="tag">
                                Player #{playerId}
                              </span>
                            </td>

                            <td>{detections.toLocaleString()}</td>

                            <td>
                              <div className="progress-wrapper">
                                <div className="progress-track">
                                  <div
                                    className="progress-fill"
                                    style={{
                                      width: `${Math.min(100, percentage)}%`
                                    }}
                                  />
                                </div>

                                <span className="progress-value">
                                  {totalFrames > 0
                                    ? `${percentage.toFixed(1)}%`
                                    : '—'}
                                </span>
                              </div>
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>
        )}
      </>
    )
  }

  // ==========================================
  // HEATMAP PAGE
  // ==========================================

  function HeatmapPage() {
    return (
      <>
        <PageHeading
          title="Player Heatmaps"
          subtitle="Visualize player-position distribution from analyzed match footage."
        />

        <section className="stats">
          <Stat
            icon={Activity}
            label="AVAILABLE HEATMAPS"
            value={videosWithHeatmaps.length.toString()}
            note="Generated heatmap images"
          />

          <Stat
            icon={FileVideo}
            label="ANALYZED VIDEOS"
            value={filteredCompleted.length.toString()}
            note="Completed analyses"
          />
        </section>

        <div className="panel matches">
          <div className="panel-title">
            <div>
              <h3>Heatmap gallery</h3>
              <p>
                Player-position visualizations generated by video analysis.
              </p>
            </div>

            <button
              className="outline"
              onClick={refresh}
              disabled={checkingBackend}
            >
              <RefreshCw size={14} />
              Refresh
            </button>
          </div>

          {videosWithHeatmaps.length === 0 ? (
            <div className="empty">
              <div><Activity size={25} /></div>
              <b>No heatmaps available</b>
              <span>
                Upload a video and complete its analysis to generate a heatmap.
              </span>
            </div>
          ) : (
            <div className="heatmap-grid">
              {videosWithHeatmaps.map(video => {
                const videoId = getVideoId(video)

                return (
                  <div className="heatmap-card" key={videoId}>
                    <div className="heatmap-image">
                      <img
                        src={getVideoUrl(videoId, 'heatmap')}
                        alt={`Player position heatmap for ${video.filename}`}
                        loading="lazy"
                        onError={event => {
                          event.currentTarget.style.display = 'none'
                        }}
                      />
                    </div>

                    <div className="heatmap-info">
                      <div>
                        <h4>{video.filename}</h4>
                        <p>
                          {video.analysis_result?.player_positions_count || 0}
                          {' '}player positions recorded
                        </p>
                      </div>

                      <button
                        className="outline"
                        onClick={() => viewHeatmap(videoId)}
                      >
                        <Eye size={14} />
                        Full view
                      </button>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </>
    )
  }

  // ==========================================
  // TEAM FORMATION PAGE
  // ==========================================

  function FormationPage() {
    return (
      <>
        <PageHeading
          title="Team Formation"
          subtitle="Tactical positioning and formation analysis."
        />

        <ComingSoon
          title="Team formation analysis is not implemented yet"
          description="This module needs team classification, player tracking and tactical-position analysis."
        />
      </>
    )
  }

  // ==========================================
  // BALL TRACKING PAGE
  // ==========================================

  function BallPage() {
    return (
      <>
        <PageHeading
          title="Ball Tracking"
          subtitle="Sports ball detections from analyzed match videos."
        />

        <section className="stats">
          <Stat
            icon={Activity}
            label="BALL DETECTIONS"
            value={ballTotal.toLocaleString()}
            note="YOLO sports ball detections"
          />
        </section>

        <div className="panel matches">
          <div className="panel-title">
            <div>
              <h3>Ball detection results</h3>
              <p>Detection summaries for matching completed videos.</p>
            </div>
          </div>

          {ResultCards({ items: filteredCompleted })}

          <div className="notice">
            Continuous ball tracking and ball trajectory estimation are not implemented yet.
          </div>
        </div>
      </>
    )
  }

  // ==========================================
  // MATCH HISTORY PAGE
  // ==========================================

  function HistoryPage() {
    return (
      <>
        <PageHeading
          title="Match History"
          subtitle="Browse all videos uploaded to your workspace."
        />

        <div className="panel matches">
          <div className="panel-title">
            <div>
              <h3>All match videos</h3>
              <p>
                Showing {filteredVideos.length} of {videos.length} videos.
              </p>
            </div>

            <button
              className="outline"
              onClick={refresh}
              disabled={checkingBackend}
            >
              <RefreshCw size={14} /> Refresh
            </button>
          </div>

          {VideoTable({ items: filteredVideos })}
        </div>
      </>
    )
  }

  // ==========================================
  // SETTINGS PAGE
  // ==========================================

  function SettingsPage() {
    return (
      <>
        <PageHeading
          title="Settings"
          subtitle="Backend, database and AI model diagnostics."
        />

        <div className="panel system">
          <div className="panel-title">
            <div>
              <h3>System status</h3>
              <p>Live connection diagnostics.</p>
            </div>
            <ShieldCheck size={19} />
          </div>

          <StatusRow
            label="Backend API"
            value={apiOnline ? 'Online' : 'Offline'}
            good={apiOnline}
          />

          <StatusRow
            label="Database"
            value={
              apiOnline
                ? health
                : 'Cannot verify database while API is offline'
            }
            good={apiOnline && health === 'Database connected'}
          />

          <StatusRow
            label="YOLO model"
            value={modelReady ? 'Ready' : 'Unavailable'}
            good={modelReady}
          />

          <StatusRow
            label="Model details"
            value={model}
            good={modelReady}
          />

          <StatusRow
            label="API address"
            value={API}
            good={apiOnline}
          />

          <button
            className="outline"
            onClick={refresh}
            disabled={checkingBackend}
          >
            <RefreshCw size={15} />
            {checkingBackend ? 'Checking...' : 'Check system again'}
          </button>
        </div>

        <ComingSoon
          title="Account and preference settings"
          description="User accounts, profile preferences and configurable analysis settings have not been connected yet."
        />
      </>
    )
  }

  // ==========================================
  // PAGE ROUTING
  // ==========================================

  function renderPage() {
    switch (activePage) {
      case 'Overview':
        return OverviewPage()
      case 'Upload Match':
        return UploadPage()
      case 'Match Analysis':
        return AnalysisPage()
      case 'Player Tracking':
        return PlayerPage()
      case 'Heatmaps':
        return HeatmapPage()
      case 'Team Formation':
        return FormationPage()
      case 'Ball Tracking':
        return BallPage()
      case 'Match History':
        return HistoryPage()
      case 'Settings':
        return SettingsPage()
      default:
        return OverviewPage()
    }
  }

  // ==========================================
  // MAIN APPLICATION LAYOUT
  // ==========================================

  return (
    <div className="shell">
      <aside className={`sidebar ${mobileOpen ? 'open' : ''}`}>
        <div className="brand">
          <div className="brand-icon">
            <Activity size={22} />
          </div>

          <div>
            <b>PLAYVISION<span> AI</span></b>
            <small>SPORTS INTELLIGENCE</small>
          </div>
        </div>

        <div className="workspace">
          <span className="pulse" />
          WORKSPACE
          <span className="live">LIVE</span>
        </div>

        <nav>
          {nav.map(([label, Icon]) => (
            <button
              key={label}
              onClick={() => navigateTo(label)}
              className={activePage === label ? 'selected' : ''}
            >
              <Icon size={18} />
              {label}

              {label === 'Upload Match' && (
                <span className="nav-plus">+</span>
              )}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <button
            className={activePage === 'Settings' ? 'selected' : ''}
            onClick={() => navigateTo('Settings')}
          >
            <Settings size={18} />
            Settings
          </button>

          <div className="help">
            <CircleHelp size={18} />
            <span>
              Need help?
              <small>PlayVision AI workspace</small>
            </span>
          </div>

          <div className="user">
            <div className="avatar">PV</div>
            <span>
              <b>Analyst Workspace</b>
              <small>PlayVision AI</small>
            </span>
          </div>
        </div>
      </aside>

      <main className="main">
        <header>
          <button
            className="mobile-menu"
            onClick={() => setMobileOpen(!mobileOpen)}
            aria-label="Toggle navigation"
          >
            <Menu />
          </button>

          <div className="crumb">
            Workspace <span>/</span> <b>{activePage}</b>
          </div>

          <div className="header-right">
            <div className="search">
              <Search size={16} />

              <input
                type="search"
                placeholder="Search videos..."
                value={searchQuery}
                onChange={event => setSearchQuery(event.target.value)}
                aria-label="Search videos by filename"
              />

              {searchQuery && (
                <button
                  type="button"
                  className="clear-search"
                  onClick={() => setSearchQuery('')}
                  aria-label="Clear search"
                >
                  ×
                </button>
              )}
            </div>

            <span className={`status-dot ${apiOnline ? '' : 'offline'}`} />
            <span className="status-text">
              {checkingBackend && !apiOnline ? 'Connecting...' : health}
            </span>

            <div className="avatar">PV</div>
          </div>
        </header>

        <div className="content">
          {selectedVideo && (
            <VideoPlayer
              videoId={selectedVideo}
              api={API}
              onClose={closeVideo}
            />
          )}

          {renderPage()}

          <footer>
            <span>
              PLAYVISION AI <i>·</i> SPORTS INTELLIGENCE PLATFORM
            </span>
            <span>Built for the love of the game.</span>
          </footer>
        </div>
      </main>
    </div>
  )
}

// ==========================================
// PROCESSED VIDEO PLAYER
// ==========================================

function VideoPlayer({ videoId, api, onClose }) {
  const videoUrl =
    `${api}/api/videos/${encodeURIComponent(videoId)}/output`

  const [videoError, setVideoError] = useState(false)
  const [videoLoading, setVideoLoading] = useState(true)

  function retryVideo() {
    setVideoError(false)
    setVideoLoading(true)

    const video = document.getElementById('processed-video')

    if (video) {
      video.load()
      video.play().catch(() => {})
    }
  }

  return (
    <section className="panel video-player-panel">
      <div className="panel-title">
        <div>
          <h3>Processed Match Video</h3>
          <p>YOLO detection output · H.264 MP4</p>
        </div>

        <button className="outline" onClick={onClose}>
          <X size={15} />
          Close
        </button>
      </div>

      {videoLoading && !videoError && (
        <div className="notice">
          Loading processed video...
        </div>
      )}

      {videoError ? (
        <div className="empty">
          <div><AlertCircle size={25} /></div>
          <b>Unable to play video</b>

          <span>
            The video could not be loaded. Check your backend connection.
          </span>

          <button className="outline" onClick={retryVideo}>
            <RefreshCw size={15} />
            Retry playback
          </button>

          <a
            className="outline download-link"
            href={videoUrl}
            target="_blank"
            rel="noreferrer"
          >
            Open video directly
          </a>
        </div>
      ) : (
        <video
          id="processed-video"
          key={videoId}
          className="processed-video"
          controls
          playsInline
          preload="metadata"
          onLoadedData={() => setVideoLoading(false)}
          onCanPlay={() => setVideoLoading(false)}
          onError={() => {
            setVideoLoading(false)
            setVideoError(true)
          }}
        >
          <source src={videoUrl} type="video/mp4" />
          Your browser does not support HTML5 video.
        </video>
      )}

      <div className="video-player-actions">
        <a
          className="outline download-link"
          href={videoUrl}
          download={`playvision-${videoId}.mp4`}
        >
          <Download size={15} />
          Download processed video
        </a>
      </div>
    </section>
  )
}

// ==========================================
// REUSABLE COMPONENTS
// ==========================================

function AnalysisStatus({ status }) {
  return (
    <div className={`analysis-status ${status || 'not_started'}`}>
      {status === 'processing' && (
        <span className="processing-spinner" />
      )}

      {status === 'queued' && <Clock3 size={14} />}

      {status === 'completed' && (
        <span className="status-check">✓</span>
      )}

      {status === 'failed' && <AlertCircle size={14} />}

      {status === 'not_started' && (
        <span className="status-pending" />
      )}

      <span>
        {VIDEO_STATUS[status] || status || 'Not started'}
      </span>
    </div>
  )
}

function ProgressBar({ value, status }) {
  const progress = status === 'completed'
    ? 100
    : Math.max(0, Math.min(100, Number(value) || 0))

  return (
    <div className="progress-wrapper">
      <div
        className="progress-track"
        role="progressbar"
        aria-valuenow={progress}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label="Video analysis progress"
      >
        <div
          className={`progress-fill ${status || ''}`}
          style={{ width: `${progress}%` }}
        />
      </div>

      <span className="progress-value">{progress}%</span>
    </div>
  )
}

function Stat({ icon: Icon, label, value, note }) {
  return (
    <div className="stat">
      <div className="stat-top">
        <span>{label}</span>
        <Icon size={17} />
      </div>

      <strong>{value}</strong>
      <small>{note}</small>
    </div>
  )
}

function Pipeline({ n, title, desc, state }) {
  return (
    <div className="pipeline-item">
      <span className="pipeline-num">{n}</span>

      <div>
        <b>{title}</b>
        <small>{desc}</small>
      </div>

      <span className="pipeline-state">{state}</span>
    </div>
  )
}

function PageHeading({ title, subtitle }) {
  return (
    <div className="section-heading page-heading">
      <div>
        <h2>{title}</h2>
        <p>{subtitle}</p>
      </div>
    </div>
  )
}

function ComingSoon({ title, description }) {
  return (
    <div className="panel coming-soon">
      <div className="empty">
        <div><AlertCircle size={25} /></div>
        <b>{title}</b>
        <span>{description}</span>
        <span className="tag">Coming soon</span>
      </div>
    </div>
  )
}

function StatusRow({ label, value, good }) {
  return (
    <div className="system-row">
      <span>{label}</span>
      <b className={good ? 'good' : 'bad'}>{value}</b>
    </div>
  )
}
