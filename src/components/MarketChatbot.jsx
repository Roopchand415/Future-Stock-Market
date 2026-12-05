import { useState, useRef, useEffect } from 'react'
import axios from 'axios'
import { MessageSquare, X, Send, Sparkles } from 'lucide-react'

const QUICK_PROMPTS = [
  'Explain simply',
  'Why this signal?',
  'What is RSI?',
  'Check BTC trend'
]

export default function MarketChatbot({ symbol, interval }) {
  const [open, setOpen] = useState(false)
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text: 'Hi! Ask me anything about any stock or crypto (e.g. BTC, ETH, AAPL, NVDA) — prices, RSI/MACD signals, support levels, risk setup, or news sentiment.'
    }
  ])
  const endRef = useRef(null)

  useEffect(() => {
    if (open && endRef.current) {
      endRef.current.scrollIntoView({ behavior: 'smooth' })
    }
  }, [messages, open])

  const sendMessage = async (textOverride) => {
    const query = (textOverride ?? input).trim()
    if (!query || sending) return

    setMessages((prev) => [...prev, { role: 'user', text: query }])
    if (!textOverride) setInput('')
    setSending(true)

    try {
      const res = await axios.post('/api/chat', {
        message: query,
        symbol,
        interval,
        history: messages.slice(-8)
      })
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: res.data.reply || 'No response received.' }
      ])
    } catch (err) {
      const msg = err.response?.data?.error || 'Could not reach Market AI backend.'
      setMessages((prev) => [...prev, { role: 'assistant', text: `⚠️ ${msg}` }])
    } finally {
      setSending(false)
    }
  }

  return (
    <div style={{ position: 'fixed', top: '1rem', right: '1rem', zIndex: 1000 }}>
      {!open ? (
        <button
          onClick={() => setOpen(true)}
          aria-label="Open Market AI Chatbot"
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '0.45rem',
            background: 'linear-gradient(135deg, #3b82f6, #8b5cf6)',
            color: '#fff',
            border: 'none',
            borderRadius: '999px',
            padding: '0.55rem 1rem',
            fontSize: '0.82rem',
            fontWeight: '600',
            cursor: 'pointer',
            boxShadow: '0 8px 24px rgba(59, 130, 246, 0.35)'
          }}
        >
          <MessageSquare size={16} />
          Market AI Chat
        </button>
      ) : (
        <div
          style={{
            width: '360px',
            maxWidth: 'calc(100vw - 2rem)',
            height: '480px',
            maxHeight: 'calc(100vh - 2rem)',
            background: '#0f172a',
            border: '1px solid rgba(59, 130, 246, 0.35)',
            borderRadius: '14px',
            boxShadow: '0 16px 40px rgba(0, 0, 0, 0.55)',
            display: 'flex',
            flexDirection: 'column',
            overflow: 'hidden'
          }}
        >
          {/* Header */}
          <div
            style={{
              padding: '0.75rem 1rem',
              background: 'linear-gradient(135deg, rgba(59,130,246,0.22), rgba(139,92,246,0.22))',
              borderBottom: '1px solid rgba(255,255,255,0.08)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between'
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Sparkles size={16} color="#60a5fa" />
              <div>
                <div style={{ fontSize: '0.88rem', fontWeight: '700', color: '#f8fafc' }}>
                  Market AI Assistant
                </div>
                <div style={{ fontSize: '0.7rem', color: '#94a3b8' }}>
                  Context: {symbol} ({interval.toUpperCase()})
                </div>
              </div>
            </div>
            <button
              onClick={() => setOpen(false)}
              aria-label="Close Market AI Chatbot"
              style={{
                background: 'transparent',
                border: 'none',
                color: '#94a3b8',
                cursor: 'pointer',
                padding: '0.2rem'
              }}
            >
              <X size={18} />
            </button>
          </div>

          {/* Quick Prompt Chips */}
          <div
            style={{
              display: 'flex',
              gap: '0.4rem',
              padding: '0.5rem 0.75rem',
              overflowX: 'auto',
              borderBottom: '1px solid rgba(255,255,255,0.06)'
            }}
          >
            {QUICK_PROMPTS.map((q) => (
              <button
                key={q}
                onClick={() => sendMessage(q)}
                disabled={sending}
                style={{
                  flexShrink: 0,
                  background: 'rgba(59,130,246,0.12)',
                  color: '#93c5fd',
                  border: '1px solid rgba(59,130,246,0.25)',
                  borderRadius: '999px',
                  padding: '0.2rem 0.6rem',
                  fontSize: '0.7rem',
                  cursor: 'pointer'
                }}
              >
                {q}
              </button>
            ))}
          </div>

          {/* Messages */}
          <div
            style={{
              flex: 1,
              overflowY: 'auto',
              padding: '0.75rem',
              display: 'flex',
              flexDirection: 'column',
              gap: '0.6rem'
            }}
          >
            {messages.map((m, i) => (
              <div
                key={i}
                style={{
                  alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start',
                  maxWidth: '88%',
                  padding: '0.55rem 0.75rem',
                  borderRadius: '10px',
                  fontSize: '0.8rem',
                  lineHeight: '1.45',
                  whiteSpace: 'pre-wrap',
                  background:
                    m.role === 'user'
                      ? 'var(--accent, #3b82f6)'
                      : 'rgba(255, 255, 255, 0.06)',
                  color: '#f8fafc',
                  border:
                    m.role === 'user'
                      ? 'none'
                      : '1px solid rgba(255, 255, 255, 0.08)'
                }}
              >
                {m.text}
              </div>
            ))}
            {sending && (
              <div style={{ fontSize: '0.75rem', color: '#94a3b8', fontStyle: 'italic' }}>
                Analyzing live market data...
              </div>
            )}
            <div ref={endRef} />
          </div>

          {/* Input */}
          <form
            onSubmit={(e) => {
              e.preventDefault()
              sendMessage()
            }}
            style={{
              display: 'flex',
              gap: '0.5rem',
              padding: '0.65rem',
              borderTop: '1px solid rgba(255,255,255,0.08)',
              background: 'rgba(15, 23, 42, 0.95)'
            }}
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={`Ask about ${symbol}, BTC, NVDA...`}
              maxLength={500}
              style={{
                flex: 1,
                background: 'rgba(255,255,255,0.06)',
                border: '1px solid rgba(255,255,255,0.12)',
                borderRadius: '8px',
                padding: '0.45rem 0.65rem',
                color: '#fff',
                fontSize: '0.8rem',
                outline: 'none'
              }}
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              aria-label="Send message"
              style={{
                background: 'var(--accent, #3b82f6)',
                color: '#fff',
                border: 'none',
                borderRadius: '8px',
                padding: '0.45rem 0.7rem',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center'
              }}
            >
              <Send size={15} />
            </button>
          </form>
        </div>
      )}
    </div>
  )
}
