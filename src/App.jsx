import { useState, useEffect, useRef, lazy, Suspense } from 'react'
import axios from 'axios'
import { Search, Activity, TrendingUp, DollarSign, BarChart2, Star, ShieldAlert, Target, Award, Plus, Trash2, Cpu, GitCompare, Wallet, Database, LogIn, UserPlus, LogOut, ShieldCheck } from 'lucide-react'
import MarketChatbot from './components/MarketChatbot'
import PaperTrading from './components/PaperTrading'
import DatabaseSecurityPanel from './components/DatabaseSecurityPanel'

const StockChart = lazy(() => import('./components/StockChart'))
const TradingViewWidget = lazy(() => import('./components/TradingViewWidget'))

const DEFAULT_WATCHLIST = ['BTC', 'ETH', 'SOL', 'AAPL', 'TSLA', 'NVDA', 'XAUUSD']

function App() {
  const [symbol, setSymbol] = useState('AAPL')
  const [searchInput, setSearchInput] = useState('')
  const [data, setData] = useState(null)
  const [predictions, setPredictions] = useState(null)
  const [backtestMetrics, setBacktestMetrics] = useState(null)
  const [predictionRiskLevels, setPredictionRiskLevels] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadingPred, setLoadingPred] = useState(false)
  const [error, setError] = useState(null)
  const [currentStats, setCurrentStats] = useState(null)
  const [viewMode, setViewMode] = useState('analytics')
  const [selectedInterval, setSelectedInterval] = useState('1d')
  const [gruResult, setGruResult] = useState(null)
  const [loadingGru, setLoadingGru] = useState(false)
  const [compareResult, setCompareResult] = useState(null)
  const [loadingCompare, setLoadingCompare] = useState(false)
  const [modelAgreementPct, setModelAgreementPct] = useState(null)
  const [manualDirection, setManualDirection] = useState('auto') // 'auto' | 'BUY' | 'SELL'
  const [activeTab, setActiveTab] = useState('overview') // 'overview' | 'signals' | 'compare' | 'paper' | 'db_security'
  const [authTabMode, setAuthTabMode] = useState('login')
  const [predError, setPredError] = useState(null)
  const [authToken, setAuthToken] = useState(() => {
    try { return localStorage.getItem('fs_auth_token') || null } catch { return null }
  })
  const [authUser, setAuthUser] = useState(() => {
    try {
      const raw = localStorage.getItem('fs_auth_user')
      return raw ? JSON.parse(raw) : null
    } catch { return null }
  })

  const handleAuthChange = (token, user) => {
    setAuthToken(token)
    setAuthUser(user)
    try {
      if (token && user) {
        localStorage.setItem('fs_auth_token', token)
        localStorage.setItem('fs_auth_user', JSON.stringify(user))
      } else {
        localStorage.removeItem('fs_auth_token')
        localStorage.removeItem('fs_auth_user')
      }
    } catch {
      // ignore storage errors
    }
  }

  // Request cancellation refs
  const abortControllerRef = useRef(null)
  const predAbortRef = useRef(null)

  // Watchlist state backed by LocalStorage
  const [watchlist, setWatchlist] = useState(() => {
    try {
      const saved = localStorage.getItem('future_stocks_watchlist')
      return saved ? JSON.parse(saved) : DEFAULT_WATCHLIST
    } catch (e) {
      return DEFAULT_WATCHLIST
    }
  })

  // Position Sizing Calculator state
  const [accountEquity, setAccountEquity] = useState(10000)
  const [riskPercent, setRiskPercent] = useState(1.0)

  useEffect(() => {
    try {
      localStorage.setItem('future_stocks_watchlist', JSON.stringify(watchlist))
    } catch (e) {
      console.error('Failed to save watchlist:', e)
    }
  }, [watchlist])

  // Validate stored auth token on startup so stale/expired tokens don't show a false signed-in state
  useEffect(() => {
    if (!authToken) return
    axios.get('/api/auth/me', { headers: { Authorization: `Bearer ${authToken}` } })
      .then((res) => {
        if (!res.data?.authenticated) {
          handleAuthChange(null, null)
        } else if (res.data?.user) {
          setAuthUser(res.data.user)
          try {
            localStorage.setItem('fs_auth_user', JSON.stringify(res.data.user))
          } catch {}
        }
      })
      .catch(() => {})
  }, [authToken])

  // Sync watchlist from SQLite database ONLY when authenticated
  useEffect(() => {
    if (!authToken) return
    const headers = { Authorization: `Bearer ${authToken}` }
    axios.get('/api/watchlist', { headers })
      .then((res) => {
        if (Array.isArray(res.data?.watchlist) && res.data.watchlist.length > 0) {
          setWatchlist(res.data.watchlist)
        }
      })
      .catch(() => { /* keep local watchlist */ })
  }, [authToken])

  const toggleWatchlist = async (sym) => {
    const cleanSym = sym.toUpperCase()
    const removing = watchlist.includes(cleanSym)
    if (removing) {
      setWatchlist(watchlist.filter(s => s !== cleanSym))
    } else {
      setWatchlist([...watchlist, cleanSym])
    }
    if (!authToken) return
    const headers = { Authorization: `Bearer ${authToken}` }
    if (removing) {
      try { await axios.delete(`/api/watchlist/${cleanSym}`, { headers }) } catch {}
    } else {
      try { await axios.post('/api/watchlist', { symbol: cleanSym }, { headers }) } catch {}
    }
  }

  const fetchData = async (sym, intervalVal = selectedInterval) => {
    // Cancel in-flight request if user rapidly changed symbols
    if (abortControllerRef.current) {
      abortControllerRef.current.abort()
    }
    const controller = new AbortController()
    abortControllerRef.current = controller

    setLoading(true)
    setError(null)
    setPredictions(null)
    setBacktestMetrics(null)
    setPredictionRiskLevels(null)
    setGruResult(null)
    setCompareResult(null)
    setModelAgreementPct(null)
    if (predAbortRef.current) {
      predAbortRef.current.abort()
    }
    try {
      const res = await axios.get(`/api/stock/${sym}?interval=${intervalVal}`, {
        signal: controller.signal
      })
      setData(res.data)
      setCurrentStats(res.data.stats)
      setSymbol(res.data.symbol)

      if (res.data.symbol === 'XAUUSD' || res.data.symbol === 'GC=F' || res.data.symbol.includes('USD')) {
        setViewMode('tradingview')
      }
    } catch (err) {
      if (axios.isCancel(err) || err.name === 'CanceledError') {
        return // Ignore aborted requests
      }
      setError(err.response?.data?.error || "Failed to fetch data. Is the backend running?")
    } finally {
      setLoading(false)
    }
  }

  const fetchCurrentPrice = async () => {
    if (!symbol || document.visibilityState !== 'visible') return
    try {
      const res = await axios.get(`/api/price/${symbol}`)
      if (res.data.price) {
        setCurrentStats(prev => ({
          ...prev,
          close: res.data.price,
          high: Math.max(prev?.high || 0, res.data.price),
          low: Math.min(prev?.low || res.data.price, res.data.price)
        }))
      }
    } catch (err) {
      // Graceful poll error handling
    }
  }

  const fetchPrediction = async (modelType) => {
    if (!data) return
    if (predAbortRef.current) predAbortRef.current.abort()
    const controller = new AbortController()
    predAbortRef.current = controller

    setLoadingPred(true)
    setPredError(null)
    try {
      const res = await axios.get(`/api/predict/${symbol}?model=${modelType}&interval=${selectedInterval}`, {
        signal: controller.signal
      })
      setPredictions(res.data.predictions)
      setBacktestMetrics(res.data.backtest_metrics)
      setPredictionRiskLevels(res.data.risk_levels)
      setModelAgreementPct(res.data.model_agreement_pct ?? null)
      setViewMode('analytics')
    } catch (err) {
      if (axios.isCancel(err) || err.name === 'CanceledError') return
      console.error(err)
      setPredError("Prediction failed: " + (err.response?.data?.error || "Check backend connection"))
    } finally {
      setLoadingPred(false)
    }
  }

  const fetchGruPrediction = async () => {
    if (!data) return
    if (predAbortRef.current) predAbortRef.current.abort()
    const controller = new AbortController()
    predAbortRef.current = controller

    setLoadingGru(true)
    setGruResult(null)
    setPredError(null)
    try {
      const res = await axios.get(`/api/predict/gru?symbol=${symbol}&interval=${selectedInterval}`, {
        signal: controller.signal
      })
      setGruResult(res.data)
      if (Array.isArray(res.data?.predictions) && res.data.predictions.length > 0 && res.data.predictions[0].date) {
        setPredictions(res.data.predictions)
      }
      setViewMode('analytics')
    } catch (err) {
      if (axios.isCancel(err) || err.name === 'CanceledError') return
      console.error(err)
      setPredError("GRU prediction failed: " + (err.response?.data?.error || "Check backend / data availability"))
    } finally {
      setLoadingGru(false)
    }
  }

  const fetchModelComparison = async () => {
    if (!data) return
    if (predAbortRef.current) predAbortRef.current.abort()
    const controller = new AbortController()
    predAbortRef.current = controller

    setLoadingCompare(true)
    setCompareResult(null)
    setPredError(null)
    try {
      const res = await axios.get(`/api/compare/${symbol}?interval=${selectedInterval}`, {
        signal: controller.signal
      })
      setCompareResult(res.data)
    } catch (err) {
      if (axios.isCancel(err) || err.name === 'CanceledError') return
      console.error(err)
      setPredError("Model comparison failed: " + (err.response?.data?.error || "Check backend connection"))
    } finally {
      setLoadingCompare(false)
    }
  }

  useEffect(() => {
    fetchData('AAPL', '1d')
  }, [])

  // Smart Polling: 10-second interval, paused when browser tab is hidden
  useEffect(() => {
    if (!symbol || !data) return

    let pollInterval = null
    const startPolling = () => {
      if (pollInterval) clearInterval(pollInterval)
      pollInterval = setInterval(() => {
        if (document.visibilityState === 'visible') {
          fetchCurrentPrice()
        }
      }, 10000)
    }

    startPolling()

    const handleVisibilityChange = () => {
      if (document.visibilityState === 'visible') {
        fetchCurrentPrice()
        startPolling()
      } else {
        if (pollInterval) clearInterval(pollInterval)
      }
    }

    document.addEventListener('visibilitychange', handleVisibilityChange)
    return () => {
      if (pollInterval) clearInterval(pollInterval)
      document.removeEventListener('visibilitychange', handleVisibilityChange)
    }
  }, [symbol, data])

  const handleIntervalChange = (newInterval) => {
    setSelectedInterval(newInterval)
    fetchData(symbol, newInterval)
  }

  const handleSearch = (e) => {
    e.preventDefault()
    if (searchInput) {
      fetchData(searchInput, selectedInterval)
      setSearchInput('')
    }
  }

  const latest = data?.data?.[data?.data?.length - 1] || {}
  const previous = data?.data?.[data?.data?.length - 2] || {}

  const livePrice = currentStats?.close ?? latest?.Close ?? 0
  const liveChange = currentStats && latest?.Close ? livePrice - latest.Close : (latest?.Close && previous?.Close ? latest.Close - previous.Close : 0)
  const liveChangePercent = currentStats && latest ? (liveChange / latest.Close) * 100 : (latest && previous ? ((latest.Close - previous.Close) / previous.Close) * 100 : 0)

  // Dynamic Stop Loss & Take Profit Aligned with Trade Direction
  const activeRiskLevels = predictionRiskLevels || data?.risk_levels
  const autoDir = activeRiskLevels?.direction || (data?.signals?.signal?.includes('SELL') ? 'SELL' : (data?.signals?.signal?.includes('BUY') ? 'BUY' : 'NEUTRAL'))
  const effectiveDirection = manualDirection === 'auto' ? autoDir : manualDirection

  const isShortTrade = effectiveDirection === 'SELL'
  const isNeutralTrade = effectiveDirection === 'NEUTRAL'

  const currentATR = activeRiskLevels?.atr || (livePrice * 0.015)
  const stopLossDistance = currentATR * 1.5

  const defaultSL = isShortTrade ? (livePrice + stopLossDistance) : (livePrice - stopLossDistance)
  const defaultTP1 = isShortTrade ? Math.max(0.01, livePrice - 2.0 * stopLossDistance) : (livePrice + 2.0 * stopLossDistance)
  const defaultTP2 = isShortTrade ? Math.max(0.01, livePrice - 3.0 * stopLossDistance) : (livePrice + 3.0 * stopLossDistance)

  const stopLossVal = (activeRiskLevels && activeRiskLevels.direction === effectiveDirection)
    ? activeRiskLevels.stop_loss
    : defaultSL

  const tp1Val = (activeRiskLevels && activeRiskLevels.direction === effectiveDirection)
    ? activeRiskLevels.take_profit_1
    : defaultTP1

  const tp2Val = (activeRiskLevels && activeRiskLevels.direction === effectiveDirection)
    ? activeRiskLevels.take_profit_2
    : defaultTP2

  const maxRiskAmount = (accountEquity * (riskPercent / 100.0))
  const suggestedUnits = stopLossDistance > 0 ? (maxRiskAmount / stopLossDistance) : 0
  const positionValue = suggestedUnits * livePrice

  return (
    <div className="container">
      {/* Upper-Rightmost Market AI Chatbot */}
      <MarketChatbot symbol={symbol} interval={selectedInterval} />

      {/* Top Navbar */}
      <div className="header" style={{ marginBottom: '1.5rem', flexWrap: 'wrap', gap: '1rem', paddingRight: '9.5rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div style={{ background: 'var(--accent)', padding: '0.5rem', borderRadius: '8px', display: 'flex' }}>
            <Activity color="white" size={24} />
          </div>
          <div>
            <h1 style={{ margin: 0, fontSize: '1.4rem' }}>Future Stock Market</h1>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
              Quant-AI Forecasting & Risk Intelligence Engine
            </span>
          </div>
        </div>

        {/* Global Search & Interval Controls */}
        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap' }}>
          {/* Interval Selector */}
          <div style={{ display: 'flex', background: 'var(--bg-card)', padding: '0.2rem', borderRadius: '8px', border: '1px solid var(--border)' }}>
            {['1m', '5m', '15m', '1h', '1d'].map((iv) => (
              <button
                key={iv}
                onClick={() => handleIntervalChange(iv)}
                style={{
                  background: selectedInterval === iv ? 'var(--accent)' : 'transparent',
                  color: selectedInterval === iv ? 'white' : 'var(--text-secondary)',
                  border: 'none',
                  padding: '0.25rem 0.6rem',
                  borderRadius: '6px',
                  cursor: 'pointer',
                  fontSize: '0.75rem',
                  fontWeight: selectedInterval === iv ? 'bold' : 'normal',
                  transition: 'all 0.2s'
                }}
              >
                {iv.toUpperCase()}
              </button>
            ))}
          </div>

          <form onSubmit={handleSearch} className="search-form" style={{ display: 'flex', gap: '0.5rem' }}>
            <div style={{ position: 'relative', display: 'flex', alignItems: 'center' }}>
              <Search size={16} style={{ position: 'absolute', left: '10px', color: 'var(--text-secondary)' }} />
              <input
                type="text"
                className="input"
                style={{ paddingLeft: '2rem', width: '180px' }}
                placeholder="Ticker (e.g. BTC, NVDA)..."
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
              />
            </div>
            <button type="submit" className="btn">Search</button>
          </form>

          {/* Header Account / Auth Controls (Always Visible) */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            {authUser ? (
              <>
                <button
                  type="button"
                  onClick={() => setActiveTab('db_security')}
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '0.35rem',
                    height: '36px',
                    padding: '0 0.7rem',
                    borderRadius: '8px',
                    border: '1px solid rgba(16,185,129,0.35)',
                    background: 'rgba(16,185,129,0.12)',
                    color: '#10b981',
                    fontSize: '0.76rem',
                    fontWeight: '600',
                    cursor: 'pointer'
                  }}
                >
                  <ShieldCheck size={14} />
                  {authUser.username} ({String(authUser.role || 'analyst').toUpperCase()})
                </button>
                <button
                  type="button"
                  onClick={() => handleAuthChange(null, null)}
                  className="btn btn-ghost btn-sm"
                  title="Sign Out"
                >
                  <LogOut size={13} />
                </button>
              </>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => { setAuthTabMode('login'); setActiveTab('db_security') }}
                  className="btn btn-secondary btn-sm"
                >
                  <LogIn size={13} /> Sign In
                </button>
                <button
                  type="button"
                  onClick={() => { setAuthTabMode('register'); setActiveTab('db_security') }}
                  className="btn btn-sm"
                  style={{ background: '#3b82f6', color: '#fff' }}
                >
                  <UserPlus size={13} /> Register
                </button>
              </>
            )}
          </div>
        </div>
      </div>

      {/* Watchlist Bar */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1.5rem', overflowX: 'auto', paddingBottom: '0.4rem' }}>
        <span style={{ fontSize: '0.75rem', fontWeight: 'bold', color: 'var(--text-secondary)', display: 'flex', alignItems: 'center', gap: '0.3rem', flexShrink: 0 }}>
          <Star size={14} color="#f59e0b" fill="#f59e0b" /> WATCHLIST:
        </span>
        {watchlist.map((fav) => (
          <div
            key={fav}
            style={{
              display: 'flex',
              alignItems: 'center',
              background: symbol === fav ? 'rgba(59, 130, 246, 0.2)' : 'var(--bg-card)',
              border: symbol === fav ? '1px solid var(--accent)' : '1px solid var(--border)',
              borderRadius: '20px',
              padding: '0.2rem 0.6rem',
              gap: '0.4rem',
              cursor: 'pointer',
              flexShrink: 0
            }}
          >
            <span
              onClick={() => fetchData(fav)}
              style={{ fontSize: '0.75rem', fontWeight: '600', color: symbol === fav ? 'var(--accent)' : 'var(--text-primary)' }}
            >
              {fav}
            </span>
            <Trash2
              size={12}
              style={{ opacity: 0.5, cursor: 'pointer' }}
              onClick={(e) => {
                e.stopPropagation()
                toggleWatchlist(fav)
              }}
            />
          </div>
        ))}
        {symbol && !watchlist.includes(symbol) && (
          <button
            onClick={() => toggleWatchlist(symbol)}
            style={{
              background: 'transparent',
              border: '1px dashed var(--border)',
              borderRadius: '20px',
              padding: '0.2rem 0.6rem',
              fontSize: '0.75rem',
              color: 'var(--text-secondary)',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '0.2rem'
            }}
          >
            <Plus size={12} /> Add {symbol}
          </button>
        )}
      </div>

      {/* Always-Visible Section Navigation Tabs */}
      <div style={{ display: 'flex', gap: '0.6rem', marginBottom: '1.25rem', flexWrap: 'wrap', borderBottom: '1px solid var(--border)', paddingBottom: '0.75rem' }}>
        {[
          { id: 'overview', label: 'Overview & Forecast', icon: <Activity size={15} /> },
          { id: 'signals', label: 'AI Signals & Risk', icon: <ShieldAlert size={15} /> },
          { id: 'compare', label: 'Model Compare', icon: <GitCompare size={15} /> },
          { id: 'paper', label: 'Paper Trading', icon: <Wallet size={15} /> },
          { id: 'db_security', label: 'Database & Security', icon: <Database size={15} /> }
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.45rem',
              padding: '0.5rem 0.95rem',
              borderRadius: '8px',
              border: activeTab === tab.id ? 'none' : '1px solid var(--border)',
              background: activeTab === tab.id ? 'var(--accent)' : 'var(--bg-card)',
              color: activeTab === tab.id ? '#fff' : 'var(--text-secondary)',
              fontWeight: activeTab === tab.id ? '700' : '500',
              fontSize: '0.84rem',
              cursor: 'pointer'
            }}
          >
            {tab.icon}
            {tab.label}
          </button>
        ))}
      </div>

      {/* Independent Tabs (Always Accessible Even While Market Data Loads) */}
      {activeTab === 'db_security' && (
        <div style={{ marginBottom: '1.25rem' }}>
          <DatabaseSecurityPanel
            authToken={authToken}
            authUser={authUser}
            onAuthChange={handleAuthChange}
            initialAuthMode={authTabMode}
          />
        </div>
      )}

      {activeTab === 'paper' && (
        <div style={{ marginBottom: '1.25rem' }}>
          <PaperTrading
            symbol={data?.symbol || symbol}
            livePrice={livePrice}
            riskLevels={activeRiskLevels}
            marketStatus={data?.market_status}
            authToken={authToken}
            authUser={authUser}
            onSelectSymbol={(sym) => {
              fetchData(sym, selectedInterval)
              setActiveTab('overview')
            }}
            onOpenAuth={(mode) => {
              setAuthTabMode(mode || 'login')
              setActiveTab('db_security')
            }}
            onAuthExpired={() => {
              handleAuthChange(null, null)
              setAuthTabMode('login')
              setActiveTab('db_security')
            }}
          />
        </div>
      )}

      {activeTab !== 'db_security' && activeTab !== 'paper' && error && <div className="error">{error}</div>}

      {activeTab !== 'db_security' && activeTab !== 'paper' && (loading ? (
        <div style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-secondary)' }}>
          <Activity className="animate-spin" size={32} style={{ margin: '0 auto 1rem' }} />
          <div>Retrieving market data & computing quantitative indicators...</div>
        </div>
      ) : data ? (
        <>

          {/* Key Metric Header Cards (Always Visible) */}
          <div className="grid">
            {/* Live Price Card */}
            <div className="card">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <div>
                  <span className="metric-label">{data.company || symbol}</span>
                  <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.5rem', marginTop: '0.4rem' }}>
                    <span className="metric-value price-update" style={{ fontSize: '1.8rem', fontWeight: 'bold' }}>
                      ${livePrice.toFixed(2)}
                    </span>
                    <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                      [{selectedInterval.toUpperCase()}]
                    </span>
                  </div>
                </div>
                <button
                  onClick={() => toggleWatchlist(symbol)}
                  style={{ background: 'transparent', border: 'none', cursor: 'pointer', padding: 0 }}
                >
                  <Star size={20} color="#f59e0b" fill={watchlist.includes(symbol) ? '#f59e0b' : 'transparent'} />
                </button>
              </div>
              <div style={{ marginTop: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', fontSize: '0.85rem', color: liveChange >= 0 ? 'var(--success)' : 'var(--danger)' }}>
                {liveChange >= 0 ? '▲' : '▼'} ${Math.abs(liveChange).toFixed(2)} ({liveChangePercent.toFixed(2)}%)
                <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>• Source: {data.data_source}</span>
                {data.market_status && (
                  <span style={{
                    fontSize: '0.68rem',
                    fontWeight: 'bold',
                    padding: '0.1rem 0.45rem',
                    borderRadius: '4px',
                    background: data.market_status.is_open ? 'rgba(16, 185, 129, 0.15)' : 'rgba(239, 68, 68, 0.15)',
                    color: data.market_status.is_open ? '#10b981' : '#ef4444'
                  }}>
                    {data.market_status.status} ({data.market_status.session})
                  </span>
                )}
              </div>
            </div>

            {/* Trading Signal Card */}
            <div className="card">
              <span className="metric-label">Signal Recommendation</span>
              <div style={{ marginTop: '0.4rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <span style={{
                  fontSize: '1.25rem',
                  fontWeight: '800',
                  color: data.signals?.signal.includes('BUY') ? 'var(--success)' : (data.signals?.signal.includes('SELL') ? 'var(--danger)' : 'var(--text-primary)')
                }}>
                  {data.signals?.signal || 'NEUTRAL'}
                </span>
                <span style={{
                  fontSize: '0.75rem',
                  padding: '0.2rem 0.5rem',
                  borderRadius: '6px',
                  background: 'rgba(255, 255, 255, 0.05)',
                  border: '1px solid var(--border)'
                }}>
                  Confidence: {data.signals?.confidence}
                </span>
              </div>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginTop: '0.5rem' }}>
                {data.signals?.strategy} • Horiz: {data.signals?.estimated_duration}
              </div>
            </div>

            {/* News Sentiment Impact */}
            {data?.sentiment && (
              <div className="card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span className="metric-label">News Sentiment (VADER)</span>
                  <span style={{
                    fontSize: '0.72rem',
                    fontWeight: 'bold',
                    padding: '0.15rem 0.5rem',
                    borderRadius: '6px',
                    background: data.sentiment.impact_type === 'positive' ? 'rgba(16, 185, 129, 0.15)' : (data.sentiment.impact_type === 'negative' ? 'rgba(239, 68, 68, 0.15)' : 'rgba(156, 163, 175, 0.15)'),
                    color: data.sentiment.impact_type === 'positive' ? 'var(--success)' : (data.sentiment.impact_type === 'negative' ? 'var(--danger)' : 'var(--text-secondary)')
                  }}>
                    {data.sentiment.label}
                  </span>
                </div>
                <div style={{ fontSize: '1.4rem', fontWeight: 'bold', marginTop: '0.4rem', color: data.sentiment.score > 0 ? 'var(--success)' : (data.sentiment.score < 0 ? 'var(--danger)' : 'var(--text-primary)') }}>
                  {data.sentiment.score > 0 ? '+' : ''}{data.sentiment.score.toFixed(2)}
                </div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', marginTop: '0.4rem' }}>
                  {data.sentiment.impact_direction}
                </div>
              </div>
            )}
          </div>

          {/* TAB 2: AI Signals & Risk */}
          {activeTab === 'signals' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', marginTop: '1.25rem' }}>
              {data.signals?.analysis && (
                <div className="card" style={{ overflowX: 'auto' }}>
                  <h3 style={{ margin: '0 0 0.85rem 0', fontSize: '1.05rem' }}>
                    Technical & Sentiment Indicator Breakdown — {data.symbol}
                  </h3>
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.84rem', textAlign: 'left' }}>
                    <thead>
                      <tr style={{ borderBottom: '1px solid var(--border)', color: 'var(--text-secondary)' }}>
                        <th style={{ padding: '0.5rem' }}>Indicator</th>
                        <th style={{ padding: '0.5rem' }}>Value</th>
                        <th style={{ padding: '0.5rem' }}>Signal</th>
                        <th style={{ padding: '0.5rem' }}>Condition</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.signals.analysis.map((row, idx) => (
                        <tr key={idx} style={{ borderBottom: '1px solid rgba(255,255,255,0.05)' }}>
                          <td style={{ padding: '0.5rem', fontWeight: '600' }}>{row.name}</td>
                          <td style={{ padding: '0.5rem' }}>{row.value}</td>
                          <td style={{
                            padding: '0.5rem',
                            fontWeight: 'bold',
                            color: row.signal.includes('BUY') ? 'var(--success)' : (row.signal.includes('SELL') ? 'var(--danger)' : 'var(--text-secondary)')
                          }}>
                            {row.signal}
                          </td>
                          <td style={{ padding: '0.5rem', color: 'var(--text-secondary)' }}>{row.condition}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

            {/* Position Sizing & Risk Management Calculator */}
            <div className="card" style={{ background: 'linear-gradient(135deg, rgba(30, 41, 59, 0.7), rgba(15, 23, 42, 0.7))', border: '1px solid rgba(59, 130, 246, 0.2)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.75rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                  <ShieldAlert size={20} color="#3b82f6" />
                  <h3 style={{ margin: 0, fontSize: '1.1rem' }}>Position Sizing & Risk Calculator</h3>
                  
                  {/* Trade Setup Bias Badge */}
                  <span style={{
                    fontSize: '0.75rem',
                    fontWeight: '700',
                    padding: '0.2rem 0.6rem',
                    borderRadius: '6px',
                    background: isShortTrade ? 'rgba(239, 68, 68, 0.2)' : (isNeutralTrade ? 'rgba(234, 179, 8, 0.2)' : 'rgba(16, 185, 129, 0.2)'),
                    color: isShortTrade ? '#ef4444' : (isNeutralTrade ? '#eab308' : '#10b981'),
                    border: `1px solid ${isShortTrade ? '#ef4444' : (isNeutralTrade ? '#eab308' : '#10b981')}`
                  }}>
                    {isShortTrade ? '🔴 SHORT (SELL) TRADE SETUP' : (isNeutralTrade ? '⚪ NEUTRAL SETUP (RANGE-BOUND)' : '🟢 LONG (BUY) TRADE SETUP')}
                  </span>
                </div>

                {/* Direction Switcher Toggle & Capital Inputs */}
                <div style={{ display: 'flex', gap: '1rem', alignItems: 'center', flexWrap: 'wrap' }}>
                  {/* Direction Mode Toggle */}
                  <div style={{ display: 'flex', background: 'rgba(0,0,0,0.3)', padding: '0.2rem', borderRadius: '6px', border: '1px solid var(--border)' }}>
                    <button
                      onClick={() => setManualDirection('auto')}
                      style={{
                        background: manualDirection === 'auto' ? 'var(--accent)' : 'transparent',
                        color: manualDirection === 'auto' ? '#fff' : 'var(--text-secondary)',
                        border: 'none',
                        padding: '0.2rem 0.5rem',
                        borderRadius: '4px',
                        cursor: 'pointer',
                        fontSize: '0.72rem',
                        fontWeight: manualDirection === 'auto' ? 'bold' : 'normal'
                      }}
                    >
                      AI Auto ({autoDir})
                    </button>
                    <button
                      onClick={() => setManualDirection('BUY')}
                      style={{
                        background: manualDirection === 'BUY' ? '#10b981' : 'transparent',
                        color: manualDirection === 'BUY' ? '#000' : 'var(--text-secondary)',
                        border: 'none',
                        padding: '0.2rem 0.5rem',
                        borderRadius: '4px',
                        cursor: 'pointer',
                        fontSize: '0.72rem',
                        fontWeight: manualDirection === 'BUY' ? 'bold' : 'normal'
                      }}
                    >
                      Long (Buy)
                    </button>
                    <button
                      onClick={() => setManualDirection('SELL')}
                      style={{
                        background: manualDirection === 'SELL' ? '#ef4444' : 'transparent',
                        color: manualDirection === 'SELL' ? '#fff' : 'var(--text-secondary)',
                        border: 'none',
                        padding: '0.2rem 0.5rem',
                        borderRadius: '4px',
                        cursor: 'pointer',
                        fontSize: '0.72rem',
                        fontWeight: manualDirection === 'SELL' ? 'bold' : 'normal'
                      }}
                    >
                      Short (Sell)
                    </button>
                  </div>

                  <label style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                    Capital ($):
                    <input
                      type="number"
                      value={accountEquity}
                      onChange={(e) => setAccountEquity(Number(e.target.value))}
                      style={{ width: '85px', marginLeft: '0.4rem', padding: '0.2rem 0.4rem', background: 'rgba(255,255,255,0.05)', border: '1px solid var(--border)', color: 'white', borderRadius: '4px' }}
                    />
                  </label>
                  <label style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                    Risk %:
                    <input
                      type="number"
                      step="0.1"
                      value={riskPercent}
                      onChange={(e) => setRiskPercent(Number(e.target.value))}
                      style={{ width: '55px', marginLeft: '0.4rem', padding: '0.2rem 0.4rem', background: 'rgba(255,255,255,0.05)', border: '1px solid var(--border)', color: 'white', borderRadius: '4px' }}
                    />
                  </label>
                </div>
              </div>

              {/* Position Sizing Cards */}
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '1rem' }}>
                <div style={{ background: 'rgba(0,0,0,0.2)', padding: '0.75rem', borderRadius: '8px' }}>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Max Risk ($)</div>
                  <div style={{ fontSize: '1.1rem', fontWeight: 'bold', color: 'var(--danger)' }}>${maxRiskAmount.toFixed(2)}</div>
                </div>

                {/* Stop Loss Card */}
                <div style={{ background: 'rgba(0,0,0,0.2)', padding: '0.75rem', borderRadius: '8px', borderLeft: '3px solid var(--danger)' }}>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                    Stop Loss ({isShortTrade ? 'Above Entry' : 'Below Entry'}: 1.5× ATR)
                  </div>
                  <div style={{ fontSize: '1.1rem', fontWeight: 'bold', color: 'var(--danger)' }}>${stopLossVal.toFixed(2)}</div>
                </div>

                {/* Take Profit 1 */}
                <div style={{ background: 'rgba(16,185,129,0.1)', padding: '0.75rem', borderRadius: '8px', borderLeft: '3px solid #10b981' }}>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                    Take Profit 1 <span style={{ background: '#10b981', color: '#000', borderRadius: '4px', padding: '0 5px', fontSize: '0.7rem', fontWeight: 'bold' }}>1:2 R/R</span>
                  </div>
                  <div style={{ fontSize: '1.1rem', fontWeight: 'bold', color: '#10b981' }}>${tp1Val.toFixed(2)}</div>
                </div>

                {/* Take Profit 2 */}
                <div style={{ background: 'rgba(5,150,105,0.1)', padding: '0.75rem', borderRadius: '8px', borderLeft: '3px solid #059669' }}>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                    Take Profit 2 <span style={{ background: '#059669', color: '#fff', borderRadius: '4px', padding: '0 5px', fontSize: '0.7rem', fontWeight: 'bold' }}>1:3 R/R</span>
                  </div>
                  <div style={{ fontSize: '1.1rem', fontWeight: 'bold', color: '#059669' }}>${tp2Val.toFixed(2)}</div>
                </div>

                <div style={{ background: 'rgba(0,0,0,0.2)', padding: '0.75rem', borderRadius: '8px' }}>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Suggested Position Size</div>
                  <div style={{ fontSize: '1.1rem', fontWeight: 'bold', color: '#60a5fa' }}>{suggestedUnits.toFixed(2)} Units</div>
                </div>

                <div style={{ background: 'rgba(0,0,0,0.2)', padding: '0.75rem', borderRadius: '8px' }}>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Total Capital Allocated</div>
                  <div style={{ fontSize: '1.1rem', fontWeight: 'bold' }}>${positionValue.toFixed(2)}</div>
                </div>
              </div>

              {/* Neutral Consolidation Guidance Banner */}
              {isNeutralTrade && (
                <div style={{ marginTop: '0.75rem', padding: '0.6rem 0.8rem', background: 'rgba(234, 179, 8, 0.08)', borderRadius: '6px', border: '1px solid rgba(234, 179, 8, 0.3)', fontSize: '0.78rem', color: '#eab308' }}>
                  ⚠️ <strong>Consolidation Notice:</strong> Technical momentum is neutral/ranging. Conservative traders wait for a breakout.
                  {activeRiskLevels?.neutral_breakout_buy && (
                    <span style={{ marginLeft: '0.5rem', color: 'var(--text-primary)' }}>
                      • Breakout Buy: &gt; ${activeRiskLevels.neutral_breakout_buy.trigger} (TP: ${activeRiskLevels.neutral_breakout_buy.take_profit_1})
                      • Breakdown Sell: &lt; ${activeRiskLevels.neutral_breakdown_sell.trigger} (TP: ${activeRiskLevels.neutral_breakdown_sell.take_profit_1})
                    </span>
                  )}
                </div>
              )}
            </div>
            </div>
          )}

          {/* TAB 1: Overview & Forecast */}
          {activeTab === 'overview' && (
            <>
          {/* Chart View Switcher */}
          <div style={{ display: 'flex', gap: '1rem', marginTop: '1.5rem' }}>
            <button
              className="btn"
              style={{ background: viewMode === 'analytics' ? 'var(--accent)' : 'var(--bg-card)', border: viewMode === 'analytics' ? 'none' : '1px solid var(--border)' }}
              onClick={() => setViewMode('analytics')}
            >
              <Activity size={18} style={{ marginRight: '0.5rem', verticalAlign: 'text-bottom' }} />
              Quantitative Analytics & Chart
            </button>
            <button
              className="btn"
              style={{ background: viewMode === 'tradingview' ? 'var(--accent)' : 'var(--bg-card)', border: viewMode === 'tradingview' ? 'none' : '1px solid var(--border)' }}
              onClick={() => setViewMode('tradingview')}
            >
              <BarChart2 size={18} style={{ marginRight: '0.5rem', verticalAlign: 'text-bottom' }} />
              TradingView Live Chart
            </button>
          </div>

          <Suspense fallback={<div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-secondary)' }}>Loading chart engine...</div>}>
            {viewMode === 'analytics' ? (
              <StockChart
                data={data.data}
                predictions={predictions}
                symbol={data.symbol}
                company={data.company}
                riskLevels={activeRiskLevels}
              />
            ) : (
              <TradingViewWidget symbol={data.symbol} />
            )}
          </Suspense>

          {/* AI Forecast & Backtest Validation Section */}
          <div className="card" style={{ marginTop: '2rem' }}>
            <div className="header" style={{ marginBottom: '1rem', flexWrap: 'wrap', gap: '1rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.8rem', flexWrap: 'wrap' }}>
                <h3 style={{ margin: 0 }}>AI Forecast Generator</h3>
                {backtestMetrics && !backtestMetrics.insufficient_data && (
                  <span style={{ fontSize: '0.75rem', background: 'rgba(16, 185, 129, 0.15)', color: 'var(--success)', border: '1px solid rgba(16, 185, 129, 0.3)', padding: '0.2rem 0.6rem', borderRadius: '6px', fontWeight: 'bold' }}>
                    🎯 Walk-Forward Hit Rate: {backtestMetrics.hit_rate_pct}% (Baseline: {backtestMetrics.baseline_majority_hit_rate || 50}%, Edge: {backtestMetrics.edge_over_baseline > 0 ? '+' : ''}{backtestMetrics.edge_over_baseline}%)
                  </span>
                )}
                {backtestMetrics?.insufficient_data && (
                  <span style={{ fontSize: '0.75rem', background: 'rgba(239, 68, 68, 0.1)', color: 'var(--text-secondary)', padding: '0.2rem 0.6rem', borderRadius: '6px' }}>
                    ℹ️ Walk-Forward requires ≥40 historical bars
                  </span>
                )}
              </div>
              <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap' }}>
                <button className="btn" disabled={loadingPred} onClick={() => fetchPrediction('linear')}>
                  {loadingPred ? 'Thinking...' : 'Linear Momentum Model'}
                </button>
                <button className="btn" disabled={loadingPred} style={{ background: '#8b5cf6' }} onClick={() => fetchPrediction('lstm')}>
                  {loadingPred ? 'Computing Ensemble...' : '⚡ Hybrid Ensemble (MLP+RF+Ridge+XGB+LightGBM)'}
                </button>
                <button className="btn" disabled={loadingGru} style={{ background: '#0ea5e9' }} onClick={fetchGruPrediction}>
                  <Cpu size={15} style={{ marginRight: '0.4rem', verticalAlign: 'text-bottom' }} />
                  {loadingGru ? 'Training GRU...' : 'GRU Deep Learning (PyTorch)'}
                </button>
                <button className="btn" disabled={loadingCompare} style={{ background: '#10b981' }} onClick={fetchModelComparison}>
                  <GitCompare size={15} style={{ marginRight: '0.4rem', verticalAlign: 'text-bottom' }} />
                  {loadingCompare ? 'Benchmarking...' : 'Compare All Models'}
                </button>
              </div>
            </div>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', margin: 0 }}>
              Generates a 7-day direct path return forecast with 95% dynamic EWMA volatility confidence corridors, validated via leak-free walk-forward testing.
            </p>
            {predError && (
              <div className="banner-error" style={{ marginTop: '0.85rem', marginBottom: 0 }}>
                {predError}
              </div>
            )}

            {/* Model Comparison Table */}
            {compareResult && compareResult.models && (
              <div style={{ marginTop: '1rem', padding: '1rem', background: 'rgba(16,185,129,0.06)', borderRadius: '8px', border: '1px solid rgba(16,185,129,0.25)', overflowX: 'auto' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                  <strong style={{ color: '#10b981' }}>📊 Walk-Forward Model Benchmark ({compareResult.symbol} • {compareResult.interval.toUpperCase()})</strong>
                  <span style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                    Last Close: ${compareResult.last_close?.toFixed(2)} • Source: {compareResult.data_source}
                  </span>
                </div>
                <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem', textAlign: 'left' }}>
                  <thead>
                    <tr style={{ borderBottom: '1px solid var(--border)', color: 'var(--text-secondary)' }}>
                      <th style={{ padding: '0.5rem' }}>Model</th>
                      <th style={{ padding: '0.5rem' }}>Day-7 Target</th>
                      <th style={{ padding: '0.5rem' }}>7d Change</th>
                      <th style={{ padding: '0.5rem' }}>Hit Rate</th>
                      <th style={{ padding: '0.5rem' }}>RMSE</th>
                      <th style={{ padding: '0.5rem' }}>MAPE</th>
                      <th style={{ padding: '0.5rem' }}>Sharpe</th>
                      <th style={{ padding: '0.5rem' }}>Max DD</th>
                    </tr>
                  </thead>
                  <tbody>
                    {compareResult.models.map((m, i) => (
                      <tr key={i} style={{ borderBottom: '1px solid rgba(255,255,255,0.05)' }}>
                        <td style={{ padding: '0.5rem', fontWeight: '600' }}>{m.model}</td>
                        <td style={{ padding: '0.5rem' }}>${m.day7_price?.toFixed(2)}</td>
                        <td style={{ padding: '0.5rem', color: m.day7_change_pct >= 0 ? '#10b981' : '#ef4444' }}>
                          {m.day7_change_pct >= 0 ? '+' : ''}{m.day7_change_pct?.toFixed(2)}%
                        </td>
                        <td style={{ padding: '0.5rem', fontWeight: 'bold', color: (m.hit_rate_pct ?? 0) >= 52 ? '#10b981' : 'var(--text-primary)' }}>
                          {m.hit_rate_pct != null ? `${m.hit_rate_pct}%` : '—'}
                        </td>
                        <td style={{ padding: '0.5rem' }}>{m.rmse != null ? m.rmse : '—'}</td>
                        <td style={{ padding: '0.5rem' }}>{m.mape != null ? `${m.mape}%` : '—'}</td>
                        <td style={{ padding: '0.5rem' }}>{m.sharpe_ratio != null ? m.sharpe_ratio : '—'}</td>
                        <td style={{ padding: '0.5rem' }}>{m.max_drawdown_pct != null ? `${m.max_drawdown_pct}%` : '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {/* GRU Result Panel */}
            {gruResult && (
              <div style={{ marginTop: '1rem', padding: '1rem', background: 'rgba(14,165,233,0.08)', borderRadius: '8px', border: '1px solid rgba(14,165,233,0.3)' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.75rem' }}>
                  <strong style={{ color: '#0ea5e9' }}>🧠 GRU Deep Learning — 7-Day Forecast</strong>
                  <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                    Val Directional Accuracy: <strong style={{ color: '#10b981' }}>{gruResult.val_directional_accuracy_pct}%</strong>
                    &nbsp;|&nbsp;Seq Len: {gruResult.seq_len} bars
                  </span>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(100px, 1fr))', gap: '0.5rem' }}>
                  {gruResult.predictions?.map((p, i) => (
                    <div key={i} style={{ background: 'rgba(0,0,0,0.2)', padding: '0.5rem', borderRadius: '6px', textAlign: 'center' }}>
                      <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Day {p.day}</div>
                      <div style={{ fontWeight: 'bold', fontSize: '0.95rem' }}>${p.price?.toFixed(2)}</div>
                      <div style={{ fontSize: '0.75rem', color: p.change_pct >= 0 ? '#10b981' : '#ef4444' }}>
                        {p.change_pct >= 0 ? '+' : ''}{p.change_pct?.toFixed(2)}%
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* 7-Day Prediction Table */}
          {predictions && predictions.length > 0 && (
            <div className="card animate-fade-in" style={{ marginTop: '1.5rem', background: 'rgba(255,255,255,0.02)', border: '1px solid var(--border)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                <h4 style={{ margin: 0, fontSize: '1.1rem', fontWeight: '700', color: 'var(--text-primary)' }}>
                  🔮 7-Day Forecast & Dynamic Confidence Corridors
                </h4>
                {backtestMetrics && !backtestMetrics.insufficient_data && (
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', display: 'flex', gap: '1rem', flexWrap: 'wrap' }}>
                    <span>Model Hit Rate: <strong style={{ color: 'var(--success)' }}>{backtestMetrics.hit_rate_pct}%</strong></span>
                    {modelAgreementPct != null && (
                      <span>Ensemble Agreement: <strong style={{ color: '#a78bfa' }}>{modelAgreementPct}%</strong></span>
                    )}
                    <span>RMSE: <strong style={{ color: '#60a5fa' }}>{backtestMetrics.rmse}</strong></span>
                    <span>MAPE: <strong style={{ color: '#f59e0b' }}>{backtestMetrics.mape}%</strong></span>
                    {backtestMetrics.sharpe_ratio != null && (
                      <span>Sharpe: <strong style={{ color: '#10b981' }}>{backtestMetrics.sharpe_ratio}</strong></span>
                    )}
                  </div>
                )}
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '1rem' }}>
                {predictions.map((p, idx) => {
                  const isBullish = p.move.includes("Bullish")
                  const badgeColor = isBullish ? 'var(--success)' : 'var(--danger)'
                  const badgeBg = isBullish ? 'rgba(16, 185, 129, 0.1)' : 'rgba(239, 68, 68, 0.1)'

                  return (
                    <div
                      key={idx}
                      style={{
                        background: 'rgba(255, 255, 255, 0.03)',
                        padding: '0.8rem',
                        borderRadius: '10px',
                        border: '1px solid rgba(255, 255, 255, 0.05)',
                        textAlign: 'center',
                        display: 'flex',
                        flexDirection: 'column',
                        justifyContent: 'space-between',
                        gap: '0.4rem',
                        transition: 'all 0.2s ease',
                      }}
                    >
                      <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', fontWeight: '500' }}>
                        {p.date}
                      </div>
                      <div style={{ fontSize: '1.2rem', fontWeight: '700', color: 'var(--text-primary)' }}>
                        ${p.price.toFixed(2)}
                      </div>
                      {p.upper_95 && (
                        <div style={{ fontSize: '0.68rem', color: 'var(--text-secondary)' }}>
                          95%: ${p.lower_95.toFixed(1)} - ${p.upper_95.toFixed(1)}
                        </div>
                      )}
                      <div style={{
                        fontSize: '0.7rem',
                        fontWeight: 'bold',
                        color: badgeColor,
                        background: badgeBg,
                        padding: '0.2rem 0.4rem',
                        borderRadius: '4px',
                        display: 'inline-block',
                        alignSelf: 'center'
                      }}>
                        {isBullish ? '▲ ' : '▼ '}{p.move}
                      </div>
                      <div style={{ fontSize: '0.7rem', color: isBullish ? 'rgba(16, 185, 129, 0.8)' : 'rgba(239, 68, 68, 0.8)', fontWeight: '600' }}>
                        {p.change >= 0 ? '+' : ''}{p.change_percent.toFixed(2)}%
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          )}

          {/* Quantitative Evaluation & Methodology Card */}
          <div className="card" style={{ marginTop: '1.5rem', background: 'rgba(15, 23, 42, 0.6)', border: '1px solid rgba(59, 130, 246, 0.2)' }}>
            <h4 style={{ margin: '0 0 0.5rem 0', fontSize: '0.95rem', color: 'var(--accent)' }}>
              🔬 Quantitative Evaluation & Validation Methodology
            </h4>
            <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', lineHeight: '1.5' }}>
              Evaluation metrics utilize <strong>TimeSeriesSplit walk-forward validation</strong> with expanding historical windows. Model performance is strictly benchmarked out-of-sample against naive persistence (Random Walk: Tomorrow = Today) and majority class drift baselines to eliminate data leakage and survivorship bias.
            </div>
          </div>
            </>
          )}

          {/* TAB 3: Model Compare */}
          {activeTab === 'compare' && (
            <div style={{ marginTop: '1.25rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              <div className="card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
                  <div>
                    <h3 style={{ margin: 0, fontSize: '1.05rem' }}>Model Performance Benchmark — {data.symbol}</h3>
                    <p style={{ margin: '0.25rem 0 0 0', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                      Compares Linear Momentum, 5-Model Hybrid Ensemble, and GRU Deep Learning on out-of-sample walk-forward windows.
                    </p>
                  </div>
                  <button className="btn" disabled={loadingCompare} style={{ background: '#10b981' }} onClick={fetchModelComparison}>
                    <GitCompare size={15} style={{ marginRight: '0.4rem', verticalAlign: 'text-bottom' }} />
                    {loadingCompare ? 'Benchmarking...' : 'Run Model Comparison'}
                  </button>
                </div>

                {compareResult && compareResult.models && (
                  <div style={{ marginTop: '1rem', overflowX: 'auto' }}>
                    <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem', textAlign: 'left' }}>
                      <thead>
                        <tr style={{ borderBottom: '1px solid var(--border)', color: 'var(--text-secondary)' }}>
                          <th style={{ padding: '0.5rem' }}>Model</th>
                          <th style={{ padding: '0.5rem' }}>Day-7 Target</th>
                          <th style={{ padding: '0.5rem' }}>7d Change</th>
                          <th style={{ padding: '0.5rem' }}>Hit Rate</th>
                          <th style={{ padding: '0.5rem' }}>RMSE</th>
                          <th style={{ padding: '0.5rem' }}>MAPE</th>
                          <th style={{ padding: '0.5rem' }}>Sharpe</th>
                          <th style={{ padding: '0.5rem' }}>Max DD</th>
                        </tr>
                      </thead>
                      <tbody>
                        {compareResult.models.map((m, i) => (
                          <tr key={i} style={{ borderBottom: '1px solid rgba(255,255,255,0.05)' }}>
                            <td style={{ padding: '0.5rem', fontWeight: '600' }}>{m.model}</td>
                            <td style={{ padding: '0.5rem' }}>${m.day7_price?.toFixed(2)}</td>
                            <td style={{ padding: '0.5rem', color: m.day7_change_pct >= 0 ? '#10b981' : '#ef4444' }}>
                              {m.day7_change_pct >= 0 ? '+' : ''}{m.day7_change_pct?.toFixed(2)}%
                            </td>
                            <td style={{ padding: '0.5rem', fontWeight: 'bold', color: (m.hit_rate_pct ?? 0) >= 52 ? '#10b981' : 'var(--text-primary)' }}>
                              {m.hit_rate_pct != null ? `${m.hit_rate_pct}%` : '—'}
                            </td>
                            <td style={{ padding: '0.5rem' }}>{m.rmse != null ? m.rmse : '—'}</td>
                            <td style={{ padding: '0.5rem' }}>{m.mape != null ? `${m.mape}%` : '—'}</td>
                            <td style={{ padding: '0.5rem' }}>{m.sharpe_ratio != null ? m.sharpe_ratio : '—'}</td>
                            <td style={{ padding: '0.5rem' }}>{m.max_drawdown_pct != null ? `${m.max_drawdown_pct}%` : '—'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}

        </>
      ) : null)}

      {/* Platform Disclaimer Footer */}
      <footer style={{ marginTop: '3rem', textAlign: 'center', padding: '1.5rem', color: 'var(--text-secondary)', fontSize: '0.78rem', borderTop: '1px solid var(--border)' }}>
        <p style={{ margin: 0 }}>
          📈 <strong>Future Stock Market:</strong> Quant-AI Crypto &amp; Equities Predictive Analytics Platform.
        </p>
        <p style={{ margin: '0.3rem 0 0 0', opacity: 0.7 }}>
          Market forecasting models, risk parameters, and paper trading simulations are provided for informational and research purposes only. Not financial advice.
        </p>
      </footer>
    </div>
  )
}

export default App
