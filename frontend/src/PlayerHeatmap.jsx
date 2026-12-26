
import { useEffect, useMemo, useState } from 'react'

import {
  ResponsiveContainer,
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from 'recharts'

const PLAYER_COLORS = [
  '#f97316',
  '#22c55e',
  '#3b82f6',
  '#eab308',
  '#a855f7',
  '#ec4899',
  '#06b6d4',
  '#ef4444',
]

const MAX_POINTS_ALL = 100
const MAX_POINTS_SINGLE = 450

// Small, clean circular marker
const renderDot = ({ cx, cy, fill }) => {
  if (!Number.isFinite(cx) || !Number.isFinite(cy)) {
    return null
  }

  return (
    <circle
      cx={cx}
      cy={cy}
      r={2.1}
      fill={fill}
      fillOpacity={0.55}
      stroke="none"
    />
  )
}

// Evenly sample points for a cleaner display.
// Original data remains unchanged.
function samplePoints(points, maximum) {
  if (points.length <= maximum) return points

  const sampled = []
  const step = (points.length - 1) / (maximum - 1)

  for (let i = 0; i < maximum; i++) {
    sampled.push(points[Math.round(i * step)])
  }

  return sampled
}

export default function PlayerHeatmap({
  videoId,
  apiUrl = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000',
  players: suppliedPlayers,
  frameWidth: suppliedWidth,
  frameHeight: suppliedHeight,
}) {
  const [trajectoryData, setTrajectoryData] = useState(null)
  const [selectedPlayer, setSelectedPlayer] = useState('all')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  // Load trajectory data
  useEffect(() => {
    let active = true
    const controller = new AbortController()

    async function loadData() {
      setError('')
      setTrajectoryData(null)
      setSelectedPlayer('all')

      if (suppliedPlayers) {
        setTrajectoryData({
          players: suppliedPlayers,
          frame_width: suppliedWidth || 3840,
          frame_height: suppliedHeight || 2160,
          tracking_algorithm: 'ByteTrack',
        })
        return
      }

      if (!videoId) {
        setError('No video selected.')
        return
      }

      setLoading(true)

      try {
        const response = await fetch(
          `${apiUrl}/api/videos/${encodeURIComponent(videoId)}/trajectories`,
          { signal: controller.signal }
        )

        const result = await response.json().catch(() => ({}))

        if (!response.ok) {
          throw new Error(
            result.detail || 'Unable to load player trajectories.'
          )
        }

        if (
          !result.players ||
          typeof result.players !== 'object' ||
          Array.isArray(result.players)
        ) {
          throw new Error('Invalid trajectory data received.')
        }

        if (active) {
          setTrajectoryData(result)
        }
      } catch (err) {
        if (active && err.name !== 'AbortError') {
          setError(err.message || 'Something went wrong.')
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    loadData()

    return () => {
      active = false
      controller.abort()
    }
  }, [
    videoId,
    apiUrl,
    suppliedPlayers,
    suppliedWidth,
    suppliedHeight,
  ])

  const frameWidth =
    Number(trajectoryData?.frame_width) || 3840

  const frameHeight =
    Number(trajectoryData?.frame_height) || 2160

  // Valid player IDs
  const playerOptions = useMemo(() => {
    if (!trajectoryData?.players) return []

    return Object.entries(trajectoryData.players)
      .filter(([, positions]) =>
        Array.isArray(positions) &&
        positions.some(point =>
          Number.isFinite(Number(point.x)) &&
          Number.isFinite(Number(point.y))
        )
      )
      .map(([id]) => id)
  }, [trajectoryData])

  // All valid recorded positions
  const heatmapPoints = useMemo(() => {
    if (!trajectoryData?.players) return []

    const points = []

    Object.entries(trajectoryData.players).forEach(
      ([playerId, positions]) => {
        if (!Array.isArray(positions)) return

        if (
          selectedPlayer !== 'all' &&
          playerId !== selectedPlayer
        ) {
          return
        }

        positions.forEach(point => {
          const x = Number(point.x)
          const y = Number(point.y)

          if (
            Number.isFinite(x) &&
            Number.isFinite(y) &&
            x >= 0 &&
            y >= 0 &&
            x <= frameWidth &&
            y <= frameHeight
          ) {
            points.push({
              x,
              y,
              playerId,
              frame: Number(point.frame) || 0,
              time: Number(point.time_seconds) || 0,
            })
          }
        })
      }
    )

    return points
  }, [
    trajectoryData,
    selectedPlayer,
    frameWidth,
    frameHeight,
  ])

  // Group positions by player
  const chartSeries = useMemo(() => {
    const ids =
      selectedPlayer === 'all'
        ? playerOptions
        : [selectedPlayer]

    const maximum =
      selectedPlayer === 'all'
        ? MAX_POINTS_ALL
        : MAX_POINTS_SINGLE

    return ids.map((id, index) => {
      const originalPoints = heatmapPoints.filter(
        point => point.playerId === id
      )

      return {
        id,
        name: `Player ${id}`,
        color: PLAYER_COLORS[index % PLAYER_COLORS.length],
        data: samplePoints(originalPoints, maximum),
        total: originalPoints.length,
      }
    })
  }, [heatmapPoints, playerOptions, selectedPlayer])

  // Loading state
  if (loading) {
    return (
      <div className="heatmap-message">
        Loading player movement data...
      </div>
    )
  }

  // Error state
  if (error) {
    return (
      <div className="heatmap-error">
        <strong>Heatmap Error</strong>
        <p>{error}</p>
      </div>
    )
  }

  if (!trajectoryData) {
    return (
      <div className="heatmap-message">
        Select a completed match to view its heatmap.
      </div>
    )
  }

  return (
    <div className="player-heatmap">

      {/* Header */}
      <div className="heatmap-header">
        <div>
          <h2>Player Movement Heatmap</h2>
          <p>
            Explore player movement positions using tracking data.
          </p>
        </div>

        <select
          value={selectedPlayer}
          onChange={event =>
            setSelectedPlayer(event.target.value)
          }
          aria-label="Select player"
        >
          <option value="all">All Players</option>

          {playerOptions.map(id => (
            <option key={id} value={id}>
              Player {id}
            </option>
          ))}
        </select>
      </div>

      {/* Statistics */}
      <div className="heatmap-stats">

        <div className="summary-card">
          <h3>Players Tracked</h3>
          <p>
            {selectedPlayer === 'all'
              ? playerOptions.length
              : 1}
          </p>
        </div>

        <div className="summary-card">
          <h3>Recorded Positions</h3>
          <p>{heatmapPoints.length.toLocaleString()}</p>
        </div>

        <div className="summary-card">
          <h3>Video Resolution</h3>
          <p>{frameWidth} × {frameHeight}</p>
        </div>

        <div className="summary-card">
          <h3>Tracking Algorithm</h3>
          <p>
            {trajectoryData.tracking_algorithm || 'Unknown'}
          </p>
        </div>

      </div>

      {/* Chart heading */}
      <div className="heatmap-chart-heading">
        <div>
          <h3 className="heatmap-section-title">
            Movement Distribution
          </h3>
          <p>
            Each dot represents a sampled recorded position.
          </p>
        </div>

        <span className="heatmap-position-count">
          {heatmapPoints.length.toLocaleString()} recorded positions
        </span>
      </div>

      {/* Chart */}
      <div className="heatmap-chart">

        {heatmapPoints.length > 0 ? (
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart
              margin={{
                top: 15,
                right: 20,
                bottom: 30,
                left: 15,
              }}
            >

              <CartesianGrid
                stroke="#475569"
                strokeWidth={0.6}
                strokeOpacity={0.2}
                vertical={false}
                horizontal
              />

              <XAxis
                type="number"
                dataKey="x"
                name="X Position"
                domain={[0, frameWidth]}
                reversed
                tickCount={5}
                tick={{ fill: '#94a3b8', fontSize: 10 }}
                axisLine={{ stroke: '#475569', strokeWidth: 0.8 }}
                tickLine={false}
                tickFormatter={value =>
                  Number(value).toLocaleString()
                }
                label={{
                  value: 'Horizontal Position (pixels)',
                  position: 'insideBottom',
                  offset: -20,
                  fill: '#94a3b8',
                  fontSize: 11,
                }}
              />

              <YAxis
                type="number"
                dataKey="y"
                name="Y Position"
                domain={[0, frameHeight]}
                reversed
                tickCount={5}
                tick={{ fill: '#94a3b8', fontSize: 10 }}
                axisLine={{ stroke: '#475569', strokeWidth: 0.8 }}
                tickLine={false}
                tickFormatter={value =>
                  Number(value).toLocaleString()
                }
                width={60}
              />

              <Tooltip
                cursor={{
                  stroke: '#94a3b8',
                  strokeWidth: 0.7,
                  strokeDasharray: '3 5',
                }}
                content={({ active, payload }) => {
                  if (!active || !payload?.length) {
                    return null
                  }

                  const point = payload[0].payload

                  return (
                    <div className="heatmap-tooltip">
                      <strong>
                        Player {point.playerId}
                      </strong>

                      <p>
                        <span>X Position</span>
                        {point.x.toFixed(1)} px
                      </p>

                      <p>
                        <span>Y Position</span>
                        {point.y.toFixed(1)} px
                      </p>

                      <p>
                        <span>Frame</span>
                        {point.frame}
                      </p>

                      <p>
                        <span>Time</span>
                        {point.time.toFixed(3)} s
                      </p>
                    </div>
                  )
                }}
              />

              {chartSeries.map(series => (
                <Scatter
                  key={series.id}
                  name={series.name}
                  data={series.data}
                  fill={series.color}
                  shape={renderDot}
                  isAnimationActive={false}
                  line={false}
                />
              ))}

            </ScatterChart>
          </ResponsiveContainer>
        ) : (
          <div className="heatmap-empty">
            No valid movement positions found for this player.
          </div>
        )}

      </div>

      {/* Compact legend */}
      <div className="heatmap-legend">
        {chartSeries.map(series => (
          <div
            className="heatmap-legend-item"
            key={series.id}
          >
            <span
              className="heatmap-legend-dot"
              style={{
                backgroundColor: series.color,
              }}
            />
            {series.name}
          </div>
        ))}
      </div>

      <p className="comparison-note">
        The chart displays sampled player positions to improve
        readability. Statistics use all valid recorded positions.
        Coordinates are measured in original video pixels.
        This is a movement distribution visualization, not a
        calculated density heatmap.
      </p>

    </div>
  )
}
