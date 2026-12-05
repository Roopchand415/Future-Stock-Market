import { useState, useEffect } from 'react'
import { Wallet, TrendingUp, TrendingDown, RotateCcw, CheckCircle2 } from 'lucide-react'

const STORAGE_KEY = 'paper_trading_wallet_v1'
const INITIAL_BALANCE = 10000

function loadWallet() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw) return JSON.parse(raw)
  } catch {
    // ignore storage errors
  }
  return { balance: INITIAL_BALANCE, openTrades: [], closedTrades: [] }
}

export default function PaperTrading({ symbol, livePrice, riskLevels, marketStatus }) {
  const [wallet, setWallet] = useState(loadWallet)
  const [direction, setDirection] = useState('LONG')
  const [amountUsd, setAmountUsd] = useState(1000)
  const [stopLoss, setStopLoss] = useState('')
  const [takeProfit, setTakeProfit] = useState('')
  const [allowAfterHours, setAllowAfterHours] = useState(false)
  const [feedback, setFeedback] = useState(null)

  const isMarketOpen = marketStatus ? marketStatus.is_open : true
  const canTradeNow = isMarketOpen || allowAfterHours

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(wallet))
    } catch {
      // ignore storage errors
    }
  }, [wallet])

  const computeUnrealizedPnL = (trade) => {
    const refPrice = trade.symbol === symbol && livePrice > 0 ? livePrice : trade.entryPrice
    const pct =
      trade.direction === 'LONG'
        ? (refPrice - trade.entryPrice) / trade.entryPrice
        : (trade.entryPrice - refPrice) / trade.entryPrice
    return {
      currentPrice: refPrice,
      pnlUsd: trade.amountUsd * pct,
      pnlPct: pct * 100
    }
  }

  const handleAutoFillRisk = () => {
    if (!riskLevels) return
    if (riskLevels.stop_loss) setStopLoss(String(Number(riskLevels.stop_loss).toFixed(2)))
    if (riskLevels.take_profit_1) setTakeProfit(String(Number(riskLevels.take_profit_1).toFixed(2)))
  }

  const handleOpenTrade = (e) => {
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

    const newTrade = {
      id: Date.now(),
      symbol,
      direction,
      amountUsd: amt,
      units: amt / livePrice,
      entryPrice: livePrice,
      stopLoss: stopLoss ? Number(stopLoss) : null,
      takeProfit: takeProfit ? Number(takeProfit) : null,
      openedAt: new Date().toLocaleTimeString()
    }

    setWallet((prev) => ({
      ...prev,
      balance: Number((prev.balance - amt).toFixed(2)),
      openTrades: [newTrade, ...prev.openTrades]
    }))
    setFeedback({
      type: 'success',
      text: `Opened ${direction} ${symbol} position ($${amt.toFixed(2)} @ $${livePrice.toFixed(2)}).`
    })
  }

  const handleCloseTrade = (tradeId) => {
    const trade = wallet.openTrades.find((t) => t.id === tradeId)
    if (!trade) return
    const { currentPrice, pnlUsd, pnlPct } = computeUnrealizedPnL(trade)
    const returned = Math.max(0, trade.amountUsd + pnlUsd)

    const closed = {
      ...trade,
      exitPrice: currentPrice,
      realizedPnL: Number(pnlUsd.toFixed(2)),
      realizedPct: Number(pnlPct.toFixed(2)),
      closedAt: new Date().toLocaleTimeString()
    }

    setWallet((prev) => ({
      balance: Number((prev.balance + returned).toFixed(2)),
      openTrades: prev.openTrades.filter((t) => t.id !== tradeId),
      closedTrades: [closed, ...prev.closedTrades]
    }))
  }

  const handleResetWallet = () => {
    setWallet({ balance: INITIAL_BALANCE, openTrades: [], closedTrades: [] })
    setFeedback({ type: 'success', text: 'Paper trading wallet reset to $10,000.00.' })
  }

  const totalOpenMargin = wallet.openTrades.reduce((acc, t) => acc + t.amountUsd, 0)
  const totalUnrealized = wallet.openTrades.reduce((acc, t) => acc + computeUnrealizedPnL(t).pnlUsd, 0)
  const totalEquity = wallet.balance + totalOpenMargin + totalUnrealized
  const totalRealized = wallet.closedTrades.reduce((acc, t) => acc + t.realizedPnL, 0)
  const wins = wallet.closedTrades.filter((t) => t.realizedPnL > 0).length
  const winRate = wallet.closedTrades.length > 0 ? (wins / wallet.closedTrades.length) * 100 : 0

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
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Wallet size={18} color="#3b82f6" />
            <h3 style={{ margin: 0, fontSize: '1.05rem' }}>
              Paper Trade Execution — {symbol} (${livePrice ? livePrice.toFixed(2) : '0.00'})
            </h3>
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

      {/* Open Positions */}
      <div className="card" style={{ overflowX: 'auto' }}>
        <h3 style={{ margin: '0 0 0.75rem 0', fontSize: '1rem' }}>Open Positions ({wallet.openTrades.length})</h3>
        {wallet.openTrades.length === 0 ? (
          <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
            No open paper positions. Place an order above to simulate a trade.
          </div>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem', textAlign: 'left' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)', color: 'var(--text-secondary)' }}>
                <th style={{ padding: '0.5rem' }}>Symbol</th>
                <th style={{ padding: '0.5rem' }}>Side</th>
                <th style={{ padding: '0.5rem' }}>Size</th>
                <th style={{ padding: '0.5rem' }}>Entry</th>
                <th style={{ padding: '0.5rem' }}>Current</th>
                <th style={{ padding: '0.5rem' }}>Unrealized PnL</th>
                <th style={{ padding: '0.5rem' }}>Action</th>
              </tr>
            </thead>
            <tbody>
              {wallet.openTrades.map((t) => {
                const { currentPrice, pnlUsd, pnlPct } = computeUnrealizedPnL(t)
                return (
                  <tr key={t.id} style={{ borderBottom: '1px solid rgba(255,255,255,0.05)' }}>
                    <td style={{ padding: '0.5rem', fontWeight: 'bold' }}>{t.symbol}</td>
                    <td style={{ padding: '0.5rem', color: t.direction === 'LONG' ? '#10b981' : '#ef4444', fontWeight: '600' }}>
                      {t.direction}
                    </td>
                    <td style={{ padding: '0.5rem' }}>${t.amountUsd.toFixed(2)}</td>
                    <td style={{ padding: '0.5rem' }}>${t.entryPrice.toFixed(2)}</td>
                    <td style={{ padding: '0.5rem' }}>${currentPrice.toFixed(2)}</td>
                    <td style={{ padding: '0.5rem', fontWeight: 'bold', color: pnlUsd >= 0 ? '#10b981' : '#ef4444' }}>
                      {pnlUsd >= 0 ? '+' : ''}${pnlUsd.toFixed(2)} ({pnlPct >= 0 ? '+' : ''}{pnlPct.toFixed(2)}%)
                    </td>
                    <td style={{ padding: '0.5rem' }}>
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
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem', textAlign: 'left' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)', color: 'var(--text-secondary)' }}>
                <th style={{ padding: '0.5rem' }}>Symbol</th>
                <th style={{ padding: '0.5rem' }}>Side</th>
                <th style={{ padding: '0.5rem' }}>Entry</th>
                <th style={{ padding: '0.5rem' }}>Exit</th>
                <th style={{ padding: '0.5rem' }}>Realized PnL</th>
                <th style={{ padding: '0.5rem' }}>Closed</th>
              </tr>
            </thead>
            <tbody>
              {wallet.closedTrades.slice(0, 15).map((t) => (
                <tr key={t.id} style={{ borderBottom: '1px solid rgba(255,255,255,0.05)' }}>
                  <td style={{ padding: '0.5rem', fontWeight: 'bold' }}>{t.symbol}</td>
                  <td style={{ padding: '0.5rem', color: t.direction === 'LONG' ? '#10b981' : '#ef4444' }}>{t.direction}</td>
                  <td style={{ padding: '0.5rem' }}>${t.entryPrice.toFixed(2)}</td>
                  <td style={{ padding: '0.5rem' }}>${t.exitPrice.toFixed(2)}</td>
                  <td style={{ padding: '0.5rem', fontWeight: 'bold', color: t.realizedPnL >= 0 ? '#10b981' : '#ef4444' }}>
                    {t.realizedPnL >= 0 ? '+' : ''}${t.realizedPnL.toFixed(2)} ({t.realizedPct >= 0 ? '+' : ''}{t.realizedPct.toFixed(2)}%)
                  </td>
                  <td style={{ padding: '0.5rem', color: 'var(--text-secondary)' }}>{t.closedAt}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
