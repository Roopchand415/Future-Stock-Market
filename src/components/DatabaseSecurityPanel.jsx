import { useState, useEffect, useCallback, useMemo } from 'react'
import axios from 'axios'
import { Database, ShieldCheck, Lock, LogIn, UserPlus, LogOut, RefreshCw, Activity, Users, KeyRound } from 'lucide-react'

export default function DatabaseSecurityPanel({ authToken, authUser, onAuthChange, initialAuthMode = 'login' }) {
  const [dbOverview, setDbOverview] = useState(null)
  const [secStatus, setSecStatus] = useState(null)
  const [adminUsers, setAdminUsers] = useState(null)
  const [adminError, setAdminError] = useState(null)
  const [loading, setLoading] = useState(true)
  const [authMode, setAuthMode] = useState(initialAuthMode) // 'login' | 'register' | 'forgot'
  const [username, setUsername] = useState('')
  const [email, setEmail] = useState('')
  const [identifier, setIdentifier] = useState('')
  const [password, setPassword] = useState('')
  const [resetCode, setResetCode] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [forgotStep, setForgotStep] = useState(1) // 1 = request code, 2 = verify & reset
  const [demoCodeBanner, setDemoCodeBanner] = useState(null)
  const [showChangePw, setShowChangePw] = useState(false)
  const [currentPw, setCurrentPw] = useState('')
  const [authMsg, setAuthMsg] = useState(null)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    setAuthMode(initialAuthMode)
  }, [initialAuthMode])

  const headers = useMemo(
    () => (authToken ? { Authorization: `Bearer ${authToken}` } : {}),
    [authToken]
  )

  const fetchOverview = useCallback(async () => {
    setLoading(true)
    setAdminError(null)
    try {
      const [dbRes, secRes] = await Promise.all([
        axios.get('/api/database/overview', { headers }),
        axios.get('/api/security/status', { headers }),
      ])
      setDbOverview(dbRes.data)
      setSecStatus(secRes.data)

      if (authUser?.role === 'admin' && authToken) {
        try {
          const usersRes = await axios.get('/api/admin/users', { headers })
          setAdminUsers(usersRes.data.users || [])
        } catch (uErr) {
          setAdminUsers(null)
          setAdminError(uErr.response?.data?.error || 'Admin access required to view user directory.')
        }
      } else {
        setAdminUsers(null)
      }
    } catch {
      // ignore transient error
    } finally {
      setLoading(false)
    }
  }, [headers, authUser, authToken])

  useEffect(() => {
    fetchOverview()
  }, [fetchOverview])

  const handleAuthSubmit = async (e) => {
    e.preventDefault()
    setAuthMsg(null)
    setSubmitting(true)
    try {
      if (authMode === 'register') {
        const res = await axios.post('/api/auth/register', { username, email, password })
        onAuthChange(res.data.token, res.data.user)
        setAuthMsg({ type: 'success', text: `Registered & signed in as '${res.data.user.username}' (Role: ${res.data.user.role}).` })
        setUsername('')
        setEmail('')
        setPassword('')
      } else {
        const res = await axios.post('/api/auth/login', { identifier, password })
        onAuthChange(res.data.token, res.data.user)
        setAuthMsg({ type: 'success', text: `Signed in as '${res.data.user.username}' (Role: ${res.data.user.role}).` })
        setIdentifier('')
        setPassword('')
      }
      setTimeout(fetchOverview, 150)
    } catch (err) {
      setAuthMsg({
        type: 'error',
        text: err.response?.data?.error || 'Authentication failed.'
      })
    } finally {
      setSubmitting(false)
    }
  }

  const handleRoleToggle = async (targetUser) => {
    const nextRole = targetUser.role === 'admin' ? 'analyst' : 'admin'
    try {
      await axios.patch(`/api/admin/users/${targetUser.id}/role`, { role: nextRole }, { headers })
      fetchOverview()
    } catch (err) {
      setAdminError(err.response?.data?.error || 'Could not update role.')
    }
  }

  const handleForgotSubmit = async (e) => {
    e.preventDefault()
    setAuthMsg(null)
    setSubmitting(true)
    try {
      if (forgotStep === 1) {
        const res = await axios.post('/api/auth/forgot-password', { identifier })
        setDemoCodeBanner(res.data?.demo_reset_code || null)
        setForgotStep(2)
        setAuthMsg({ type: 'success', text: res.data?.message || 'Reset code generated (valid 15 minutes).' })
      } else {
        if (newPassword !== confirmPassword) {
          setAuthMsg({ type: 'error', text: 'New password and confirmation do not match.' })
          setSubmitting(false)
          return
        }
        const res = await axios.post('/api/auth/reset-password', {
          identifier,
          reset_code: resetCode,
          new_password: newPassword,
        })
        setAuthMsg({ type: 'success', text: res.data?.message || 'Password reset! You can now sign in.' })
        setAuthMode('login')
        setForgotStep(1)
        setResetCode('')
        setNewPassword('')
        setConfirmPassword('')
        setDemoCodeBanner(null)
      }
    } catch (err) {
      setAuthMsg({ type: 'error', text: err.response?.data?.error || 'Password reset failed.' })
    } finally {
      setSubmitting(false)
    }
  }

  const handleChangePassword = async (e) => {
    e.preventDefault()
    setAuthMsg(null)
    if (newPassword !== confirmPassword) {
      setAuthMsg({ type: 'error', text: 'New password and confirmation do not match.' })
      return
    }
    setSubmitting(true)
    try {
      const res = await axios.post(
        '/api/auth/change-password',
        { current_password: currentPw, new_password: newPassword },
        { headers }
      )
      setAuthMsg({ type: 'success', text: res.data?.message || 'Password updated.' })
      setShowChangePw(false)
      setCurrentPw('')
      setNewPassword('')
      setConfirmPassword('')
    } catch (err) {
      setAuthMsg({ type: 'error', text: err.response?.data?.error || 'Could not update password.' })
    } finally {
      setSubmitting(false)
    }
  }

  const handleLogout = () => {
    onAuthChange(null, null)
    setAdminUsers(null)
    setShowChangePw(false)
    setAuthMsg({ type: 'success', text: 'Signed out. Switched back to guest workspace.' })
    setTimeout(fetchOverview, 150)
  }

  const activeRole = authUser?.role || 'guest'

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      {/* Top Action Header */}
      <div className="card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ margin: 0, fontSize: '1.15rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Database size={18} color="#3b82f6" />
            <ShieldCheck size={18} color="#10b981" />
            Database Persistence, Authentication &amp; CIA-RBAC Security
          </h2>
          <p style={{ margin: '0.3rem 0 0 0', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
            SQLite 3 relational store, Register/Sign-In system, CIA-based Role-Based Access Control (Guest / Analyst / Admin), and user activity tracking.
          </p>
        </div>
        <button onClick={fetchOverview} disabled={loading} className="btn btn-secondary btn-sm">
          <RefreshCw size={13} /> {loading ? 'Refreshing...' : 'Refresh Telemetry'}
        </button>
      </div>

      {/* SECTION 1: REGISTER & SIGN IN + ROLE STATUS */}
      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '0.85rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            <Lock size={16} color="#10b981" />
            <h3 style={{ margin: 0, fontSize: '1.05rem' }}>
              Account Sign In &amp; Registration
            </h3>
            <span
              style={{
                fontSize: '0.7rem',
                fontWeight: 'bold',
                padding: '0.15rem 0.5rem',
                borderRadius: '6px',
                background: activeRole === 'admin' ? 'rgba(139,92,246,0.2)' : (activeRole === 'analyst' ? 'rgba(16,185,129,0.18)' : 'rgba(156,163,175,0.18)'),
                color: activeRole === 'admin' ? '#a78bfa' : (activeRole === 'analyst' ? '#10b981' : 'var(--text-secondary)')
              }}
            >
              ACTIVE ROLE: {activeRole.toUpperCase()}
            </span>
          </div>

          {authUser ? (
            <div style={{ display: 'flex', gap: '0.45rem' }}>
              <button type="button" onClick={() => setShowChangePw(!showChangePw)} className="btn btn-secondary btn-sm">
                <KeyRound size={13} /> Change Password
              </button>
              <button onClick={handleLogout} className="btn btn-ghost btn-sm">
                <LogOut size={13} /> Sign Out ({authUser.username})
              </button>
            </div>
          ) : (
            <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
              <button
                type="button"
                onClick={() => { setAuthMode('login'); setAuthMsg(null) }}
                className={`tab-btn ${authMode === 'login' ? 'is-active' : ''}`}
                style={{ height: '32px', fontSize: '0.78rem' }}
              >
                <LogIn size={13} /> Sign In
              </button>
              <button
                type="button"
                onClick={() => { setAuthMode('register'); setAuthMsg(null) }}
                className={`tab-btn ${authMode === 'register' ? 'is-active' : ''}`}
                style={{ height: '32px', fontSize: '0.78rem' }}
              >
                <UserPlus size={13} /> Register
              </button>
              <button
                type="button"
                onClick={() => { setAuthMode('forgot'); setForgotStep(1); setDemoCodeBanner(null); setAuthMsg(null) }}
                className={`tab-btn ${authMode === 'forgot' ? 'is-active' : ''}`}
                style={{ height: '32px', fontSize: '0.78rem' }}
              >
                <KeyRound size={13} /> Forgot Password
              </button>
            </div>
          )}
        </div>

        {authUser ? (
          <>
            <div className="panel-inset" style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.75rem', fontSize: '0.82rem' }}>
              <div>
                Signed in as <strong>{authUser.username}</strong> ({authUser.email || 'system'}) • Role: <strong>{authUser.role}</strong>
              </div>
              <div style={{ color: 'var(--text-secondary)' }}>
                Sign-ins recorded: <strong>{authUser.login_count ?? 1}</strong> • Last IP: <code>{authUser.last_ip || '127.0.0.1'}</code>
              </div>
            </div>
            {showChangePw && (
              <form onSubmit={handleChangePassword} style={{ marginTop: '0.85rem', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: '0.75rem', alignItems: 'end' }}>
                <div>
                  <label style={{ display: 'block', fontSize: '0.72rem', color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>Current Password</label>
                  <input type="password" required value={currentPw} onChange={(e) => setCurrentPw(e.target.value)} className="input-field" />
                </div>
                <div>
                  <label style={{ display: 'block', fontSize: '0.72rem', color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>New Password</label>
                  <input type="password" required minLength={6} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} className="input-field" />
                </div>
                <div>
                  <label style={{ display: 'block', fontSize: '0.72rem', color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>Confirm New Password</label>
                  <input type="password" required minLength={6} value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} className="input-field" />
                </div>
                <button type="submit" disabled={submitting} className="btn">
                  {submitting ? 'Updating...' : 'Update Password'}
                </button>
              </form>
            )}
          </>
        ) : authMode === 'forgot' ? (
          <>
            <form onSubmit={handleForgotSubmit} style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: '0.75rem', alignItems: 'end' }}>
              <div>
                <label style={{ display: 'block', fontSize: '0.72rem', color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>Username or Email</label>
                <input
                  type="text"
                  required
                  value={identifier}
                  onChange={(e) => setIdentifier(e.target.value)}
                  placeholder="username or email"
                  className="input-field"
                />
              </div>

              {forgotStep === 2 && (
                <>
                  <div>
                    <label style={{ display: 'block', fontSize: '0.72rem', color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>6-Digit Reset Code</label>
                    <input
                      type="text"
                      required
                      value={resetCode}
                      onChange={(e) => setResetCode(e.target.value)}
                      placeholder="123456"
                      className="input-field"
                    />
                  </div>
                  <div>
                    <label style={{ display: 'block', fontSize: '0.72rem', color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>New Password</label>
                    <input
                      type="password"
                      required
                      minLength={6}
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      placeholder="min 6 chars"
                      className="input-field"
                    />
                  </div>
                  <div>
                    <label style={{ display: 'block', fontSize: '0.72rem', color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>Confirm Password</label>
                    <input
                      type="password"
                      required
                      minLength={6}
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="confirm password"
                      className="input-field"
                    />
                  </div>
                </>
              )}

              <button type="submit" disabled={submitting} className="btn">
                {submitting ? 'Processing...' : (forgotStep === 1 ? 'Send Reset Code' : 'Reset Password')}
              </button>
            </form>
            {demoCodeBanner && (
              <div style={{ marginTop: '0.75rem', padding: '0.6rem 0.85rem', borderRadius: '8px', background: 'rgba(59,130,246,0.12)', border: '1px solid rgba(59,130,246,0.3)', fontSize: '0.8rem', color: '#93c5fd' }}>
                🔐 <strong>Reset Code (SMTP Offline / Academic Demo Delivery):</strong>{' '}
                <code style={{ fontSize: '0.95rem', fontWeight: 'bold', color: '#fff' }}>{demoCodeBanner}</code> (expires in 15 minutes)
              </div>
            )}
          </>
        ) : (
          <>
            <form onSubmit={handleAuthSubmit} style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: '0.75rem', alignItems: 'end' }}>
              {authMode === 'register' ? (
                <>
                  <div>
                    <label style={{ display: 'block', fontSize: '0.72rem', color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>Username</label>
                    <input
                      type="text"
                      required
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                      placeholder="e.g. roopchand"
                      className="input-field"
                    />
                  </div>
                  <div>
                    <label style={{ display: 'block', fontSize: '0.72rem', color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>Email</label>
                    <input
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="analyst@example.com"
                      className="input-field"
                    />
                  </div>
                </>
              ) : (
                <div>
                  <label style={{ display: 'block', fontSize: '0.72rem', color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>Username or Email</label>
                  <input
                    type="text"
                    required
                    value={identifier}
                    onChange={(e) => setIdentifier(e.target.value)}
                    placeholder="username or email"
                    className="input-field"
                  />
                </div>
              )}

              <div>
                <label style={{ display: 'block', fontSize: '0.72rem', color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>Password (min 6 chars)</label>
                <input
                  type="password"
                  required
                  minLength={6}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="input-field"
                />
              </div>

              <button type="submit" disabled={submitting} className="btn">
                {submitting ? 'Authenticating...' : (authMode === 'register' ? 'Create Analyst Account' : 'Sign In')}
              </button>
            </form>
            <div style={{ marginTop: '0.65rem', fontSize: '0.74rem', color: 'var(--text-muted)' }}>
              <KeyRound size={12} style={{ verticalAlign: 'text-bottom', marginRight: '4px' }} />
              Admin inspection credentials (default seeded): username <code>admin</code> / password <code>Admin@123</code> (override via env vars). Registering creates a standard <code>analyst</code> account.
            </div>
          </>
        )}

        {authMsg && (
          <div style={{ marginTop: '0.65rem', fontSize: '0.8rem', color: authMsg.type === 'error' ? '#ef4444' : '#10b981' }}>
            {authMsg.text}
          </div>
        )}
      </div>

      {/* SECTION 2: WHO IS SIGNING IN / REGISTERING (ADMIN DIRECTORY) */}
      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.75rem' }}>
          <h3 style={{ margin: 0, fontSize: '1.05rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            <Users size={17} color="#a78bfa" /> Registered Users &amp; Sign-In Activity Tracker
          </h3>
          <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
            Protected by <code>@require_role('admin')</code> (CIA Confidentiality)
          </span>
        </div>

        {activeRole !== 'admin' ? (
          <div className="banner-neutral">
            🔒 <strong>CIA-RBAC Restricted:</strong> Only <strong>Admin</strong> accounts can view who registered and signed in across the system. Sign in as <code>admin</code> (<code>Admin@123</code>) to inspect the user directory, login counts, IPs, and full audit trail.
          </div>
        ) : adminError ? (
          <div className="banner-error">{adminError}</div>
        ) : !adminUsers?.length ? (
          <div className="banner-neutral">No users found.</div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Username</th>
                  <th>Email</th>
                  <th>Role</th>
                  <th>Registered At</th>
                  <th>Last Sign-In</th>
                  <th>Logins</th>
                  <th>Last IP</th>
                  <th>RBAC Action</th>
                </tr>
              </thead>
              <tbody>
                {adminUsers.map((u) => (
                  <tr key={u.id}>
                    <td>#{u.id}</td>
                    <td style={{ fontWeight: '600' }}>{u.username}</td>
                    <td style={{ color: 'var(--text-secondary)' }}>{u.email}</td>
                    <td>
                      <span
                        style={{
                          fontSize: '0.68rem',
                          fontWeight: 'bold',
                          padding: '0.12rem 0.45rem',
                          borderRadius: '4px',
                          background: u.role === 'admin' ? 'rgba(139,92,246,0.2)' : 'rgba(16,185,129,0.18)',
                          color: u.role === 'admin' ? '#a78bfa' : '#10b981'
                        }}
                      >
                        {u.role.toUpperCase()}
                      </span>
                    </td>
                    <td style={{ fontSize: '0.74rem', color: 'var(--text-secondary)' }}>{u.created_at}</td>
                    <td style={{ fontSize: '0.74rem', color: 'var(--text-secondary)' }}>{u.last_login_at || 'Never'}</td>
                    <td style={{ fontWeight: '600' }}>{u.login_count ?? 0}</td>
                    <td className="mono" style={{ fontSize: '0.74rem' }}>{u.last_ip || '—'}</td>
                    <td>
                      {u.id !== authUser?.id ? (
                        <button
                          onClick={() => handleRoleToggle(u)}
                          className="btn btn-secondary btn-sm"
                          style={{ height: '26px', fontSize: '0.72rem', padding: '0 8px' }}
                        >
                          Make {u.role === 'admin' ? 'Analyst' : 'Admin'}
                        </button>
                      ) : (
                        <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Current</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* SECTION 3: CIA ROLE-BASED ACCESS CONTROL MATRIX & SECURITY CONTROLS */}
      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '1rem' }}>
          <h3 style={{ margin: 0, fontSize: '1.05rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            <ShieldCheck size={17} color="#10b981" /> CIA Triad &amp; Role-Based Access Control (RBAC)
          </h3>
          {secStatus?.rate_limiter && (
            <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
              Rate-Limit Buckets: <strong>{secStatus.rate_limiter.active_buckets}</strong> • Blocked: <strong>{secStatus.rate_limiter.total_blocked_requests}</strong>
            </span>
          )}
        </div>

        {/* RBAC Role Cards */}
        {secStatus?.rbac_matrix && (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '0.85rem', marginBottom: '1.25rem' }}>
            {Object.entries(secStatus.rbac_matrix).map(([roleName, spec]) => {
              const isCurrent = activeRole === roleName
              return (
                <div
                  key={roleName}
                  className="panel-inset"
                  style={{
                    borderColor: isCurrent ? '#3b82f6' : 'var(--border)',
                    background: isCurrent ? 'rgba(59,130,246,0.08)' : 'var(--bg-deepest)'
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.4rem' }}>
                    <strong style={{ textTransform: 'uppercase', fontSize: '0.85rem' }}>{roleName}</strong>
                    {isCurrent && (
                      <span style={{ fontSize: '0.68rem', fontWeight: 'bold', color: '#60a5fa' }}>YOU</span>
                    )}
                  </div>
                  <div style={{ fontSize: '0.74rem', color: '#10b981', marginBottom: '0.3rem' }}>
                    {spec.permissions.map((p, i) => <div key={i}>✓ {p}</div>)}
                  </div>
                  {spec.restricted?.length > 0 && (
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                      {spec.restricted.map((r, i) => <div key={i}>✕ {r}</div>)}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}

        {/* CIA Controls Table */}
        {secStatus?.cia_controls && (
          <div style={{ overflowX: 'auto', marginBottom: '1.25rem' }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>CIA Dimension</th>
                  <th>Control</th>
                  <th>Implementation Detail</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {secStatus.cia_controls.map((c, idx) => (
                  <tr key={idx}>
                    <td style={{ fontWeight: '600' }}>{c.dimension}</td>
                    <td>{c.control}</td>
                    <td style={{ color: 'var(--text-secondary)', fontSize: '0.78rem' }}>{c.detail}</td>
                    <td>
                      <span style={{ fontSize: '0.68rem', fontWeight: 'bold', padding: '0.12rem 0.45rem', borderRadius: '4px', background: 'rgba(16,185,129,0.18)', color: '#10b981' }}>
                        {c.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Security Audit Log */}
        <div className="panel-inset" style={{ overflowX: 'auto' }}>
          <h4 style={{ margin: '0 0 0.6rem 0', fontSize: '0.9rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <Activity size={14} color="#60a5fa" /> Security &amp; Auth Audit Log
            {secStatus?.rbac_restricted && (
              <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)', fontWeight: 'normal' }}>
                ({activeRole === 'analyst' ? 'Showing your events only — Admin sees all users' : 'Sign in to view audit events'})
              </span>
            )}
          </h4>
          {!secStatus?.audit_logs?.length ? (
            <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
              {activeRole === 'guest'
                ? 'Guest role cannot inspect security audit logs. Sign in as Analyst or Admin.'
                : 'No audit events recorded yet for this scope.'}
            </div>
          ) : (
            <table className="data-table">
              <thead>
                <tr>
                  <th>Timestamp</th>
                  <th>Event</th>
                  <th>Actor</th>
                  <th>IP</th>
                  <th>Detail</th>
                  <th>Level</th>
                </tr>
              </thead>
              <tbody>
                {secStatus.audit_logs.slice(0, 15).map((log) => (
                  <tr key={log.id}>
                    <td style={{ fontSize: '0.74rem', color: 'var(--text-secondary)', whiteSpace: 'nowrap' }}>{log.created_at}</td>
                    <td style={{ fontWeight: '600', fontSize: '0.76rem' }}>{log.event_type}</td>
                    <td>{log.actor}</td>
                    <td className="mono" style={{ fontSize: '0.74rem' }}>{log.ip_address}</td>
                    <td style={{ fontSize: '0.76rem', color: 'var(--text-secondary)' }}>{log.detail}</td>
                    <td>
                      <span
                        style={{
                          fontSize: '0.68rem',
                          fontWeight: 'bold',
                          padding: '0.1rem 0.4rem',
                          borderRadius: '4px',
                          background: log.status === 'WARN' ? 'rgba(239,68,68,0.18)' : 'rgba(59,130,246,0.18)',
                          color: log.status === 'WARN' ? '#ef4444' : '#60a5fa'
                        }}
                      >
                        {log.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* SECTION 4: DATABASE ARCHITECTURE & LIVE RECORDS */}
      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '1rem' }}>
          <h3 style={{ margin: 0, fontSize: '1.05rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            <Database size={17} color="#60a5fa" /> Database Persistence Layer (SQLite 3)
          </h3>
          {dbOverview && activeRole !== 'guest' && (
            <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
              Scope: <strong>{dbOverview.db_file}</strong> {dbOverview.size_kb != null ? `(${dbOverview.size_kb} KB)` : ''} • Workspace: <strong>{dbOverview.user_key}</strong>
            </span>
          )}
        </div>

        {activeRole === 'guest' ? (
          <div className="banner-neutral">
            🔒 <strong>Privacy Isolation:</strong> Database records and personal paper-trading tables are hidden in Guest mode. Sign in as an <strong>Analyst</strong> to view your own isolated records, or as <strong>Admin</strong> for full database telemetry.
          </div>
        ) : (
          <>
            {dbOverview?.table_counts && (
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(145px, 1fr))', gap: '0.75rem', marginBottom: '1.25rem' }}>
                {Object.entries(dbOverview.table_counts).map(([tbl, count]) => (
                  <div key={tbl} className="panel-inset">
                    <span className="metric-label">{tbl}</span>
                    <div style={{ fontSize: '1.35rem', fontWeight: '600', marginTop: '0.25rem', color: '#60a5fa' }}>
                      {count}
                    </div>
                  </div>
                ))}
              </div>
            )}

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1rem' }}>
              <div className="panel-inset" style={{ overflowX: 'auto' }}>
                <h4 style={{ margin: '0 0 0.6rem 0', fontSize: '0.9rem' }}>Recent Persisted Forecasts</h4>
                {!dbOverview?.recent_forecasts?.length ? (
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                    Run any AI forecast to store predictions in SQLite.
                  </div>
                ) : (
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Symbol</th>
                        <th>Model</th>
                        <th>Day-7 Target</th>
                        <th>Hit Rate</th>
                      </tr>
                    </thead>
                    <tbody>
                      {dbOverview.recent_forecasts.slice(0, 6).map((f) => (
                        <tr key={f.id}>
                          <td style={{ fontWeight: '600' }}>{f.symbol} ({f.interval})</td>
                          <td style={{ fontSize: '0.74rem', color: 'var(--text-secondary)' }}>{f.model_type}</td>
                          <td>${Number(f.predicted_day7).toFixed(2)}</td>
                          <td>{f.hit_rate_pct != null ? `${f.hit_rate_pct}%` : '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>

              <div className="panel-inset" style={{ overflowX: 'auto' }}>
                <h4 style={{ margin: '0 0 0.6rem 0', fontSize: '0.9rem' }}>Tracked Assets Registry</h4>
                {!dbOverview?.tracked_assets?.length ? (
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                    Queried symbols appear here automatically.
                  </div>
                ) : (
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Symbol</th>
                        <th>Type</th>
                        <th>Source</th>
                        <th>Last Price</th>
                      </tr>
                    </thead>
                    <tbody>
                      {dbOverview.tracked_assets.slice(0, 6).map((a) => (
                        <tr key={a.symbol}>
                          <td style={{ fontWeight: '600' }}>{a.symbol}</td>
                          <td style={{ textTransform: 'capitalize' }}>{a.asset_type}</td>
                          <td style={{ fontSize: '0.74rem', color: 'var(--text-secondary)' }}>{a.data_source}</td>
                          <td>{a.last_price != null ? `$${Number(a.last_price).toFixed(2)}` : '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
