import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useUser } from '../UserContext'

function getGreeting() {
  const hour = new Date().getHours()
  if (hour >= 5 && hour < 12) return 'Good morning'
  if (hour >= 12 && hour < 17) return 'Good afternoon'
  if (hour >= 17 && hour < 21) return 'Good evening'
  return 'Good night'
}

function Home() {
  const { currentUser } = useUser()
  const navigate = useNavigate()
  const [items, setItems] = useState([])

  useEffect(() => {
    if (!currentUser) return
    fetch(`/api/items?user_id=${currentUser.id}`)
      .then(response => response.json())
      .then(setItems)
  }, [currentUser])

  if (!currentUser) {
    return (
      <div className="page">
        <h1>Home</h1>
        <p className="subtitle">You're not logged in yet</p>
        <button className="btn-primary" onClick={() => navigate('/login')}>
          Go to Login
        </button>
      </div>
    )
  }

  const activeItems = items.filter(item => item.status === 'active')
  const expiringSoon = activeItems.filter(item => item.days_left !== null && item.days_left <= 3)
  const snapshot = [...activeItems].sort((a, b) => a.quantity - b.quantity).slice(0, 5)
  const firstName = currentUser.name.split(' ')[0]

  return (
    <div className="page">
      <h1>PantryPlus</h1>
      <p className="subtitle">{getGreeting()}, {firstName} 👋</p>

      <div className="scan-actions">
        <Link to="/scan" className="btn-scan">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/>
            <circle cx="12" cy="13" r="4"/>
          </svg>
          Scan Food
        </Link>
        <Link to="/add" className="btn-manual">
          + Add Manually
        </Link>
      </div>

      {activeItems.length === 0 ? (
        <div className="empty">
          <p>Your pantry is empty.</p>
          <p>Tap <strong>Scan Food</strong> above to add your first item.</p>
        </div>
      ) : (
        <>
          <div className="section-label">Expiring Soon</div>
          <div className="settings-list">
            {expiringSoon.length === 0 ? (
              <div className="settings-row"><span className="settings-value">Nothing expiring soon</span></div>
            ) : (
              expiringSoon.map(item => (
                <div className="settings-row" key={item.id}>
                  <span>{item.name}</span>
                  <span className="expiring">{item.days_left} {item.days_left === 1 ? "day" : "days"} left</span>
                </div>
              ))
            )}
          </div>

          <div className="section-label">Inventory Snapshot</div>
          <div className="settings-list">
            {snapshot.map(item => (
              <div className="settings-row" key={item.id}>
                <span>{item.name}</span>
                <span className="settings-value">{item.quantity} left</span>
              </div>
            ))}
          </div>
          <Link to="/inventory" className="see-all">See all inventory ›</Link>
        </>
      )}
    </div>
  )
}

export default Home