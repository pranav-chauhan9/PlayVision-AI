
import { useEffect, useMemo, useState } from 'react'

import {
  Play,
  Pause,
  RotateCcw,
  Activity,
  Users,
  Clock,
  Video,
  Gauge,
  Route,
  TrendingUp
} from 'lucide-react'

import PlayerComparison from './PlayerComparison'
import PlayerHeatmap from './PlayerHeatmap'

export default function TrajectoryViewer({
  videoId,
     apiUrl = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
}) {
  const [data, setData] = useState(null)
  const [selectedPlayer, setSelectedPlayer] = useState('')
  const [frame, setFrame] = useState(1)
  const [playing, setPlaying] = useState(false)
  const [speed, setSpeed] = useState(1)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  // Fetch trajectory data
  useEffect(() => {
    if (!videoId) {
      setLoading(false)
      setError('No video selected.')
      setData(null)
      return
    }

    let active = true
    const controller = new AbortController()

    const fetchTrajectories = async () => {
      setLoading(true)
      setError('')
      setData(null)
      setSelectedPlayer('')
      setFrame(1)
      setPlaying(false)

      try {
        const response = await fetch(
          `${apiUrl}/api/videos/${encodeURIComponent(videoId)}/trajectories`,
          { signal: controller.signal }
        )

        const result = await response.json().catch(() => ({}))

        if (!response.ok) {
          throw new Error(
            result.detail || `API request failed: ${response.status}`
          )
        }

        if (
          !result.players ||
          typeof result.players !== 'object' ||
          Array.isArray(result.players)
        ) {
          throw new Error('Invalid trajectory response from backend.')
        }

        if (!active) return

        const validPlayers = Object.entries(result.players).filter(
          ([, playerPoints]) =>
            Array.isArray(playerPoints) &&
            playerPoints.some(point =>
              Number.isFinite(Number(point.x)) &&
              Number.isFinite(Number(point.y)) &&
              Number.isFinite(Number(point.frame))
            )
        )

        if (!validPlayers.length) {
          throw new Error('No valid player tracking data found.')
        }

        setData(result)
        setSelectedPlayer(validPlayers[0][0])
      } catch (err) {
        if (active && err.name !== 'AbortError') {
          setError(err.message || 'Failed to load trajectories.')
        }
      } finally {
        if (active) setLoading(false)
      }
    }

    fetchTrajectories()

    return () => {
      active = false
      controller.abort()
    }
  }, [videoId, apiUrl])

  // Player information
  const players = data?.players || {}

  // Valid player IDs
  const playerIds = useMemo(
    () =>
      Object.keys(players).filter(id =>
        Array.isArray(players[id]) &&
        players[id].some(point =>
          Number.isFinite(Number(point.x)) &&
          Number.isFinite(Number(point.y)) &&
          Number.isFinite(Number(point.frame))
        )
      ),
    [players]
  )

  // Selected player trajectory
  const points = useMemo(() => {
    const entries = players[selectedPlayer] || []

    return entries
      .filter(point =>
        Number.isFinite(Number(point.x)) &&
        Number.isFinite(Number(point.y)) &&
        Number.isFinite(Number(point.frame))
      )
      .map(point => ({
        ...point,
        frame: Number(point.frame),
        x: Number(point.x),
        y: Number(point.y),
        time_seconds:
          point.time_seconds !== null &&
          point.time_seconds !== undefined &&
          Number.isFinite(Number(point.time_seconds))
            ? Number(point.time_seconds)
            : null
      }))
      .sort((a, b) => a.frame - b.frame)
  }, [players, selectedPlayer])

  // FPS
  const fps = Number(data?.fps) > 0
    ? Number(data.fps)
    : 24

  // Frame boundaries
  const minFrame = points.length ? points[0].frame : 1

  const maxFrame = points.length
    ? points[points.length - 1].frame
    : 1

  // Calculate selected player analytics
  const analytics = useMemo(() => {
    if (points.length < 2) {
      return {
        totalDistance: 0,
        averageSpeed: 0,
        maximumSpeed: 0,
        duration: 0
      }
    }

    let totalDistance = 0
    let maximumSpeed = 0
    let validDuration = 0

    for (let i = 1; i < points.length; i++) {
      const previous = points[i - 1]
      const current = points[i]

      const frameGap = current.frame - previous.frame

      if (frameGap <= 0 || frameGap > fps * 2) continue

      const distance = Math.hypot(
        current.x - previous.x,
        current.y - previous.y
      )

      let timeDifference = null

      if (
        previous.time_seconds !== null &&
        current.time_seconds !== null
      ) {
        timeDifference =
          current.time_seconds - previous.time_seconds
      }

      if (timeDifference === null || timeDifference <= 0) {
        timeDifference = frameGap / fps
      }

      if (timeDifference <= 0) continue

      totalDistance += distance
      validDuration += timeDifference

      maximumSpeed = Math.max(
        maximumSpeed,
        distance / timeDifference
      )
    }

    return {
      totalDistance,
      averageSpeed: validDuration > 0
        ? totalDistance / validDuration
        : 0,
      maximumSpeed,
      duration: validDuration
    }
  }, [points, fps])

  // Calculate comparison data for all players
  const comparisonPlayers = useMemo(() => {
    return playerIds.map(id => {
      const playerPoints = (players[id] || [])
        .filter(point =>
          Number.isFinite(Number(point.x)) &&
          Number.isFinite(Number(point.y)) &&
          Number.isFinite(Number(point.frame))
        )
        .map(point => ({
          x: Number(point.x),
          y: Number(point.y),
          frame: Number(point.frame),
          time_seconds:
            point.time_seconds !== null &&
            point.time_seconds !== undefined &&
            Number.isFinite(Number(point.time_seconds))
              ? Number(point.time_seconds)
              : null
        }))
        .sort((a, b) => a.frame - b.frame)

      let totalDistance = 0
      let validDuration = 0
      let maximumSpeed = 0

      for (let i = 1; i < playerPoints.length; i++) {
        const previous = playerPoints[i - 1]
        const current = playerPoints[i]

        const frameGap = current.frame - previous.frame

        if (frameGap <= 0 || frameGap > fps * 2) continue

        let timeDifference = null

        if (
          previous.time_seconds !== null &&
          current.time_seconds !== null
        ) {
          timeDifference =
            current.time_seconds - previous.time_seconds
        }

        if (timeDifference === null || timeDifference <= 0) {
          timeDifference = frameGap / fps
        }

        if (timeDifference <= 0) continue

        const distance = Math.hypot(
          current.x - previous.x,
          current.y - previous.y
        )

        const currentSpeed = distance / timeDifference

        totalDistance += distance
        validDuration += timeDifference

        maximumSpeed = Math.max(
          maximumSpeed,
          currentSpeed
        )
      }

      return {
        id,
        distance: totalDistance,
        averageSpeed: validDuration > 0
          ? totalDistance / validDuration
          : 0,
        maximumSpeed
      }
    })
  }, [players, playerIds, fps])

  // Reset playback when player changes
  useEffect(() => {
    setPlaying(false)
    setFrame(minFrame)
  }, [selectedPlayer, minFrame])

  // Playback interval
  useEffect(() => {
    if (!playing || !points.length || frame >= maxFrame) {
      return
    }

    const timer = setInterval(() => {
      setFrame(current => Math.min(current + 1, maxFrame))
    }, 1000 / (fps * speed))

    return () => clearInterval(timer)
  }, [playing, fps, speed, maxFrame, points.length, frame])

  // Stop at final frame
  useEffect(() => {
    if (frame >= maxFrame) {
      setPlaying(false)
    }
  }, [frame, maxFrame])

  // Visible trajectory points
  const visiblePoints = useMemo(
    () => points.filter(point => point.frame <= frame),
    [points, frame]
  )

  // Current player position
  const currentPoint = visiblePoints.length
    ? visiblePoints[visiblePoints.length - 1]
    : null

  // Original video dimensions
  const width = Number(data?.frame_width) || 768
  const height = Number(data?.frame_height) || 432

  // Convert video coordinates into SVG coordinates
  const getX = x =>
    15 + (Math.min(Math.max(Number(x), 0), width) / width) * 970

  const getY = y =>
    15 + (Math.min(Math.max(Number(y), 0), height) / height) * 570

  // Current timestamp
  const currentTime = currentPoint?.time_seconds ?? (
    currentPoint ? currentPoint.frame / fps : 0
  )

  // Loading state
  if (loading) {
    return (
      <div style={styles.message}>
        Loading player trajectories...
      </div>
    )
  }

  // Error state
  if (error) {
    return (
      <div style={styles.messageError}>
        <strong>Trajectory Error</strong>
        <p>{error}</p>

        <button
          style={styles.button}
          onClick={() => window.location.reload()}
        >
          Reload Page
        </button>
      </div>
    )
  }

  if (!playerIds.length || !points.length) {
    return (
      <div style={styles.message}>
        No player trajectory data available.
      </div>
    )
  }

  return (
    <section style={styles.container}>

      {/* Header */}
      <div style={styles.header}>
        <div>
          <h2 style={styles.title}>
            Player Movement Trajectory
          </h2>

          <p style={styles.subtitle}>
            AI-powered player tracking using ByteTrack
          </p>
        </div>

        <span style={styles.status}>
          ● Tracking Data Loaded
        </span>
      </div>

      {/* Statistics */}
      <div style={styles.stats}>
        <Stat
          icon={<Users size={18} />}
          label="Player ID"
          value={selectedPlayer}
        />

        <Stat
          icon={<Activity size={18} />}
          label="Video FPS"
          value={fps}
        />

        <Stat
          icon={<Video size={18} />}
          label="Positions"
          value={points.length}
        />

        <Stat
          icon={<Clock size={18} />}
          label="Tracked Players"
          value={playerIds.length}
        />

        <Stat
          icon={<Route size={18} />}
          label="Distance Travelled"
          value={`${analytics.totalDistance.toFixed(1)} px`}
        />

        <Stat
          icon={<Gauge size={18} />}
          label="Average Speed"
          value={`${analytics.averageSpeed.toFixed(1)} px/s`}
        />

        <Stat
          icon={<TrendingUp size={18} />}
          label="Maximum Speed"
          value={`${analytics.maximumSpeed.toFixed(1)} px/s`}
        />
      </div>

      {/* Player Comparison Dashboard */}
      <div style={styles.comparisonSection}>
        <PlayerComparison players={comparisonPlayers} />
      </div>

      {/* Player Selection */}
      <div style={styles.controlsTop}>
        <label htmlFor="trajectory-player">
          Select Player
        </label>

        <select
          id="trajectory-player"
          value={selectedPlayer}
          onChange={event => {
            setPlaying(false)
            setSelectedPlayer(event.target.value)
          }}
          style={styles.select}
        >
          {playerIds.map(id => (
            <option key={id} value={id}>
              Player {id}
            </option>
          ))}
        </select>
      </div>

      {/* Pitch Visualization */}
      <div style={styles.pitchContainer}>
        <svg
          viewBox="0 0 1000 600"
          role="img"
          aria-label="Player movement trajectory"
          style={styles.pitch}
        >
          <rect
            x="15"
            y="15"
            width="970"
            height="570"
            fill="#176b43"
            stroke="white"
            strokeWidth="3"
          />

          <line
            x1="500"
            y1="15"
            x2="500"
            y2="585"
            stroke="white"
            strokeWidth="2"
          />

          <circle
            cx="500"
            cy="300"
            r="85"
            fill="none"
            stroke="white"
            strokeWidth="2"
          />

          <circle cx="500" cy="300" r="4" fill="white" />

          <rect
            x="15"
            y="180"
            width="150"
            height="240"
            fill="none"
            stroke="white"
            strokeWidth="2"
          />

          <rect
            x="835"
            y="180"
            width="150"
            height="240"
            fill="none"
            stroke="white"
            strokeWidth="2"
          />

          <rect
            x="15"
            y="240"
            width="55"
            height="120"
            fill="none"
            stroke="white"
            strokeWidth="2"
          />

          <rect
            x="930"
            y="240"
            width="55"
            height="120"
            fill="none"
            stroke="white"
            strokeWidth="2"
          />

          {/* Movement Trail */}
          {visiblePoints.length > 1 && (
            <polyline
              points={visiblePoints.map(point =>
                `${getX(point.x)},${getY(point.y)}`
              ).join(' ')}
              fill="none"
              stroke="#facc15"
              strokeWidth="4"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}

          {/* Previous Position Markers */}
          {visiblePoints.length > 1 && (
            <g>
              {visiblePoints
                .filter((point, index) =>
                  index % Math.max(
                    1,
                    Math.floor(visiblePoints.length / 25)
                  ) === 0
                )
                .map((point, index) => (
                  <circle
                    key={`${point.frame}-${index}`}
                    cx={getX(point.x)}
                    cy={getY(point.y)}
                    r="3"
                    fill="#fde047"
                  />
                ))}
            </g>
          )}

          {/* Current Player */}
          {currentPoint && (
            <g>
              <circle
                cx={getX(currentPoint.x)}
                cy={getY(currentPoint.y)}
                r="18"
                fill="#ef4444"
                opacity="0.3"
              />

              <circle
                cx={getX(currentPoint.x)}
                cy={getY(currentPoint.y)}
                r="9"
                fill="#ef4444"
                stroke="white"
                strokeWidth="3"
              />

              <text
                x={getX(currentPoint.x)}
                y={getY(currentPoint.y) - 22}
                fill="white"
                fontSize="17"
                fontWeight="bold"
                textAnchor="middle"
              >
                {selectedPlayer}
              </text>
            </g>
          )}
        </svg>
      </div>

      {/* Playback Controls */}
      <div style={styles.playback}>
        <button
          style={styles.button}
          onClick={() => {
            if (frame >= maxFrame) {
              setFrame(minFrame)
            }

            setPlaying(true)
          }}
          disabled={playing}
        >
          <Play size={17} />
          Play
        </button>

        <button
          style={styles.buttonSecondary}
          onClick={() => setPlaying(false)}
        >
          <Pause size={17} />
          Pause
        </button>

        <button
          style={styles.buttonSecondary}
          onClick={() => {
            setPlaying(false)
            setFrame(minFrame)
          }}
        >
          <RotateCcw size={16} />
          Reset
        </button>

        <div style={styles.speedControl}>
          <label htmlFor="trajectory-speed">
            Speed
          </label>

          <select
            id="trajectory-speed"
            value={speed}
            onChange={event =>
              setSpeed(Number(event.target.value))
            }
            style={styles.speedSelect}
          >
            <option value="0.25">0.25x</option>
            <option value="0.5">0.5x</option>
            <option value="1">1x</option>
            <option value="2">2x</option>
            <option value="4">4x</option>
          </select>
        </div>
      </div>

      {/* Timeline */}
      <div style={styles.timeline}>
        <div style={styles.timelineInfo}>
          <span>
            Frame: {frame} / {maxFrame}
          </span>

          <span>
            {currentTime.toFixed(2)}s
          </span>
        </div>

        <input
          type="range"
          min={minFrame}
          max={Math.max(maxFrame, minFrame)}
          value={Math.min(Math.max(frame, minFrame), maxFrame)}
          onChange={event => {
            setPlaying(false)
            setFrame(Number(event.target.value))
          }}
          style={styles.slider}
        />
      </div>

      {/* Tracking Details */}
      <div style={styles.details}>
        <h3 style={styles.detailsTitle}>
          Player Analytics Details
        </h3>

        <p>
          <strong>Tracking algorithm:</strong>{' '}
          {data.tracking_algorithm || 'Unknown'}
        </p>

        <p>
          <strong>Video resolution:</strong>{' '}
          {width} × {height}
        </p>

        <p>
          <strong>Recorded positions:</strong>{' '}
          {points.length}
        </p>

        <p>
          <strong>Tracking duration:</strong>{' '}
          {analytics.duration.toFixed(2)} seconds
        </p>

        <p>
          <strong>Total distance:</strong>{' '}
          {analytics.totalDistance.toFixed(2)} pixels
        </p>

        <p>
          <strong>Average speed:</strong>{' '}
          {analytics.averageSpeed.toFixed(2)} pixels/second
        </p>

        <p>
          <strong>Maximum speed:</strong>{' '}
          {analytics.maximumSpeed.toFixed(2)} pixels/second
        </p>

        <p>
          <strong>Current coordinates:</strong>{' '}
          {currentPoint
            ? `X: ${currentPoint.x.toFixed(1)}, Y: ${currentPoint.y.toFixed(1)}`
            : 'Unavailable'}
        </p>

        <p style={styles.note}>
          Note: Distance and speed are calculated from video pixel
          coordinates. These are image-space estimates, not
          real-world metres or km/h. Accurate physical
          measurements require field calibration and
          perspective correction.
        </p>
      </div>

      {/* Player Movement Heatmap */}
      <div style={styles.heatmapSection}>
        <PlayerHeatmap
          videoId={videoId}
          apiUrl={apiUrl}
          players={players}
          frameWidth={width}
          frameHeight={height}
        />
      </div>

    </section>
  )
}

// Statistics Card
function Stat({ icon, label, value }) {
  return (
    <div style={styles.statCard}>
      <span style={styles.statIcon}>{icon}</span>
      <span style={styles.statLabel}>{label}</span>
      <strong style={styles.statValue}>{value}</strong>
    </div>
  )
}

// Styles
const styles = {
  container: {
    background: '#111827',
    color: '#f9fafb',
    padding: '22px',
    borderRadius: '14px',
    width: '100%',
    boxSizing: 'border-box'
  },

  header: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    flexWrap: 'wrap',
    gap: '12px',
    marginBottom: '20px'
  },

  title: {
    margin: 0,
    fontSize: '22px',
    fontWeight: 700
  },

  subtitle: {
    color: '#9ca3af',
    fontSize: '13px',
    marginBottom: 0
  },

  status: {
    color: '#4ade80',
    fontSize: '12px',
    background: '#064e3b',
    padding: '7px 12px',
    borderRadius: '20px'
  },

  stats: {
    display: 'grid',
    gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
    gap: '12px',
    marginBottom: '22px'
  },

  statCard: {
    background: '#1f2937',
    padding: '14px',
    borderRadius: '9px',
    display: 'flex',
    flexDirection: 'column',
    gap: '7px',
    minWidth: 0
  },

  statIcon: {
    color: '#60a5fa'
  },

  statLabel: {
    fontSize: '12px',
    color: '#9ca3af'
  },

  statValue: {
    fontSize: '17px',
    overflowWrap: 'anywhere'
  },

  comparisonSection: {
    marginBottom: '24px'
  },

  heatmapSection: {
    marginTop: '28px',
    padding: '18px',
    background: '#1f2937',
    borderRadius: '12px',
    overflow: 'hidden'
  },

  controlsTop: {
    display: 'flex',
    flexDirection: 'column',
    gap: '8px',
    marginBottom: '15px'
  },

  select: {
    background: '#1f2937',
    color: 'white',
    padding: '10px',
    border: '1px solid #374151',
    borderRadius: '7px',
    maxWidth: '220px'
  },

  pitchContainer: {
    width: '100%',
    overflow: 'hidden',
    borderRadius: '10px',
    background: '#176b43'
  },

  pitch: {
    width: '100%',
    display: 'block',
    borderRadius: '10px'
  },

  playback: {
    display: 'flex',
    alignItems: 'center',
    flexWrap: 'wrap',
    gap: '10px',
    marginTop: '18px'
  },

  button: {
    display: 'flex',
    alignItems: 'center',
    gap: '6px',
    padding: '10px 16px',
    background: '#2563eb',
    color: 'white',
    border: 'none',
    borderRadius: '7px',
    cursor: 'pointer'
  },

  buttonSecondary: {
    display: 'flex',
    alignItems: 'center',
    gap: '6px',
    padding: '10px 14px',
    background: '#374151',
    color: 'white',
    border: 'none',
    borderRadius: '7px',
    cursor: 'pointer'
  },

  speedControl: {
    display: 'flex',
    alignItems: 'center',
    gap: '8px',
    marginLeft: 'auto'
  },

  speedSelect: {
    background: '#1f2937',
    color: 'white',
    padding: '8px',
    border: '1px solid #374151',
    borderRadius: '7px'
  },

  timeline: {
    marginTop: '20px'
  },

  timelineInfo: {
    display: 'flex',
    justifyContent: 'space-between',
    flexWrap: 'wrap',
    gap: '8px',
    fontSize: '13px',
    color: '#d1d5db'
  },

  slider: {
    width: '100%',
    marginTop: '12px',
    cursor: 'pointer',
    accentColor: '#3b82f6'
  },

  details: {
    marginTop: '20px',
    padding: '15px',
    background: '#1f2937',
    borderRadius: '9px',
    fontSize: '13px',
    color: '#d1d5db'
  },

  detailsTitle: {
    marginTop: 0,
    color: '#f9fafb',
    fontSize: '16px'
  },

  note: {
    color: '#9ca3af',
    fontSize: '12px',
    lineHeight: 1.6
  },

  message: {
    padding: '20px',
    background: '#111827',
    color: '#e5e7eb',
    borderRadius: '10px'
  },

  messageError: {
    padding: '20px',
    background: '#111827',
    color: '#f87171',
    borderRadius: '10px'
  }
}
