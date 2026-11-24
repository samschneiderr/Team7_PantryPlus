import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

function ForgotPassword() {
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [error, setError] = useState('')
  const [success, setSuccess] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')

    if (!email || !newPassword || !confirmPassword) {
      setError('All fields are required')
      return
    }
    if (newPassword.length < 6) {
      setError('Password must be at least 6 characters')
      return
    }
    if (newPassword !== confirmPassword) {
      setError('Passwords do not match')
      return
    }

    const response = await fetch('/api/forgot-password', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, new_password: newPassword }),
    })

    if (response.ok) {
      setSuccess(true)
    } else {
      const data = await response.json()
      setError(data.error || 'Something went wrong')
    }
  }

  if (success) {
    return (
      <div className="page">
        <h1>Password Reset</h1>
        <p className="subtitle">If that email is on file, your password has been updated.</p>
        <button className="btn-primary" onClick={() => navigate('/login')}>
          Go to Login
        </button>
      </div>
    )
  }

  return (
    <div className="page">
      <h1>Forgot Password</h1>
      <p className="subtitle">Enter your account email and a new password</p>

      <form onSubmit={handleSubmit}>
        <div className="field">
          <label>Email</label>
          <input
            type="email"
            className="value"
            style={{ width: '100%', border: '1px solid var(--border)', outline: 'none' }}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>
        <div className="field">
          <label>New Password</label>
          <input
            type="password"
            className="value"
            style={{ width: '100%', border: '1px solid var(--border)', outline: 'none' }}
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
          />
        </div>
        <div className="field">
          <label>Confirm New Password</label>
          <input
            type="password"
            className="value"
            style={{ width: '100%', border: '1px solid var(--border)', outline: 'none' }}
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
          />
        </div>

        {error && <p style={{ color: '#c0392b', fontSize: '13px', marginBottom: '14px' }}>{error}</p>}

        <button type="submit" className="btn-primary">Reset Password</button>
      </form>

      <Link to="/login" className="see-all">Back to Login</Link>
    </div>
  )
}

export default ForgotPassword