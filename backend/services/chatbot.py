"""
chatbot.py - Conversational Market & Trading AI Assistant
Behaves like ChatGPT/Gemini for market analysis, trading education, strategy discussion,
and user feedback. Automatically uses GEMINI_API_KEY or OPENAI_API_KEY if configured,
with a rich conversational fallback engine when running offline/keyless.
"""

import os
import re
import requests

_TICKER_ALIASES = {
    'BITCOIN': 'BTC', 'BTC': 'BTC',
    'ETHEREUM': 'ETH', 'ETH': 'ETH',
    'SOLANA': 'SOL', 'SOL': 'SOL',
    'RIPPLE': 'XRP', 'XRP': 'XRP',
    'LITECOIN': 'LTC', 'LTC': 'LTC',
    'APPLE': 'AAPL', 'AAPL': 'AAPL',
    'NVIDIA': 'NVDA', 'NVDA': 'NVDA',
    'TESLA': 'TSLA', 'TSLA': 'TSLA',
    'MICROSOFT': 'MSFT', 'MSFT': 'MSFT',
    'AMAZON': 'AMZN', 'AMZN': 'AMZN',
    'GOOGLE': 'GOOGL', 'GOOGL': 'GOOGL',
    'GOLD': 'XAUUSD', 'XAUUSD': 'XAUUSD',
}

_STOP_WORDS = {
    'WHAT', 'IS', 'THE', 'FOR', 'ABOUT', 'TELL', 'ME', 'HOW', 'BUY', 'SELL',
    'HOLD', 'RSI', 'MACD', 'PRICE', 'SIGNAL', 'TREND', 'MARKET', 'COIN',
    'STOCK', 'CRYPTO', 'NEWS', 'SENTIMENT', 'RISK', 'STOP', 'LOSS', 'TARGET',
    'SUPPORT', 'RESISTANCE', 'SHOULD', 'NOW', 'TODAY', 'AND', 'OR', 'WITH',
    'SHOW', 'GIVE', 'CHECK', 'CURRENT', 'GOOD', 'BAD', 'BEST', 'PREDICT',
    'FORECAST', 'EMA', 'SMA', 'ATR', 'ARE', 'YOU', 'CAN', 'WILL', 'IT', 'IN',
    'OF', 'TO', 'A', 'AN', 'ON', 'AT', 'DO', 'DOES', 'MY', 'THIS', 'THAT',
    'WHY', 'THANKS', 'THANK', 'HELLO', 'HI', 'HEY', 'PLEASE', 'EXPLAIN',
    'SIMPLE', 'SHORT', 'LONG', 'MORE', 'LESS', 'WRONG', 'RIGHT', 'AGREE',
    'DISAGREE', 'FEEDBACK', 'HELP', 'COMPARE', 'VS', 'OR', 'BETWEEN', 'PAPER',
    'TRADE', 'TRADING', 'SHARPE', 'GRU', 'XGBOOST', 'ENSEMBLE', 'CLOSED', 'OPEN'
}

_FINANCE_GLOSSARY = {
    'rsi': (
        "**RSI (Relative Strength Index)** measures momentum on a 0–100 scale:\n"
        "• **Above 70:** Overbought (price may pull back or consolidate).\n"
        "• **Below 30:** Oversold (price may bounce).\n"
        "• **50–70:** Bullish momentum; **30–50:** Bearish momentum."
    ),
    'macd': (
        "**MACD (Moving Average Convergence Divergence)** tracks trend momentum by comparing a 12-period EMA and 26-period EMA:\n"
        "• When the **MACD line crosses above the Signal line**, momentum is turning bullish.\n"
        "• When it crosses **below**, momentum is turning bearish."
    ),
    'atr': (
        "**ATR (Average True Range)** measures how much an asset typically moves per bar.\n"
        "• We set **Stop Loss at 1.5× ATR** so normal market noise doesn't stop you out early.\n"
        "• **Take Profit 1 is 3.0× ATR (1:2 Risk/Reward)** and **TP2 is 4.5× ATR (1:3 R/R)**."
    ),
    'fibonacci': (
        "**Fibonacci Retracements** (23.6%, 38.2%, 50%, 61.8%, 78.6%) mark likely pullback zones between a recent swing high and swing low.\n"
        "• Traders often watch **38.2% and 61.8%** as key support in an uptrend or resistance in a downtrend."
    ),
    'sharpe': (
        "**Sharpe Ratio** measures risk-adjusted return (excess return divided by volatility).\n"
        "• Above **1.0** is solid, above **2.0** is very strong, and **below 0** means the strategy lost money."
    ),
    'paper trading': (
        "**Paper Trading** lets you practice buying/selling with virtual money ($10,000 here) using real market prices and zero real-money risk.\n"
        "• Tip: Always set a Stop Loss and risk only **1–2% of your account** per trade."
    ),
}


def extract_symbol_from_query(message: str, default_symbol: str) -> str:
    upper = message.upper()
    for alias, sym in _TICKER_ALIASES.items():
        if re.search(rf'\b{re.escape(alias)}\b', upper):
            return sym
    for token in re.findall(r'\b[A-Z]{2,6}(?:-USD)?\b', upper):
        if token not in _STOP_WORDS:
            return token
    return default_symbol


def _call_external_llm(message: str, history: list, market_context: str) -> str | None:
    """
    If GEMINI_API_KEY or OPENAI_API_KEY is configured, use it for full ChatGPT/Gemini-grade
    conversational responses grounded in live portal market data.
    """
    system_prompt = (
        "You are a helpful, conversational Quant & Financial Market AI Assistant embedded in a "
        "Crypto & Equities analytics platform. Respond naturally like ChatGPT/Gemini: acknowledge "
        "user feedback, answer follow-ups, explain concepts clearly, and use the live market data "
        "context provided below when relevant. Keep answers concise, accurate, and remind users "
        "that analysis is informational and not financial advice.\n\n"
        f"LIVE MARKET CONTEXT:\n{market_context}"
    )

    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if gemini_key:
        try:
            contents = []
            for turn in (history or [])[-8:]:
                role = "user" if turn.get("role") == "user" else "model"
                contents.append({"role": role, "parts": [{"text": str(turn.get("text", ""))}]})
            contents.append({"role": "user", "parts": [{"text": message}]})

            resp = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={gemini_key}",
                json={
                    "system_instruction": {"parts": [{"text": system_prompt}]},
                    "contents": contents,
                    "generationConfig": {"temperature": 0.6, "maxOutputTokens": 450}
                },
                timeout=10
            )
            if resp.status_code == 200:
                data = resp.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                if text:
                    return text.strip()
        except Exception:
            pass

    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if openai_key:
        try:
            msgs = [{"role": "system", "content": system_prompt}]
            for turn in (history or [])[-8:]:
                role = "user" if turn.get("role") == "user" else "assistant"
                msgs.append({"role": role, "content": str(turn.get("text", ""))})
            msgs.append({"role": "user", "content": message})

            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {openai_key}"},
                json={"model": "gpt-4o-mini", "messages": msgs, "temperature": 0.6, "max_tokens": 450},
                timeout=10
            )
            if resp.status_code == 200:
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
        except Exception:
            pass

    return None


def generate_conversational_reply(
    message: str,
    history: list,
    target_sym: str,
    ctx: dict
) -> str:
    """
    Generate a natural, context-aware response handling greetings, user feedback,
    follow-ups, trading education, and live market analysis.
    """
    q = message.lower().strip()

    # Build live context summary for LLM or fallback
    market_summary = (
        f"Symbol: {target_sym} ({ctx.get('asset_name', target_sym)}), "
        f"Price: ${ctx['live_price']:,.2f} ({ctx['chg_pct']:+.2f}%), "
        f"Market Status: {ctx['market_status']['status']} ({ctx['market_status']['session']}), "
        f"Signal: {ctx['sig_label']} ({ctx['sig_conf']} confidence), "
        f"RSI: {ctx['rsi']:.1f}, EMA9: {ctx['ema9']:.2f}, EMA21: {ctx['ema21']:.2f}, "
        f"ATR: {ctx['atr']:.2f}, Sentiment: {ctx['sentiment_label']} ({ctx['sentiment_score']:+.2f}), "
        f"Stop Loss: ${ctx['risk'].get('stop_loss', 0):,.2f}, TP1: ${ctx['risk'].get('take_profit_1', 0):,.2f}, "
        f"Fib 61.8%: ${ctx['fib'].get('fib_618', 0):,.2f}."
    )

    llm_reply = _call_external_llm(message, history, market_summary)
    if llm_reply:
        return llm_reply

    # 1. Greetings & small talk
    if re.fullmatch(r'(hi|hello|hey|yo|good morning|good evening|hola)[!.\s]*', q):
        return (
            f"Hey! I'm your Market AI Assistant. Right now you're viewing **{target_sym}** "
            f"(`${ctx['live_price']:,.2f}`, **{ctx['sig_label']}**).\n\n"
            "You can ask me about any stock or crypto, request simpler explanations, ask how indicators work, "
            "or share feedback on what kind of trading style you prefer (e.g., scalping vs. swing trading)."
        )

    # 2. Thanks / positive feedback
    if any(p in q for p in ('thank', 'thanks', 'awesome', 'great', 'nice', 'helpful', 'good job')):
        return (
            f"You're welcome! Let me know if you want to dig deeper into **{target_sym}**, "
            "compare it against another asset, or test a trade in the **Paper Trading** tab."
        )

    # 3. User feedback / style adjustment ("too technical", "explain simply", "shorter", "disagree", "wrong")
    if any(p in q for p in ('too technical', 'simpler', 'explain simply', 'eli5', 'plain english', "don't understand", 'dont understand', 'confusing')):
        bias = "upward" if "BUY" in ctx['sig_label'] else ("downward" if "SELL" in ctx['sig_label'] else "sideways")
        return (
            f"Got it — let's keep it simple! Here's **{target_sym}** in plain English:\n\n"
            f"• **Price:** `${ctx['live_price']:,.2f}` ({ctx['chg_pct']:+.2f}%).\n"
            f"• **Overall Direction:** Our indicators lean **{bias}** right now ({ctx['sig_label']}).\n"
            f"• **Safety Net (Stop Loss):** If you enter a trade, `${ctx['risk'].get('stop_loss', 0):,.2f}` is the level to exit if it moves against you.\n"
            f"• **Target:** `${ctx['risk'].get('take_profit_1', 0):,.2f}` is the first realistic profit target."
        )

    if any(p in q for p in ('too long', 'shorter', 'tldr', 'brief', 'concise', 'summary')):
        return (
            f"**{target_sym} TL;DR:** `${ctx['live_price']:,.2f}` ({ctx['chg_pct']:+.2f}%) • "
            f"Signal: **{ctx['sig_label']}** • RSI: `{ctx['rsi']:.1f}` • "
            f"SL: `${ctx['risk'].get('stop_loss', 0):,.2f}` / TP1: `${ctx['risk'].get('take_profit_1', 0):,.2f}`."
        )

    if any(p in q for p in ('disagree', 'wrong', 'not sure', 'doubt', 'why do you think', 'why buy', 'why sell', 'why neutral')):
        trend = "EMA9 is above EMA21 (short-term uptrend)" if ctx['ema9'] > ctx['ema21'] else "EMA9 is below EMA21 (short-term downtrend)"
        return (
            f"Fair question — no indicator is ever 100% certain, and it's smart to challenge signals! "
            f"Here's the exact reasoning behind **{target_sym}**'s **{ctx['sig_label']}** call:\n\n"
            f"1. **Trend:** {trend}.\n"
            f"2. **Momentum (RSI):** `{ctx['rsi']:.1f}`.\n"
            f"3. **News Sentiment:** {ctx['sentiment_label']} (`{ctx['sentiment_score']:+.2f}`).\n\n"
            "If your own chart view disagrees, you can always test your thesis risk-free in the **Paper Trading** tab or override the direction in **AI Signals & Risk**."
        )

    # 4. Educational / concept questions ("what is rsi", "how does atr work", etc.)
    for term, explanation in _FINANCE_GLOSSARY.items():
        if re.search(rf'\b{re.escape(term)}\b', q) and any(w in q for w in ('what is', 'how does', 'explain', 'meaning', 'define', 'help')):
            return explanation

    # 5. Market hours question
    if any(w in q for w in ('market closed', 'market open', 'hours', 'after hours', 'weekend')):
        ms = ctx['market_status']
        return (
            f"**{target_sym} Market Status:** **{ms['status']}** ({ms['session']}, `{ms['et_time']}`).\n"
            f"{ms['detail']} When US stocks are closed, prices show the last session close, while Crypto (`BTC`, `ETH`, `SOL`) trades 24/7."
        )

    # 6. Specific live data queries (Sentiment, Support/Resistance, Risk, Technicals, or General)
    lines = [
        f"**{ctx.get('asset_name', target_sym)} ({target_sym})** • `${ctx['live_price']:,.2f}` ({ctx['chg_pct']:+.2f}%) • Market: **{ctx['market_status']['status']}**"
    ]

    if any(k in q for k in ('sentiment', 'news', 'headline')):
        lines.append(
            f"📰 **News Sentiment:** {ctx['sentiment_label']} "
            f"(score `{ctx['sentiment_score']:+.2f}` — {ctx.get('sentiment_dir', 'Neutral')})."
        )
    elif any(k in q for k in ('support', 'resistance', 'fib', 'fibonacci', 'level')):
        fib = ctx['fib']
        lines.append(
            f"📐 **Key Levels (50-bar):** Swing High `${fib.get('swing_high', 0):,.2f}` | "
            f"Fib 38.2% `${fib.get('fib_382', 0):,.2f}` | Fib 61.8% `${fib.get('fib_618', 0):,.2f}` | "
            f"Swing Low `${fib.get('swing_low', 0):,.2f}`."
        )
    elif any(k in q for k in ('risk', 'stop', 'sl', 'tp', 'target', 'position')):
        risk = ctx['risk']
        lines.append(
            f"🛡️ **ATR Risk Setup ({ctx['sig_label']}):** Stop Loss `${risk.get('stop_loss', 0):,.2f}` | "
            f"TP1 (1:2) `${risk.get('take_profit_1', 0):,.2f}` | TP2 (1:3) `${risk.get('take_profit_2', 0):,.2f}` | "
            f"ATR `{ctx['atr']:.2f}`."
        )
    elif any(k in q for k in ('rsi', 'macd', 'ema', 'indicator', 'technical')):
        rsi_state = "Overbought (>70)" if ctx['rsi'] > 70 else ("Oversold (<30)" if ctx['rsi'] < 30 else "Neutral/Balanced")
        trend_state = "Bullish (EMA9 > EMA21)" if ctx['ema9'] > ctx['ema21'] else "Bearish (EMA9 < EMA21)"
        lines.append(f"📊 **Technicals:** RSI `{ctx['rsi']:.1f}` ({rsi_state}) | Trend: {trend_state} | ATR `{ctx['atr']:.2f}`.")
        lines.append(f"🎯 **Composite Signal:** **{ctx['sig_label']}** ({ctx['sig_conf']} confidence).")
    else:
        rsi_state = "Overbought" if ctx['rsi'] > 70 else ("Oversold" if ctx['rsi'] < 30 else "Neutral")
        lines.append(
            f"🎯 **Signal:** **{ctx['sig_label']}** ({ctx['sig_conf']} confidence) | RSI `{ctx['rsi']:.1f}` ({rsi_state}) | "
            f"Sentiment: {ctx['sentiment_label']} (`{ctx['sentiment_score']:+.2f}`)."
        )
        if ctx['risk']:
            lines.append(
                f"🛡️ **Risk Levels:** SL `${ctx['risk'].get('stop_loss', 0):,.2f}` | "
                f"TP1 `${ctx['risk'].get('take_profit_1', 0):,.2f}` | Support `${ctx['fib'].get('fib_618', 0):,.2f}`."
            )

    lines.append("_Ask me to explain anything simpler, challenge the signal, or switch to another stock/coin!_")
    return "\n\n".join(lines)
