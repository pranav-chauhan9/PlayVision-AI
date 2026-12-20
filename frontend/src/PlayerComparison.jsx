
import { useMemo } from 'react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  LineChart,
  Line,
  Legend,
} from 'recharts'

export default function PlayerComparison({ players = [] }) {
  // Prepare and sort player comparison data
  const chartData = useMemo(() => {
    if (!Array.isArray(players)) return []

    return players
      .map((player) => ({
        id: player.id,
        name: `Player ${player.id}`,
        distance: Number(player.distance) || 0,
        averageSpeed: Number(player.averageSpeed) || 0,
        maximumSpeed: Number(player.maximumSpeed) || 0,
      }))
      .sort((a, b) => b.distance - a.distance)
  }, [players])

  // Summary calculations
  const totalPlayers = chartData.length

  const highestPlayer = chartData[0]

  const averageDistance = totalPlayers
    ? chartData.reduce((sum, player) => sum + player.distance, 0) /
      totalPlayers
    : 0

  const averagePlayerSpeed = totalPlayers
    ? chartData.reduce((sum, player) => sum + player.averageSpeed, 0) /
      totalPlayers
    : 0

  const averageMaximumSpeed = totalPlayers
    ? chartData.reduce((sum, player) => sum + player.maximumSpeed, 0) /
      totalPlayers
    : 0

  // Performance leaders
  const highestDistancePlayer = [...chartData].sort(
    (a, b) => b.distance - a.distance
  )[0]

  const highestAverageSpeedPlayer = [...chartData].sort(
    (a, b) => b.averageSpeed - a.averageSpeed
  )[0]

  const highestMaximumSpeedPlayer = [...chartData].sort(
    (a, b) => b.maximumSpeed - a.maximumSpeed
  )[0]

  const insights = [
    {
      title: 'Highest Distance',
      player: highestDistancePlayer?.name || 'N/A',
      value: highestDistancePlayer
        ? `${highestDistancePlayer.distance.toFixed(2)} px`
        : '0.00 px',
    },
    {
      title: 'Highest Average Speed',
      player: highestAverageSpeedPlayer?.name || 'N/A',
      value: highestAverageSpeedPlayer
        ? `${highestAverageSpeedPlayer.averageSpeed.toFixed(2)} px/s`
        : '0.00 px/s',
    },
    {
      title: 'Highest Peak Speed',
      player: highestMaximumSpeedPlayer?.name || 'N/A',
      value: highestMaximumSpeedPlayer
        ? `${highestMaximumSpeedPlayer.maximumSpeed.toFixed(2)} px/s`
        : '0.00 px/s',
    },
  ]

  return (
    <div className="player-comparison">
      <h2>Player Performance Dashboard</h2>

      {/* Performance Summary */}
      <div className="comparison-summary">
        <div className="summary-card">
          <h3>Tracked Players</h3>
          <p>{totalPlayers}</p>
        </div>

        <div className="summary-card">
          <h3>Top Performer</h3>
          <p>{highestPlayer?.name || 'N/A'}</p>
        </div>

        <div className="summary-card">
          <h3>Average Distance</h3>
          <p>{averageDistance.toFixed(2)} px</p>
        </div>

        <div className="summary-card">
          <h3>Average Player Speed</h3>
          <p>{averagePlayerSpeed.toFixed(2)} px/s</p>
        </div>

        <div className="summary-card">
          <h3>Average Peak Speed</h3>
          <p>{averageMaximumSpeed.toFixed(2)} px/s</p>
        </div>
      </div>

      {/* AI Performance Insights */}
      <h3>Player Performance Insights</h3>

      <div className="comparison-summary">
        {insights.map((insight) => (
          <div className="summary-card" key={insight.title}>
            <h3>{insight.title}</h3>
            <p>{insight.player}</p>
            <span>{insight.value}</span>
          </div>
        ))}
      </div>

      {/* Distance Comparison */}
      <h3>Distance Comparison</h3>

      {totalPlayers > 0 ? (
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="name" />
            <YAxis />
            <Tooltip
              formatter={(value) => [
                `${Number(value).toFixed(2)} px`,
                'Total Distance',
              ]}
            />
            <Legend />

            <Bar
              dataKey="distance"
              name="Total Distance"
              fill="#3b82f6"
              radius={[6, 6, 0, 0]}
            />
          </BarChart>
        </ResponsiveContainer>
      ) : (
        <p>No player comparison data available.</p>
      )}

      {/* Speed Comparison */}
      <h3>Player Speed Comparison</h3>

      {totalPlayers > 0 ? (
        <ResponsiveContainer width="100%" height={300}>
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="name" />
            <YAxis />
            <Tooltip
              formatter={(value) => [
                `${Number(value).toFixed(2)} px/s`,
              ]}
            />
            <Legend />

            <Line
              type="monotone"
              dataKey="averageSpeed"
              name="Average Speed"
              stroke="#22c55e"
              strokeWidth={3}
              activeDot={{ r: 6 }}
            />

            <Line
              type="monotone"
              dataKey="maximumSpeed"
              name="Maximum Speed"
              stroke="#f59e0b"
              strokeWidth={3}
              activeDot={{ r: 6 }}
            />
          </LineChart>
        </ResponsiveContainer>
      ) : (
        <p>No speed comparison data available.</p>
      )}

      {/* Player Ranking Table */}
      <h3>Player Rankings</h3>

      {totalPlayers > 0 ? (
        <div className="comparison-table-wrapper">
          <table>
            <thead>
              <tr>
                <th>Rank</th>
                <th>Player ID</th>
                <th>Total Distance (px)</th>
                <th>Average Speed (px/s)</th>
                <th>Maximum Speed (px/s)</th>
              </tr>
            </thead>

            <tbody>
              {chartData.map((player, index) => (
                <tr key={player.id}>
                  <td>
                    {index === 0 ? '🥇 #1' : `#${index + 1}`}
                  </td>

                  <td>{player.id}</td>

                  <td>{player.distance.toFixed(2)}</td>

                  <td>{player.averageSpeed.toFixed(2)}</td>

                  <td>{player.maximumSpeed.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p>No player rankings available.</p>
      )}

      {/* Measurement Note */}
      <p className="comparison-note">
        Note: Distance is calculated from video pixel coordinates.
        Speed is measured in pixels per second (px/s), not real-world
        metres or metres per second. These values are estimates based
        on the available tracking points.
      </p>
    </div>
  )
}
