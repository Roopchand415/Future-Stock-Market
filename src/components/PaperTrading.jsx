import { useState, useEffect, useCallback, useMemo } from 'react'
import axios from 'axios'
import { Wallet, TrendingUp, TrendingDown, RotateCcw, CheckCircle2, RefreshCw, Database, Lock, LogIn, UserPlus } from 'lucide-react'

const INITIAL_BALANCE = 10000

export default function PaperTrading({ symbol, livePrice, riskLevels, marketStatus, authToken, authUser, onSelectSymbol, onOpenAuth, onAuthExpired }) {
  const [wallet, setWallet] = useState({ balance: INITIAL_BALANCE, openTrades: [], closedTrades: [] })
  const [coinPrices, setCoinPrices] = useState({})
  const [loadingPrices, setLoadingPrices] = useState(false)
  const [dbSynced, setDbSynced] = useState(false)
  const [direction, setDirection] = useState('LONG')
  const [amountUsd, setAmountUsd] = useState(1000)
  const [stopLoss, setStopLoss] = useState('')
  const [takeProfit, setTakeProfit] = useState('')
  const [allowAfterHours, setAllowAfterHours] = useState(false)
  const [feedback, setFeedback] = useState(null)

  const isMarketOpen = marketStatus ? marketStatus.is_open : true
  const canTradeNow = isMarketOpen || allowAfterHours

  const authHeaders = useMemo(
    () => (authToken ? { Authorization: `Bearer ${authToken}` } : {}),
    [authToken]
  )

  // Clear/reset wallet state on sign-out and load isolated personal wallet when signed in
  const syncFromDatabase = useCallback(async () => {
    if (!authToken) {
      setWallet({ balance: INITIAL_BALANCE, openTrades: [], closedTrades: [] })
      setDbSynced(false)
      return
    }
    try {
      const res = await axios.get('/api/paper/wallet', { headers: authHeaders })
      if (res.data && typeof res.data.balance === 'number') {
        setWallet({
          balance: res.data.balance,
          openTrades: res.data.openTrades || [],
          closedTrades: res.data.closedTrades || [],
        })
        setDbSynced(true)
      }
    } catch (err) {
      setDbSynced(false)
      if (err.response?.status === 401) {
        onAuthExpired?.()
      }
    }
  }, [authHeaders, authToken, onAuthExpired])

  useEffect(() => {
    syncFromDatabase()
  }, [syncFromDatabase])

  // Keep current active symbol's livePrice immediately updated in coinPrices map
  useEffect(() => {
    if (symbol && livePrice > 0) {
      setCoinPrices((prev) => ({ ...prev, [symbol]: livePrice }))
    }
  }, [symbol, livePrice])

  // Fetch live prices for ALL open-position coins simultaneously
  const uniqueOpenSymbols = useMemo(() => {
    const syms = new Set(wallet.openTrades.map((t) => t.symbol))
    if (symbol) syms.add(symbol)
    return Array.from(syms)
  }, [wallet.openTrades, symbol])

  const fetchAllOpenCoinPrices = useCallback(async () => {
    if (uniqueOpenSymbols.length === 0) return
    setLoadingPrices(true)
    try {
      const res = await axios.get(`/api/prices?symbols=${encodeURIComponent(uniqueOpenSymbols.join(','))}`)
      if (res.data?.prices) {
        setCoinPrices((prev) => ({ ...prev, ...res.data.prices }))
      }
    } catch {
      // ignore transient polling failure
    } finally {
      setLoadingPrices(false)
    }
  }, [uniqueOpenSymbols])

  useEffect(() => {
    fetchAllOpenCoinPrices()
    const id = setInterval(() => {
      if (document.visibilityState === 'visible') {
        fetchAllOpenCoinPrices()
      }
    }, 10000)
    return () => clearInterval(id)
  }, [fetchAllOpenCoinPrices])

  const computeUnrealizedPnL = (trade) => {
    const fetched = coinPrices[trade.symbol]
    const activeMatch = trade.symbol === symbol && livePrice > 0 ? livePrice : null
    const liveRate = activeMatch || (fetched > 0 ? fetched : null)
    const refPrice = liveRate || trade.entryPrice
    const pct =
      trade.direction === 'LONG'
        ? (refPrice - trade.entryPrice) / trade.entryPrice
        : (trade.entryPrice - refPrice) / trade.entryPrice
    return {
      currentPrice: refPrice,
      hasLivePrice: Boolean(liveRate),
      pnlUsd: trade.amountUsd * pct,
      pnlPct: pct * 100
    }
  }

  // Group open trades by coin so user immediately sees which coins are in profit vs loss
  const perCoinSummary = useMemo(() => {
    const map = {}
    for (const t of wallet.openTrades) {
      const { currentPrice, hasLivePrice, pnlUsd } = computeUnrealizedPnL(t)
      if (!map[t.symbol]) {
        map[t.symbol] = {
          symbol: t.symbol,
          count: 0,
          totalSize: 0,
          pnlUsd: 0,
          currentPrice,
          hasLivePrice,
        }
      }
      map[t.symbol].count += 1
      map[t.symbol].totalSize += t.amountUsd
      map[t.symbol].pnlUsd += pnlUsd
      map[t.symbol].currentPrice = currentPrice
      map[t.symbol].hasLivePrice = map[t.symbol].hasLivePrice || hasLivePrice
    }
    return Object.values(map).map((c) => ({
      ...c,
      pnlPct: c.totalSize > 0 ? (c.pnlUsd / c.totalSize) * 100 : 0,
    }))
  }, [wallet.openTrades, coinPrices, symbol, livePrice])

  const handleAutoFillRisk = () => {
    if (!riskLevels) return
    if (riskLevels.stop_loss) setStopLoss(String(Number(riskLevels.stop_loss).toFixed(2)))
    if (riskLevels.take_profit_1) setTakeProfit(String(Number(riskLevels.take_profit_1).toFixed(2)))
  }

  const handleOpenTrade = async (e) => {
    e.preventDefault()
    if (!canTradeNow) {
      setFeedback({
        type: 'error',
        text: `${symbol} market is currently closed (${marketStatus?.session}). Switch to Crypto (BTC, ETH) for 24/7 trading or enable "Simulate After-Hours".`
      })
      return
    }
    const amt = Number(amountUsd)
    if (!livePrice || livePrice <= 0) {
      setFeedback({ type: 'error', text: 'Waiting for live market price.' })
      return
    }
    if (!amt || amt <= 0) {
      setFeedback({ type: 'error', text: 'Enter a valid trade amount.' })
      return
    }
    if (amt > wallet.balance) {
      setFeedback({ type: 'error', text: `Insufficient paper balance ($${wallet.balance.toFixed(2)}).` })
      return
    }

    try {
      const res = await axios.post(
        '/api/paper/trade',
        {
          symbol,
          direction,
          amountUsd: amt,
          entryPrice: livePrice,
          stopLoss: stopLoss ? Number(stopLoss) : null,
          takeProfit: takeProfit ? Number(takeProfit) : null,
        },
        { headers: authHeaders }
      )
      if (res.data?.wallet) {
        setWallet({
          balance: res.data.wallet.balance,
          openTrades: res.data.wallet.openTrades || [],
          closedTrades: res.data.wallet.closedTrades || [],
        })
        setDbSynced(true)
      }
      setFeedback({
        type: 'success',
        text: `Saved to database: ${direction} ${symbol} ($${amt.toFixed(2)} @ $${livePrice.toFixed(2)}).`
      })
    } catch (err) {
      if (err.response?.status === 401) {
        setFeedback({ type: 'error', text: 'Session expired or invalid. Please sign in again.' })
        onAuthExpired?.()
        return
      }
      const msg = err.response?.data?.error
      if (msg) {
        setFeedback({ type: 'error', text: msg })
        return
      }
      // Offline fallback if backend unreachable
      const newTrade = {
        id: Date.now(),
        symbol,
        direction,
        amountUsd: amt,
        units: amt / livePrice,
        entryPrice: livePrice,
        stopLoss: stopLoss ? Number(stopLoss) : null,
        takeProfit: takeProfit ? Number(takeProfit) : null,
        openedAt: new Date().toLocaleString()
      }
      setWallet((prev) => ({
        ...prev,
        balance: Number((prev.balance - amt).toFixed(2)),
        openTrades: [newTrade, ...prev.openTrades]
      }))
      setDbSynced(false)
      setFeedback({
        type: 'success',
        text: `Opened locally: ${direction} ${symbol} ($${amt.toFixed(2)} @ $${livePrice.toFixed(2)}).`
      })
    }
  }

  const handleCloseTrade = async (tradeId) => {
    const trade = wallet.openTrades.find((t) => t.id === tradeId)
    if (!trade) return
    const { currentPrice, pnlUsd, pnlPct } = computeUnrealizedPnL(trade)

    try {
      const res = await axios.post(
        `/api/paper/trade/${tradeId}/close`,
        { exitPrice: currentPrice },
        { headers: authHeaders }
      )
      if (res.data?.wallet) {
        setWallet({
          balance: res.data.wallet.balance,
          openTrades: res.data.wallet.openTrades || [],
          closedTrades: res.data.wallet.closedTrades || [],
        })
        setDbSynced(true)
        setFeedback({
          type: 'success',
          text: `Closed ${trade.symbol} @ $${currentPrice.toFixed(2)} (Saved to DB).`
        })
        return
      }
    } catch (err) {
      if (err.response?.status === 401) {
        onAuthExpired?.()
        return
      }
      // fallback below if offline
    }

    const returned = Math.max(0, trade.amountUsd + pnlUsd)
    const closed = {
      ...trade,
      exitPrice: currentPrice,
      realizedPnL: Number(pnlUsd.toFixed(2)),
      realizedPct: Number(pnlPct.toFixed(2)),
      closedAt: new Date().toLocaleString()
    }
    setWallet((prev) => ({
      balance: Number((prev.balance + returned).toFixed(2)),
      openTrades: prev.openTrades.filter((t) => t.id !== tradeId),
      closedTrades: [closed, ...prev.closedTrades]
    }))
  }

  const handleResetWallet = async () => {
    try {
      const res = await axios.post('/api/paper/reset', {}, { headers: authHeaders })
      if (res.data) {
        setWallet({
          balance: res.data.balance,
          openTrades: res.data.openTrades || [],
          closedTrades: res.data.closedTrades || [],
        })
        setDbSynced(true)
        setFeedback({ type: 'success', text: 'Database paper trading wallet reset to $10,000.00.' })
        return
      }
    } catch {
      // local fallback
    }
    setWallet({ balance: INITIAL_BALANCE, openTrades: [], closedTrades: [] })
    setFeedback({ type: 'success', text: 'Paper trading wallet reset to $10,000.00.' })
  }

  const totalOpenMargin = wallet.openTrades.reduce((acc, t) => acc + t.amountUsd, 0)
  const totalUnrealized = wallet.openTrades.reduce((acc, t) => acc + computeUnrealizedPnL(t).pnlUsd, 0)
  const totalEquity = wallet.balance + totalOpenMargin + totalUnrealized
  const totalRealized = wallet.closedTrades.reduce((acc, t) => acc + (t.realizedPnL || 0), 0)
  const wins = wallet.closedTrades.filter((t) => (t.realizedPnL || 0) > 0).length
  const winRate = wallet.closedTrades.length > 0 ? (wins / wallet.closedTrades.length) * 100 : 0

  if (!authToken) {
    return (
      <div className="card" style={{ textAlign: 'center', padding: '2.5rem 1.5rem' }}>
        <Lock size={34} color="#3b82f6" style={{ margin: '0 auto 0.75rem' }} />
        <h3 style={{ margin: '0 0 0.5rem 0', fontSize: '1.15rem' }}>
          Sign In Required for Secure Isolated Paper Trading
        </h3>
        <p style={{ margin: '0 auto 1.25rem', maxWidth: '520px', fontSize: '0.84rem', color: 'var(--text-secondary)', lineHeight: '1.5' }}>
          To ensure complete user privacy and server-validated trade integrity, every paper-trading wallet, open position, and profit/loss history is strictly isolated to your authenticated account.
        </p>
        <div style={{ display: 'flex', justifyContent: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          <button type="button" onClick={() => onOpenAuth?.('login')} className="btn">
            <LogIn size={15} /> Sign In to Trade
          </button>
          <button type="button" onClick={() => onOpenAuth?.('register')} className="btn btn-secondary">
            <UserPlus size={15} /> Register Free Account
          </button>
        </div>
      </div>
    )
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      {/* Portfolio Summary */}
      <div className="grid">
        <div className="card">
          <span className="metric-label">Available Cash</span>
          <div className="metric-value" style={{ fontSize: '1.5rem', marginTop: '0.3rem' }}>
            ${wallet.balance.toFixed(2)}
          </div>
        </div>
        <div className="card">
          <span className="metric-label">Total Equity</span>
          <div className="metric-value" style={{ fontSize: '1.5rem', marginTop: '0.3rem', color: '#60a5fa' }}>
            ${totalEquity.toFixed(2)}
          </div>
        </div>
        <div className="card">
          <span className="metric-label">Open Unrealized PnL</span>
          <div
            className="metric-value"
            style={{
              fontSize: '1.5rem',
              marginTop: '0.3rem',
              color: totalUnrealized >= 0 ? 'var(--success)' : 'var(--danger)'
            }}
          >
            {totalUnrealized >= 0 ? '+' : ''}${totalUnrealized.toFixed(2)}
          </div>
        </div>
        <div className="card">
          <span className="metric-label">Realized PnL</span>
          <div
            className="metric-value"
            style={{
              fontSize: '1.5rem',
              marginTop: '0.3rem',
              color: totalRealized >= 0 ? 'var(--success)' : 'var(--danger)'
            }}
          >
            {totalRealized >= 0 ? '+' : ''}${totalRealized.toFixed(2)}
          </div>
        </div>
        <div className="card">
          <span className="metric-label">Win Rate ({wallet.closedTrades.length} trades)</span>
          <div className="metric-value" style={{ fontSize: '1.5rem', marginTop: '0.3rem' }}>
            {winRate.toFixed(1)}%
          </div>
        </div>
      </div>

      {/* Order Entry Form */}
      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.75rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            <Wallet size={18} color="#3b82f6" />
            <h3 style={{ margin: 0, fontSize: '1.05rem' }}>
              Paper Trade Execution — {symbol} (${livePrice ? livePrice.toFixed(2) : '0.00'})
            </h3>
            <span
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '0.3rem',
                fontSize: '0.7rem',
                fontWeight: 'bold',
                padding: '0.15rem 0.5rem',
                borderRadius: '6px',
                background: dbSynced ? 'rgba(59,130,246,0.15)' : 'rgba(212,167,44,0.15)',
                color: dbSynced ? '#60a5fa' : '#d4a72c'
              }}
            >
              <Database size={11} />
              {dbSynced ? 'SQLite DB Saved' : 'Local Cache'}
            </span>
            {marketStatus && (
              <span
                style={{
                  fontSize: '0.7rem',
                  fontWeight: 'bold',
                  padding: '0.15rem 0.5rem',
                  borderRadius: '6px',
                  background: marketStatus.is_open ? 'rgba(16,185,129,0.15)' : 'rgba(239,68,68,0.15)',
                  color: marketStatus.is_open ? '#10b981' : '#ef4444'
                }}
              >
                {marketStatus.status} • {marketStatus.session}
              </span>
            )}
          </div>
          <button
            onClick={handleResetWallet}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.35rem',
              background: 'transparent',
              border: '1px solid var(--border)',
              color: 'var(--text-secondary)',
              padding: '0.3rem 0.65rem',
              borderRadius: '6px',
              cursor: 'pointer',
              fontSize: '0.75rem'
            }}
          >
            <RotateCcw size={13} /> Reset $10k Wallet
          </button>
        </div>

        <form onSubmit={handleOpenTrade} style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: '0.85rem', alignItems: 'end' }}>
          <div>
            <label style={{ display: 'block', fontSize: '0.75rem', color: 'var(--text-secondary)', marginBottom: '0.3rem' }}>
              Direction
            </label>
            <div style={{ display: 'flex', gap: '0.4rem' }}>
              <button
                type="button"
                onClick={() => setDirection('LONG')}
                style={{
                  flex: 1,
                  padding: '0.5rem',
                  borderRadius: '6px',
                  border: 'none',
                  cursor: 'pointer',
                  fontWeight: 'bold',
                  fontSize: '0.8rem',
                  background: direction === 'LONG' ? '#10b981' : 'rgba(255,255,255,0.06)',
                  color: direction === 'LONG' ? '#000' : 'var(--text-secondary)'
                }}
              >
                <TrendingUp size={14} style={{ verticalAlign: 'text-bottom', marginRight: '4px' }} />
                LONG
              </button>
              <button
                type="button"
                onClick={() => setDirection('SHORT')}
                style={{
                  flex: 1,
                  padding: '0.5rem',
                  borderRadius: '6px',
                  border: 'none',
                  cursor: 'pointer',
                  fontWeight: 'bold',
                  fontSize: '0.8rem',
                  background: direction === 'SHORT' ? '#ef4444' : 'rgba(255,255,255,0.06)',
                  color: direction === 'SHORT' ? '#fff' : 'var(--text-secondary)'
                }}
              >
                <TrendingDown size={14} style={{ verticalAlign: 'text-bottom', marginRight: '4px' }} />
                SHORT
              </button>
            </div>
          </div>

          <div>
            <label style={{ display: 'block', fontSize: '0.75rem', color: 'var(--text-secondary)', marginBottom: '0.3rem' }}>
              Allocation (USD)
            </label>
            <input
              type="number"
              min="10"
              step="10"
              value={amountUsd}
              onChange={(e) => setAmountUsd(e.target.value)}
              className="input"
              style={{ width: '100%' }}
            />
          </div>

          <div>
            <label style={{ display: 'block', fontSize: '0.75rem', color: 'var(--text-secondary)', marginBottom: '0.3rem' }}>
              Stop Loss (Optional)
            </label>
            <input
              type="number"
              step="0.01"
              placeholder="e.g. ATR SL"
              value={stopLoss}
              onChange={(e) => setStopLoss(e.target.value)}
              className="input"
              style={{ width: '100%' }}
            />
          </div>

          <div>
            <label style={{ display: 'block', fontSize: '0.75rem', color: 'var(--text-secondary)', marginBottom: '0.3rem' }}>
              Take Profit (Optional)
            </label>
            <input
              type="number"
              step="0.01"
              placeholder="e.g. ATR TP1"
              value={takeProfit}
              onChange={(e) => setTakeProfit(e.target.value)}
              className="input"
              style={{ width: '100%' }}
            />
          </div>

          <div style={{ display: 'flex', gap: '0.5rem' }}>
            {riskLevels && (
              <button
                type="button"
                onClick={handleAutoFillRisk}
                style={{
                  background: 'rgba(255,255,255,0.08)',
                  color: 'var(--text-primary)',
                  border: '1px solid var(--border)',
                  borderRadius: '6px',
                  padding: '0.55rem 0.65rem',
                  fontSize: '0.75rem',
                  cursor: 'pointer',
                  whiteSpace: 'nowrap'
                }}
              >
                Auto ATR
              </button>
            )}
            <button type="submit" className="btn" disabled={!canTradeNow} style={{ flex: 1, opacity: canTradeNow ? 1 : 0.5 }}>
              {canTradeNow ? 'Place Paper Order' : 'Market Closed'}
            </button>
          </div>
        </form>

        {!isMarketOpen && (
          <div style={{ marginTop: '0.75rem', padding: '0.6rem 0.8rem', borderRadius: '8px', background: 'rgba(239, 68, 68, 0.08)', border: '1px solid rgba(239, 68, 68, 0.25)', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', fontSize: '0.78rem' }}>
            <span style={{ color: '#fca5a5' }}>
              ⏰ <strong>{symbol}</strong> is currently closed ({marketStatus?.session}, {marketStatus?.et_time}). Crypto (BTC, ETH, SOL) trades 24/7.
            </span>
            <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: 'var(--text-primary)', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={allowAfterHours}
                onChange={(e) => setAllowAfterHours(e.target.checked)}
              />
              Simulate After-Hours
            </label>
          </div>
        )}

        {feedback && (
          <div
            style={{
              marginTop: '0.75rem',
              fontSize: '0.8rem',
              color: feedback.type === 'error' ? '#ef4444' : '#10b981',
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem'
            }}
          >
            <CheckCircle2 size={14} /> {feedback.text}
          </div>
        )}
      </div>

      {/* Multi-Coin Profit & Loss Overview (All Open Coins) */}
      {perCoinSummary.length > 0 && (
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', flexWrap: 'wrap', gap: '0.5rem' }}>
            <h3 style={{ margin: 0, fontSize: '1rem' }}>
              All Coins Profit / Loss Monitor ({perCoinSummary.length} active assets)
            </h3>
            <button
              onClick={fetchAllOpenCoinPrices}
              disabled={loadingPrices}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '0.35rem',
                background: 'rgba(255,255,255,0.06)',
                border: '1px solid var(--border)',
                color: 'var(--text-primary)',
                borderRadius: '6px',
                padding: '0.25rem 0.6rem',
                fontSize: '0.75rem',
                cursor: 'pointer'
              }}
            >
              <RefreshCw size={12} /> {loadingPrices ? 'Refreshing...' : 'Refresh All Prices'}
            </button>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: '0.75rem' }}>
            {perCoinSummary.map((coin) => {
              const inProfit = coin.pnlUsd >= 0
              return (
                <div
                  key={coin.symbol}
                  onClick={() => onSelectSymbol?.(coin.symbol)}
                  style={{
                    background: inProfit ? 'rgba(16,185,129,0.08)' : 'rgba(239,68,68,0.08)',
                    border: `1px solid ${inProfit ? 'rgba(16,185,129,0.35)' : 'rgba(239,68,68,0.35)'}`,
                    borderRadius: '8px',
                    padding: '0.75rem',
                    cursor: onSelectSymbol ? 'pointer' : 'default'
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <strong style={{ fontSize: '0.95rem' }}>{coin.symbol}</strong>
                    <span
                      style={{
                        fontSize: '0.68rem',
                        fontWeight: 'bold',
                        padding: '0.12rem 0.45rem',
                        borderRadius: '4px',
                        background: inProfit ? 'rgba(16,185,129,0.2)' : 'rgba(239,68,68,0.2)',
                        color: inProfit ? '#10b981' : '#ef4444'
                      }}
                    >
                      {inProfit ? 'IN PROFIT ▲' : 'IN LOSS ▼'}
                    </span>
                  </div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginTop: '0.35rem' }}>
                    Live Rate: <strong style={{ color: 'var(--text-primary)' }}>${coin.currentPrice.toFixed(2)}</strong>
                    {coin.hasLivePrice ? ' • LIVE' : ' • ENTRY'}
                  </div>
                  <div style={{ fontSize: '0.9rem', fontWeight: 'bold', marginTop: '0.3rem', color: inProfit ? '#10b981' : '#ef4444' }}>
                    {inProfit ? '+' : ''}${coin.pnlUsd.toFixed(2)} ({inProfit ? '+' : ''}{coin.pnlPct.toFixed(2)}%)
                  </div>
                  <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                    {coin.count} position(s) • ${coin.totalSize.toFixed(2)} allocated
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}

      {/* Open Positions */}
      <div className="card" style={{ overflowX: 'auto' }}>
        <h3 style={{ margin: '0 0 0.75rem 0', fontSize: '1rem' }}>Open Positions ({wallet.openTrades.length})</h3>
        {wallet.openTrades.length === 0 ? (
          <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
            No open paper positions. Place an order above to simulate a trade.
          </div>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                <th>Symbol</th>
                <th>Side</th>
                <th>Size</th>
                <th>Entry Rate</th>
                <th>Live Rate</th>
                <th>SL / TP</th>
                <th>Unrealized PnL</th>
                <th>Status</th>
                <th>Opened</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {wallet.openTrades.map((t) => {
                const { currentPrice, hasLivePrice, pnlUsd, pnlPct } = computeUnrealizedPnL(t)
                const inProfit = pnlUsd >= 0
                return (
                  <tr key={t.id}>
                    <td style={{ fontWeight: 'bold' }}>
                      <button
                        type="button"
                        onClick={() => onSelectSymbol?.(t.symbol)}
                        style={{
                          background: 'transparent',
                          border: 'none',
                          color: '#60a5fa',
                          fontWeight: 'bold',
                          cursor: onSelectSymbol ? 'pointer' : 'default',
                          padding: 0
                        }}
                      >
                        {t.symbol}
                      </button>
                    </td>
                    <td style={{ color: t.direction === 'LONG' ? '#10b981' : '#ef4444', fontWeight: '600' }}>
                      {t.direction}
                    </td>
                    <td>${t.amountUsd.toFixed(2)}</td>
                    <td>${t.entryPrice.toFixed(2)}</td>
                    <td>
                      ${currentPrice.toFixed(2)}{' '}
                      <span style={{ fontSize: '0.68rem', color: hasLivePrice ? '#10b981' : 'var(--text-muted)' }}>
                        {hasLivePrice ? 'LIVE' : 'EST'}
                      </span>
                    </td>
                    <td style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                      {t.stopLoss ? `SL $${Number(t.stopLoss).toFixed(2)}` : '—'} / {t.takeProfit ? `TP $${Number(t.takeProfit).toFixed(2)}` : '—'}
                    </td>
                    <td style={{ fontWeight: 'bold', color: inProfit ? '#10b981' : '#ef4444' }}>
                      {inProfit ? '+' : ''}${pnlUsd.toFixed(2)} ({inProfit ? '+' : ''}{pnlPct.toFixed(2)}%)
                    </td>
                    <td>
                      <span
                        style={{
                          fontSize: '0.68rem',
                          fontWeight: 'bold',
                          padding: '0.12rem 0.4rem',
                          borderRadius: '4px',
                          background: inProfit ? 'rgba(16,185,129,0.18)' : 'rgba(239,68,68,0.18)',
                          color: inProfit ? '#10b981' : '#ef4444'
                        }}
                      >
                        {inProfit ? 'PROFIT' : 'LOSS'}
                      </span>
                    </td>
                    <td style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>{t.openedAt}</td>
                    <td>
                      <button
                        onClick={() => handleCloseTrade(t.id)}
                        style={{
                          background: 'rgba(239, 68, 68, 0.15)',
                          color: '#ef4444',
                          border: '1px solid rgba(239, 68, 68, 0.35)',
                          borderRadius: '6px',
                          padding: '0.25rem 0.6rem',
                          cursor: 'pointer',
                          fontSize: '0.75rem',
                          fontWeight: '600'
                        }}
                      >
                        Close
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        )}
      </div>

      {/* Closed History */}
      {wallet.closedTrades.length > 0 && (
        <div className="card" style={{ overflowX: 'auto' }}>
          <h3 style={{ margin: '0 0 0.75rem 0', fontSize: '1rem' }}>Closed Trade History ({wallet.closedTrades.length})</h3>
          <table className="data-table">
            <thead>
              <tr>
                <th>Symbol</th>
                <th>Side</th>
                <th>Size</th>
                <th>Entry</th>
                <th>Exit</th>
                <th>Realized PnL</th>
                <th>Closed</th>
              </tr>
            </thead>
            <tbody>
              {wallet.closedTrades.slice(0, 25).map((t) => (
                <tr key={t.id}>
                  <td style={{ fontWeight: 'bold' }}>{t.symbol}</td>
                  <td style={{ color: t.direction === 'LONG' ? '#10b981' : '#ef4444' }}>{t.direction}</td>
                  <td>${t.amountUsd.toFixed(2)}</td>
                  <td>${t.entryPrice.toFixed(2)}</td>
                  <td>${Number(t.exitPrice || 0).toFixed(2)}</td>
                  <td style={{ fontWeight: 'bold', color: (t.realizedPnL || 0) >= 0 ? '#10b981' : '#ef4444' }}>
                    {(t.realizedPnL || 0) >= 0 ? '+' : ''}${Number(t.realizedPnL || 0).toFixed(2)} ({(t.realizedPct || 0) >= 0 ? '+' : ''}{Number(t.realizedPct || 0).toFixed(2)}%)
                  </td>
                  <td style={{ color: 'var(--text-secondary)' }}>{t.closedAt}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
