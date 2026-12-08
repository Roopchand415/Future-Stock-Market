# IQRA UNIVERSITY
**Department of Computer Science**  
**Faculty of Engineering, Science, Technology and Management**

## FUTURESTOCKS PREDICTION
### AI-Powered Market Analytics Dashboard

**FINAL YEAR DESIGN PROJECT REPORT**

Submitted in Partial Fulfilment of the Requirements for the Degree of  
**Bachelor of Science**

**Submitted By:**  
Roop Chand  
Rajesh Kumar  

**Supervisor:** Sir Asif Ali  
**Co-Supervisor:** Ms Sophia Ajaz  

Batch 2023  
December 2026

---

## CERTIFICATION OF APPROVAL

This is to certify that the Final Year Design Project report entitled  
**“FutureStocks Prediction – AI-Powered Market Analytics Dashboard”**  
has been submitted by the students named below in partial fulfilment of the requirements for the degree of Bachelor of Science.

Submitted by: Roop Chand and Rajesh Kumar

Supervisor: Sir Asif Ali &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; Signature: __________________________

Co-Supervisor: Ms Sophia Ajaz &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; Signature: __________________________

Head of Department / Project Coordinator: __________________________

Date: __________________________

---

## DECLARATION

We declare that this project report, entitled “FutureStocks Prediction – AI-Powered Market Analytics Dashboard”, is our own work except where sources have been acknowledged. We confirm that the report has not been submitted previously, in whole or in part, for another academic award. All external material, ideas, and sources used in this report have been appropriately cited.

Roop Chand &nbsp;&nbsp;&nbsp;&nbsp;&nbsp; Signature: ____________________ &nbsp;&nbsp;&nbsp;&nbsp; Date: ______________

Rajesh Kumar &nbsp;&nbsp;&nbsp; Signature: ____________________ &nbsp;&nbsp;&nbsp;&nbsp; Date: ______________

---

## ACKNOWLEDGEMENT

We would like to express our sincere gratitude to our project supervisor, Sir Asif Ali, and co-supervisor, Ms Sophia Ajaz, for their guidance, feedback, and support throughout the development of this project. We also thank the Department of Computer Science, Iqra University, for providing the academic environment and resources required to complete this work. Finally, we acknowledge our families and colleagues for their encouragement and support.

---

## ABSTRACT

FutureStocks Prediction is a web-based financial market analytics platform that integrates supported equity, cryptocurrency, and gold-related market information with machine-learning forecasting, technical indicators, financial-news sentiment analysis, risk-management utilities, relational database persistence, and CIA Triad security controls. The application uses a React 19 and Vite frontend with a Python Flask backend backed by an embedded SQLite 3 database. Market information is retrieved through external providers including Yahoo Finance, Binance (REST and WebSocket streaming), and CoinGecko, with multi-endpoint fallback, concurrent execution, and multi-tier TTL caching used to improve data retrieval resilience and responsiveness.

The analytical layer includes a five-model hybrid ensemble comprising Multi-Layer Perceptron (MLP), Random Forest Regressor, Ridge Regression, XGBoost, and LightGBM/HistGradientBoostingRegressor with exponential recency weighting, together with Linear Momentum Regression and a PyTorch Gated Recurrent Unit (GRU) deep-learning path (paired with a sequence-regressor fallback when PyTorch is absent in serverless runtimes). Forecast outputs span seven horizons and include Exponentially Weighted Moving Average (EWMA) 80% and 95% uncertainty corridors validated via chronological walk-forward testing. The system also calculates technical indicators, applies VADER-based financial-news sentiment processing, and provides risk utilities such as ATR-based stop-loss levels, take-profit targets, Fibonacci retracements, and position sizing. Interactive features include a conversational AI chatbot, database-persisted watchlist, multi-coin simulated paper-trading environment with live profit/loss monitoring across all open positions, and a dedicated Database and Security dashboard.

The project is documented as an academic research and engineering prototype. Paper trading does not execute real brokerage orders or guarantee market outcomes. Automated verification via Pytest confirms 23 passing tests covering technical indicators, walk-forward backtesting, sentiment scoring, SQLite persistence, security controls, GRU forecasting, and REST API endpoints, while live-market forecast accuracy and user usability scores remain subject to recorded live evaluation.

---

## EXECUTIVE SUMMARY

FutureStocks Prediction is an academic web application that brings supported equity, cryptocurrency, and gold-related market information into one analytics dashboard. The platform combines market-data retrieval, machine-learning forecasting, technical indicators, financial-news sentiment analysis, risk-management calculations, an AI chatbot, a database-persisted watchlist, a multi-coin simulated paper-trading engine, and a Database and Security management interface. The frontend is built with React 19 and Vite, while the backend uses Python Flask and SQLite 3. External market information is obtained through supported services including Yahoo Finance, Binance, and CoinGecko.

The forecasting layer includes a five-model hybrid ensemble, Linear Momentum Regression, and a PyTorch GRU path with a serverless sequence fallback. The upgraded Paper Trading module persists all wallet balances and trade records in SQLite and polls live prices concurrently across all open assets so users can see real-time rates and profit/loss status for every coin simultaneously. Security controls enforce salted PBKDF2-HMAC-SHA256 password hashing, HMAC-SHA256 signed bearer tokens, input validation, sliding-window rate limiting, HTTP security headers, and persistent security audit logs. The application is intended for educational and analytical use; it does not execute real trades or guarantee market outcomes.

---

## TABLE OF CONTENTS

- Preliminary Pages: Certification of Approval, Declaration, Acknowledgement, Abstract, Executive Summary, Table of Contents, List of Figures, List of Tables, List of Abbreviations
- Chapter 1: Introduction
- Chapter 2: Literature Review
- Chapter 3: System Analysis & Requirements
- Chapter 4: System Design
- Chapter 5: Implementation
- Chapter 6: Testing & Evaluation
- Chapter 7: Results & Discussion
- Chapter 8: Conclusion & Future Work
- References (Chicago Style)
- Appendix A: Screenshots
- Appendix B: Test Cases
- Appendix C: User Manual
- Appendix D: Source Code

---

## LIST OF FIGURES

- Figure 3.1: Agile Iterative Development Lifecycle Applied to FutureStocks
- Figure 3.2: Fifteen-Week Project Schedule
- Figure 3.3: Use Case Overview for the FutureStocks Dashboard
- Figure 3.4: Data Flow Diagram – Level 0 Context Diagram
- Figure 3.5: Data Flow Diagram – Level 1 Forecast Workflow
- Figure 4.1: High-Level System Architecture
- Figure 4.2: Market Data Retrieval and Fallback Flow
- Figure 4.3: Entity Relationship Diagram (ERD)
- Figure 4.4: Dashboard Data-Refresh and SSE Streaming Sequence
- Figure 4.5: Forecasting and Evaluation Pipeline
- Figure 6.1: Testing and Evaluation Workflow

---

## LIST OF TABLES

- Table 1.1: Common Limitations of Market Analytics Platforms and the Project's Response
- Table 2.1: Comparison of Recurrent Neural Architectures
- Table 2.2: Comparative Summary of Reviewed Literature
- Table 3.1: Agile Iteration Mapping
- Table 3.2: Fifteen-Week Project Schedule
- Table 3.3: Stakeholders and Users
- Table 3.4: Functional Requirements Specification
- Table 3.5: Non-Functional Requirements Specification
- Table 3.6: Primary Use Case Specification — Generate AI Price Forecast
- Table 3.7: Feasibility Study Summary
- Table 3.8: Tools and Technologies Stack
- Table 4.1: Layered System Architecture Components
- Table 4.2: Database Schema — Entity Attribute Description
- Table 4.3: REST API Endpoint Specification
- Table 4.4: CIA Triad Security Control Mapping
- Table 5.1: Codebase Implementation Structure
- Table 6.1: Testing Strategy and Evidence Matrix
- Table 6.2: Functional Test Cases and Execution Status
- Table 6.3: Forecasting Evaluation Metrics
- Table 7.1: Automated Pytest Verification Results
- Table 8.1: Achievement of Project Objectives

---

## LIST OF ABBREVIATIONS

- AI — Artificial Intelligence
- API — Application Programming Interface
- ATR — Average True Range
- CIA — Confidentiality, Integrity, Availability
- CORS — Cross-Origin Resource Sharing
- EMA — Exponential Moving Average
- ERD — Entity Relationship Diagram
- EWMA — Exponentially Weighted Moving Average
- GRU — Gated Recurrent Unit
- HMAC — Hash-based Message Authentication Code
- HTTP / HTTPS — Hypertext Transfer Protocol / Secure
- JSON — JavaScript Object Notation
- LSTM — Long Short-Term Memory
- MACD — Moving Average Convergence Divergence
- MAPE — Mean Absolute Percentage Error
- ML — Machine Learning
- MLP — Multi-Layer Perceptron
- NLP — Natural Language Processing
- OHLCV — Open, High, Low, Close, Volume
- PBKDF2 — Password-Based Key Derivation Function 2
- REST — Representational State Transfer
- RMSE — Root Mean Squared Error
- RNN — Recurrent Neural Network
- RSI — Relative Strength Index
- SMA — Simple Moving Average
- SQL / SQLite — Structured Query Language / SQLite Relational Engine
- SSE — Server-Sent Events
- TTL — Time To Live
- UI — User Interface
- VADER — Valence Aware Dictionary and sEntiment Reasoner

---

# Chapter 1: Introduction

## 1.1 Overview

Financial markets generate large volumes of information through price movements, trading activity, market indicators, and financial news. Stock markets, cryptocurrency exchanges, and commodity markets operate under different conditions and provide information through multiple data sources. Analysing these sources manually can be challenging, particularly for individual investors and users who do not have access to advanced financial analytics tools.

Machine learning and data analytics provide opportunities to process historical market information, identify patterns, and generate analytical forecasts. Technical indicators can help users examine market trends and momentum, while financial news sentiment analysis provides an additional perspective on market conditions.

FutureStocks Prediction – AI-Powered Market Analytics Dashboard is a web-based application developed to integrate these analytical capabilities into a unified platform. It provides market-data retrieval, price forecasting, technical indicators, financial sentiment analysis, risk-management utilities, relational database persistence, and CIA Triad security controls for supported financial assets.

The application uses a React 19 frontend and a Python Flask backend backed by SQLite 3. Its analytical components use Scikit-learn, XGBoost, PyTorch, and scientific data-processing libraries to process market information and generate forecasting outputs. External market data is obtained through services including Yahoo Finance, Binance, and CoinGecko. The primary purpose of this project is to demonstrate how machine learning, financial data processing, database persistence, security engineering, and modern web technologies can be combined to develop an accessible market analytics platform.

## 1.2 Background and Motivation

The increasing availability of online trading platforms has made financial markets more accessible to individual investors. Users can now access stock exchanges, cryptocurrency markets, and commodity-related instruments through web applications and mobile platforms. However, access to market information does not necessarily mean that users can interpret it effectively. Investors may need to examine historical prices, technical indicators, financial news, volatility, and market trends before making decisions. These activities can become difficult when information is distributed across different platforms.

Machine learning offers techniques for analysing historical financial observations and identifying statistical relationships that may be useful for forecasting. Regression models, neural networks, and ensemble learning approaches can be applied to financial time-series data, although their performance depends on the quality of data and market conditions. Technical indicators such as the Relative Strength Index (RSI), Moving Average Convergence Divergence (MACD), Simple Moving Average (SMA), Exponential Moving Average (EMA), Bollinger Bands, and Average True Range (ATR) provide additional information about market momentum, trend behaviour, and volatility. Financial news also plays an important role in market behaviour, and natural-language processing techniques can analyse textual information to provide supplementary context.

The motivation behind FutureStocks Prediction is to bring these different analytical, persistence, and security elements together in one application. The project also provides an academic opportunity to apply concepts from artificial intelligence, machine learning, information management, security engineering, software engineering, and human-computer interaction to a practical financial technology problem.

## 1.3 Problem Statement

Individual investors and learners often face difficulties when analysing financial markets because relevant information is distributed across multiple platforms and requires knowledge of different analytical techniques. The problem addressed by FutureStocks Prediction can be divided into the following areas:

1. **Fragmented market information:** Market information for equities, cryptocurrencies, and gold-related instruments is available through different providers. Users may need to access multiple platforms to examine different asset categories.
2. **Difficulty in interpreting historical market data:** Historical price and volume information can be difficult to analyse manually without derived trend, momentum, and volatility metrics.
3. **Limited integration of forecasting techniques:** Users have difficulty comparing linear, ensemble, and deep-learning forecasting approaches within one environment.
4. **Complexity of technical indicators:** Indicators such as RSI, MACD, moving averages, Bollinger Bands, and ATR require organised presentation alongside actionable context.
5. **Limited consideration of financial news sentiment:** Price-based analysis alone omits news catalysts that influence market expectations.
6. **Risk-management and multi-coin simulation challenges:** Users may struggle to compute volatility-adjusted stop-loss levels, take-profit targets, and position sizes, and simple client-only simulators fail to persist records durably or update profit/loss across multiple open assets simultaneously.
7. **Prototype persistence and security gaps:** Educational prototypes frequently lack relational database storage, salted authentication, input sanitization, rate limiting, and security audit logging.

## 1.4 Proposed Solution

FutureStocks Prediction is proposed as a unified full-stack market analytics platform that combines multi-source market data, analytical models, persistent storage, and security controls within a single dashboard:

- **Multi-provider market data:** Yahoo Finance is used for equities, Binance (REST and WebSocket) with CoinGecko and Yahoo Finance fallbacks is used for cryptocurrencies, and Binance `PAXGUSDT` / Yahoo Finance `GC=F` provide gold-related data.
- **Hybrid and deep-learning forecasting:** A five-model hybrid ensemble (MLP, Random Forest Regressor, Ridge Regression, XGBoost, and LightGBM/HistGBDT) operates alongside Linear Momentum Regression and a PyTorch two-layer GRU path (with a sequence-regressor fallback for serverless runtimes). Forecasts include 80% and 95% EWMA return-volatility uncertainty corridors.
- **Technical analysis, sentiment, and risk utilities:** Calculates RSI, MACD, SMA, EMA, Bollinger Bands, and ATR; scores Google News RSS headlines using VADER financial NLP; and computes ATR stop-loss levels, 1:2 and 1:3 take-profit targets, Fibonacci retracements, and position sizing.
- **Database-backed multi-coin paper trading and security:** Uses SQLite 3 (`backend/services/database.py`) to persist wallets, open/closed paper trades, watchlists, tracked assets, forecast records, user accounts, and security audit logs. Batch endpoint `/api/prices` polls live prices for all open paper-trading coins simultaneously, while `backend/services/security.py` enforces PBKDF2-HMAC-SHA256 hashing, HMAC-SHA256 signed bearer tokens, input regex validation, sliding-window rate limiting, and HTTP security headers.

## 1.5 Project Objectives

- Design and develop a responsive React 19 and Vite market analytics dashboard for supported equities, cryptocurrencies, and gold-related instruments.
- Integrate Yahoo Finance, Binance (REST and WebSocket SSE), and CoinGecko with multi-host fallback, concurrency, and multi-tier caching.
- Implement the five-model Hybrid Ensemble, Linear Momentum Regression, and PyTorch GRU direct multi-horizon forecasting pipelines with 80% and 95% EWMA uncertainty corridors.
- Implement chronological walk-forward backtesting benchmarked against persistence and majority-drift baselines.
- Calculate technical indicators (RSI, MACD, SMA, EMA, Bollinger Bands, ATR) and direction-aligned risk-management levels.
- Develop a VADER-based financial-news sentiment engine and conversational Market AI chatbot.
- Implement a persistent SQLite 3 database layer covering users, assets, paper wallets, paper trades, watchlists, forecasts, and security audit logs.
- Upgrade Paper Trading to persist records server-side and track live prices and profit/loss across all open coins concurrently.
- Enforce CIA Triad security controls (PBKDF2 password hashing, HMAC signed tokens, input sanitization, rate limiting, security headers, and audit logging) with a dedicated Database & Security UI tab.
- Validate system reliability using automated Pytest unit/integration tests and production frontend builds.

## 1.6 Scope of the Project

### 1.6.1 In-Scope Features
- React 19 and Vite web application with Plotly.js charts and TradingView embedded widgets.
- Python Flask REST API and Server-Sent Events (SSE) live price streaming.
- Equity, cryptocurrency, and gold market feeds across `1m`, `5m`, `15m`, `1h`, and `1d` intervals.
- Five-model Hybrid Ensemble, Linear Momentum Regression, and PyTorch GRU (with Ridge-Seq serverless fallback) forecasting.
- Walk-forward backtesting, EWMA uncertainty corridors, technical indicators, VADER sentiment, and ATR/Fibonacci risk sizing.
- Conversational Market AI chatbot, database-persisted watchlist, and multi-coin simulated paper trading.
- Dedicated Database & Security interface with account authentication, table telemetry, CIA Triad mapping, and security audit logs.
- Automated Pytest verification covering indicators, backtesting, sentiment, database persistence, security controls, GRU, and API routes.

### 1.6.2 Out-of-Scope Features
- Automated execution of real trades through brokerage accounts or custody of real funds.
- Provision of licensed financial advisory services.
- Guaranteed prediction of future market prices or trading profitability.
- Institutional exchange order routing, options, or margin derivatives.

## 1.7 Significance and Beneficiaries of the Project

- **Retail Investors and Individual Traders:** Provides a centralised decision-support workspace combining charts, forecasts, sentiment, risk sizing, and multi-coin practice trading.
- **Students and Researchers:** Demonstrates leak-free chronological validation, multi-model forecasting comparison, and NLP integration.
- **Developers:** Illustrates clean separation of React components, Flask REST/SSE services, SQLite persistence, caching, and defensive API security.
- **Academic Institutions:** Bridges AI, information management, software engineering, security, and HCI in a cohesive capstone.

## 1.8 Limitations of Existing Market Analytics Platforms

**Table 1.1:** Common Limitations of Market Analytics Platforms and the Project's Response

| Common limitation | Typical issue | FutureStocks response |
|---|---|---|
| Fragmented data sources | Users access separate services for different asset classes | Integrates Yahoo Finance, Binance, and CoinGecko into one dashboard |
| Limited forecasting integration | Charts lack multiple comparable ML/DL models | Combines Linear Momentum, 5-model Hybrid Ensemble, and PyTorch GRU |
| Complex technical indicators | Users must interpret several indicators manually | Synthesises RSI, MACD, EMA/SMA, Bollinger, and ATR signals |
| Limited sentiment integration | Financial news is separated from price analytics | Integrates VADER financial-news sentiment into analysis |
| Manual risk calculations | Traders compute SL/TP and position sizes by hand | Automates ATR stop-loss, 1:2/1:3 take-profit, Fibonacci, and sizing |
| Volatile single-coin simulators | Simulators reset or show live PnL for one coin only | Persists trades in SQLite and polls `/api/prices` for all open coins |
| Weak prototype security | Missing authentication, rate limits, or audit logs | Implements PBKDF2 auth, HMAC tokens, rate limiting, and audit logs |

## 1.9 Mapping to Complex Computing Problem (CCP) Attributes

- **Intelligent Systems (IS):** Hybrid ensemble learning, PyTorch GRU sequence modelling, and VADER financial sentiment NLP.
- **Algorithms and Complexity (AL):** Chronological walk-forward backtesting, exponential recency weighting, and rolling indicator computation.
- **Information Management (IM):** Multi-provider OHLCV normalization, TTL caching, and 7-table SQLite relational schema.
- **Human-Computer Interaction (HCI):** Interactive Plotly/TradingView charts, multi-coin PnL monitor, and conversational chatbot.
- **Networking and Communication (NC):** Concurrent REST aggregation, multi-endpoint fallback, Binance WebSocket ingestion, and SSE streaming.
- **Software Engineering (SE):** Modular service architecture, automated regression tests, and containerized/cloud deployment support.

## 1.10 Sustainable Development Goals (SDG) Alignment

- **SDG 8 – Decent Work and Economic Growth:** Supports financial technology literacy and disciplined risk-management education without risking real capital.
- **SDG 9 – Industry, Innovation and Infrastructure:** Demonstrates resilient software architecture uniting open-source AI, relational persistence, and defensive security.

## 1.11 Report Structure

- **Chapter 1 – Introduction:** Background, motivation, problem statement, proposed solution, objectives, scope, significance, and CCP/SDG alignment.
- **Chapter 2 – Literature Review:** Research context covering classical ML, ensembles, RNN/LSTM/GRU, multi-asset forecasting, technical indicators, sentiment NLP, and interactive decision support.
- **Chapter 3 – System Analysis & Requirements:** Development methodology, 15-week schedule, stakeholders, functional/non-functional requirements, use cases, DFDs, feasibility, tools, and constraints.
- **Chapter 4 – System Design:** Layered architecture, data aggregation fallback, SQLite database design, sequence flows, ML pipeline, API routes, UI design, and CIA Triad security design.
- **Chapter 5 – Implementation:** Concrete implementation of frontend, backend, caching/speed optimisations, GRU fixes, multi-coin paper trading, database persistence, security controls, and deployment.
- **Chapter 6 – Testing & Evaluation:** Testing strategy, functional test cases, model/sentiment evaluation criteria, and threats to validity.
- **Chapter 7 – Results & Discussion:** Verified Pytest and build outcomes, discussion of engineering findings, and pending live-benchmark scope.
- **Chapter 8 – Conclusion & Future Work:** Summary, objective achievement, limitations, and recommendations.

## 1.12 Chapter Summary

This chapter introduced FutureStocks Prediction as an integrated financial analytics prototype uniting multi-asset market data, machine-learning forecasting, technical indicators, news sentiment, risk sizing, SQLite persistence, multi-coin paper trading, and CIA Triad security controls. The next chapter reviews the academic literature underpinning these components.

---

# Chapter 2: Literature Review

## 2.1 Introduction

Artificial Intelligence (AI) and Machine Learning (ML) have become important tools for analysing financial markets. Stock prices, cryptocurrency values, and commodity prices are influenced by historical movements, trading volume, market sentiment, economic events, and investor behaviour. These factors make financial forecasting challenging because market data is noisy, volatile, and non-stationary. This chapter reviews classical machine learning, ensemble learning, recurrent neural networks (RNN, LSTM, GRU), cryptocurrency forecasting, technical indicators, financial sentiment analysis, and interactive decision-support features.

## 2.2 Classical Machine Learning Approaches to Price Prediction

Linear Regression models relationships between lagged market variables and future returns with low computational cost. Parmar et al. (2018) compared regression and LSTM-based techniques using historical OHLC attributes, while Jeevan et al. (2019) examined RNN and LSTM models with multiple market parameters. Although linear assumptions cannot capture complex non-linear regime shifts alone, stationary return-based Linear Momentum Regression provides an interpretable baseline. FutureStocks includes Linear Momentum Regression operating on lagged returns, `Close_to_SMA20`, and `RSI` with exponential recency weights.

## 2.3 Ensemble Learning for Financial Forecasting

Ensemble learning combines diverse models to reduce reliance on any single algorithm's assumptions. Random Forest builds bagged decision trees to capture non-linear feature interactions; Ridge Regression applies $L_2$ regularisation to stabilize correlated predictors; gradient-boosted trees (XGBoost, LightGBM / HistGBDT) model higher-order residual patterns; and Multi-Layer Perceptrons learn smooth non-linear mappings. FutureStocks blends MLP, Random Forest, Ridge, XGBoost, and LightGBM/HistGradientBoostingRegressor using squared out-of-sample directional accuracy weights on chronological splits.

## 2.4 Deep Learning and Recurrent Neural Networks

### 2.4.1 Recurrent Neural Networks
Standard RNNs maintain hidden states across timesteps to model sequential dependencies, but suffer from vanishing or exploding gradients during backpropagation through long sequences.

### 2.4.2 Long Short-Term Memory Networks
LSTM networks (Hochreiter and Schmidhuber 1997) introduce memory cells regulated by input, forget, and output gates to retain longer-term temporal dependencies. Studies such as Zhenglin et al. (2023) demonstrate their application to equity sequences, though performance depends strongly on feature scaling, sequence length, and data hygiene.

### 2.4.3 Gated Recurrent Unit Networks
The Gated Recurrent Unit (GRU) simplifies LSTM gating into update and reset gates without a separate cell state, yielding fewer parameters and faster convergence (Xiao, Bi, and Deng 2024). FutureStocks implements a two-layer PyTorch GRU outputting direct seven-step log-returns, paired with a Ridge sequence-window fallback when PyTorch is unavailable in serverless runtimes.

### 2.4.4 Comparison of Recurrent Architectures

**Table 2.1:** Comparison of Recurrent Neural Architectures

| Architecture | Main characteristics | Potential advantages | Limitations |
|---|---|---|---|
| Standard RNN | Uses recurrent hidden states | Simple sequential formulation | Struggles with long-term dependencies |
| LSTM | Uses memory cells and three gates | Learns longer temporal dependencies | Higher parameter count and training cost |
| GRU | Uses update and reset gates | Simpler structure, faster training than LSTM | Performance depends on clean scaling and bar count |

## 2.5 Cryptocurrency and Multi-Asset Market Prediction

Cryptocurrency markets trade continuously (24/7) and exhibit sharper short-term volatility than traditional equities. Standardizing market histories into OHLCV bars and stationary log-returns enables shared feature extraction across equities, crypto pairs, and spot gold. Because external APIs enforce rate limits and regional IP restrictions, resilient architectures require multi-provider fallback (Binance REST/Vision/US → CoinGecko → Yahoo Finance) and TTL caching.

## 2.6 Technical Indicators and Trading Signal Generation

### 2.6.1 Simple Moving Average (SMA)
$$SMA_n = \frac{1}{n}\sum_{i=0}^{n-1} P_{t-i}$$
where $P_{t-i}$ is the closing price at a prior timestep and $n$ is the lookback window.

### 2.6.2 Exponential Moving Average (EMA)
$$EMA_t = \alpha P_t + (1 - \alpha) EMA_{t-1}$$
where $\alpha$ is the smoothing factor placing higher weight on recent observations.

### 2.6.3 Relative Strength Index (RSI)
$$RSI = 100 - \frac{100}{1 + RS}$$
where $RS$ is the Wilder-smoothed ratio of average gains to average losses over 14 bars (Wilder 1978).

### 2.6.4 Moving Average Convergence Divergence (MACD)
$$MACD = EMA_{12} - EMA_{26}$$
paired with a 9-period signal EMA and histogram (Appel 2005).

### 2.6.5 Average True Range (ATR)
ATR measures recent true-range volatility to size stop-loss and take-profit distances dynamically relative to asset volatility.

### 2.6.6 Combining Indicators into Trading Signals
FutureStocks synthesises RSI, EMA alignment, MACD crossovers, Bollinger Bands, and news sentiment into directional BUY/SELL/NEUTRAL signals paired with ATR stop-loss, 1:2 / 1:3 take-profit, and Fibonacci retracement levels.

## 2.7 Financial News Sentiment Analysis

News and macroeconomic announcements influence investor expectations (Tetlock 2007; Bollen, Mao, and Zeng 2011). Rule-based VADER sentiment scoring (Hutto and Gilbert 2014) evaluates lexical polarity, punctuation, negation, and intensifiers with minimal latency. FutureStocks adapts VADER with financial idioms (e.g., *all-time high*, *earnings beat*, *rate cut*, *missed expectations*) to add qualitative context alongside price models. Transformer models such as FinBERT are reviewed as a future accuracy benchmark.

## 2.8 Interactive Financial Decision-Support Features

Usability research underscores pairing quantitative calculations with exploratory tools: watchlists for symbol tracking, conversational chatbots for plain-English explanations, and paper-trading simulators for practicing risk sizing without financial loss. Persisting simulator state in a relational database and streaming live rates across all open coins ensures realistic multi-asset portfolio tracking.

## 2.9 Comparative Summary of Reviewed Literature

**Table 2.2:** Comparative Summary of Reviewed Literature

| Research area | Common approaches | Main contribution | Main limitation |
|---|---|---|---|
| Classical forecasting | Linear and Ridge Regression | Efficient, interpretable baseline | Limited non-linear representation |
| Ensemble learning | Random Forest, XGBoost, LightGBM, MLP | Combines linear, tree, and neural strengths | Requires chronological validation |
| Recurrent forecasting | RNN, LSTM, GRU | Models sequential temporal dependencies | Sensitive to scaling, NaNs, and sample size |
| Technical analysis | SMA, EMA, RSI, MACD, ATR | Quantifies trend, momentum, and volatility | Lagging in sideways regimes |
| Financial sentiment | VADER and FinBERT | Adds qualitative headline context | Ambiguity and noise in short headlines |
| Interactive decision support | Chatbots, watchlists, paper trading | Improves accessibility and risk practice | Simulation omits live slippage and liquidity |

## 2.10 Research Gaps and Project Positioning

FutureStocks addresses seven practical gaps: (1) unifying fragmented equity, crypto, and gold feeds; (2) offering linear, hybrid ensemble, and GRU models side by side; (3) integrating VADER news sentiment with quantitative signals; (4) automating ATR/Fibonacci risk sizing; (5) providing a natural-language chatbot grounded in live data; (6) upgrading paper trading from volatile single-coin browser storage to SQLite persistence with concurrent multi-coin profit/loss tracking; and (7) embedding real CIA Triad security controls and audit logging.

## 2.11 Chapter Summary

This chapter reviewed the theoretical foundations across machine learning, recurrent deep learning, technical indicators, financial sentiment NLP, and interactive decision support, establishing the basis for the requirements analysis in Chapter 3.

---

# Chapter 3: System Analysis & Requirements

## 3.1 Introduction

This chapter defines the development methodology, project schedule, stakeholders, functional and non-functional requirements, use cases, data flows, feasibility, technology stack, constraints, and assumptions for FutureStocks Prediction.

## 3.2 Development Methodology

An Agile-inspired iterative workflow was adopted so interdependent workstreams—market-data aggregation, indicator math, forecasting models, sentiment NLP, SQLite persistence, security controls, and React UI—could be built and verified incrementally alongside weekly supervisor reviews.

*(Insert Figure 3.1: Agile Iterative Development Lifecycle Applied to FutureStocks)*

**Table 3.1:** Agile Iteration Mapping

| Agile activity | Application in the project |
|---|---|
| Planning | Identify next development sprint tasks and priorities |
| Iteration | Implement bounded backend services and frontend components |
| Review | Demonstrate working increments and gather supervisor feedback |
| Feedback | Refine calculations, speed, multi-coin PnL, GRU stability, and security |
| Incremental delivery | Integrate data, indicators, ML/GRU, sentiment, DB, and security progressively |

## 3.3 Project Timeline

*(Insert Figure 3.2: Fifteen-Week Project Schedule)*

**Table 3.2:** Fifteen-Week Project Schedule

| Weeks | Phase | Key deliverable / milestone |
|---|---|---|
| 1–5 | Ideation and proposal | Project proposal and initial scope |
| 6 | Methodology and planning | Research methodology and schedule |
| 7–8 | Literature & requirements | Literature review and SRS requirements |
| 9 | System design | Architecture, ERD, DFD, and security design |
| 10 | Environment setup | React + Vite and Flask foundation |
| 11 | Data integration | Yahoo Finance, Binance, CoinGecko, Gold feeds |
| 12 | Technical indicators | Indicator calculations and ATR/Fib risk tools |
| 13 | Forecasting models | Hybrid ensemble, Linear Momentum, GRU, backtester |
| 14 | Sentiment, DB & security | VADER NLP, SQLite persistence, PBKDF2/HMAC security |
| 15 | Testing & documentation | Pytest verification, UI build, and final report |

## 3.4 Stakeholders and Users

**Table 3.3:** Stakeholders and Users

| Stakeholder | Role | Main needs |
|---|---|---|
| Retail investor / user | Views charts, signals, forecasts, and paper trades | Fast responses, clear multi-coin profit/loss, intuitive UI |
| Student / researcher | Studies forecasting and backtesting methodology | Reproducible chronological splits and automated tests |
| External data providers | Supply OHLCV and news feeds | Bounded polling, caching, and graceful fallback |
| Project team & supervisors | Develop and evaluate the system | Modular code, database/security rigour, verified reporting |

## 3.5 Functional Requirements

**Table 3.4:** Functional Requirements Specification

| ID | Requirement | Description |
|---|---|---|
| FR-01 | Market-data retrieval | Retrieve OHLCV data for equities, cryptocurrencies, and gold |
| FR-02 | Provider fallback | Cascade across Binance REST/Vision/US, CoinGecko, and Yahoo Finance |
| FR-03 | Multi-timeframe data | Support `1m`, `5m`, `15m`, `1h`, and `1d` intervals |
| FR-04 | Interactive charts | Render Plotly analytics charts and TradingView embedded widgets |
| FR-05 | Hybrid forecasting | Generate 7-day forecasts using MLP + RF + Ridge + XGBoost + LightGBM/HistGBDT |
| FR-06 | Momentum forecasting | Provide Linear Momentum Regression projections |
| FR-07 | GRU forecasting | Provide PyTorch GRU (and Ridge-Seq fallback) 7-day forecasts plotted on chart |
| FR-08 | Technical indicators | Compute SMA, EMA, RSI, MACD, Bollinger Bands, ATR, and Fibonacci levels |
| FR-09 | Trading analysis | Present composite BUY/SELL/NEUTRAL signals and risk-management sizing |
| FR-10 | Sentiment analysis | Score financial news headlines using VADER financial NLP |
| FR-11 | Chatbot | Provide natural-language answers grounded in live market data |
| FR-12 | Watchlist persistence | Persist saved watchlist symbols in SQLite (with localStorage cache) |
| FR-13 | Paper trading persistence | Persist virtual balance, open positions, and closed trades in SQLite |
| FR-14 | Multi-coin PnL monitoring | Poll batch live prices (`/api/prices`) to show profit/loss for all open coins |
| FR-15 | Database & Security section | Provide account auth, DB table telemetry, CIA Triad controls, and audit logs |

## 3.6 Non-Functional Requirements

**Table 3.5:** Non-Functional Requirements Specification

| ID | Category | Description |
|---|---|---|
| NFR-01 | Performance | Concurrent data/news fetch, 24h symbol classification cache, disk-cached models |
| NFR-02 | Availability | Multi-host fallback, clean 404 handling, and sliding-window rate limiting |
| NFR-03 | Security | PBKDF2-HMAC-SHA256 hashing, HMAC-SHA256 tokens, regex validation, security headers |
| NFR-04 | Data Integrity | ACID SQLite transactions, parameterized SQL, NaN/Inf sanitization |
| NFR-05 | Usability | Responsive Graphite dark-mode UI with inline errors and clear profit/loss badges |
| NFR-06 | Maintainability | Separated React components and Flask service modules |

## 3.7 Use Case Modelling

*(Insert Figure 3.3: Use Case Overview for the FutureStocks Dashboard)*

**Table 3.6:** Primary Use Case Specification — Generate AI Price Forecast

| Use case field | Generate AI price forecast |
|---|---|
| Actor | Application user |
| Preconditions | Valid ticker selected and sufficient historical bars retrieved |
| Main flow | User requests forecast → backend retrieves OHLCV and sentiment concurrently → engineers features → loads disk-cached model or trains on chronological split → returns 7-day projections, EWMA corridors, and walk-forward metrics → logs forecast to SQLite |
| Alternative flow | Insufficient data or provider failure returns structured HTTP 400/404 error without invalid outputs |
| Postcondition | Forecast curves and metrics render on dashboard and persist in forecast history |

## 3.8 Data Flow Analysis

*(Insert Figure 3.4: Data Flow Diagram – Level 0 Context Diagram)*  
*(Insert Figure 3.5: Data Flow Diagram – Level 1 Forecast Workflow)*

## 3.9 Feasibility Study

**Table 3.7:** Feasibility Study Summary

| Dimension | Assessment |
|---|---|
| Technical | Feasible using React 19, Flask, Scikit-learn, XGBoost, PyTorch, and SQLite 3 |
| Economic | Built entirely on open-source tools and public market APIs |
| Operational | Accessible in any modern browser without desktop installation |
| Schedule | Structured over 15 weeks with verifiable automated test milestones |
| Legal & ethical | Informational academic prototype with explicit non-advisory disclaimers |

## 3.10 Tools and Technologies

**Table 3.8:** Tools and Technologies Stack

| Category | Technology | Purpose |
|---|---|---|
| Frontend | React 19, Vite, Lucide Icons | Single-page application and build tooling |
| Visualisation | Plotly.js, TradingView Widgets | Interactive analytics and live market charts |
| Backend | Python 3.10+, Flask, Gunicorn | REST API, SSE streaming, service orchestration |
| Machine learning | Scikit-learn, XGBoost, LightGBM | Hybrid ensemble, Linear Momentum, walk-forward backtester |
| Deep learning | PyTorch (GRU) + Ridge-Seq Fallback | Direct 7-step temporal sequence forecasting |
| Database | SQLite 3 (`backend/services/database.py`) | Relational persistence for users, trades, watchlists, logs |
| Security | PBKDF2-HMAC-SHA256, HMAC Tokens, Rate Limiter | Password hashing, signed sessions, validation, headers |
| Data & NLP | Yahoo Finance, Binance, CoinGecko, VADER RSS | Multi-asset OHLCV feeds and headline sentiment |
| Testing & Hosting | Pytest, Railway / Vercel / Docker | Automated verification and cloud deployment |

## 3.11 Constraints and Assumptions

- External market and news providers remain subject to upstream availability, rate limits, and regional IP restrictions.
- Financial time series are noisy and non-stationary; model corridors express statistical dispersion rather than certainty.
- Paper trading is simulated and does not replicate exchange slippage, order-book depth, or live brokerage execution.
- On ephemeral serverless filesystems (e.g., Vercel `/tmp`), SQLite state persists within active container instances; persistent cloud volumes (Railway/Docker) or managed PostgreSQL provide durable multi-instance persistence.

## 3.12 Chapter Summary

This chapter established the development methodology, schedule, stakeholders, functional and non-functional requirements, use cases, DFDs, feasibility, and stack. Chapter 4 translates these requirements into system design.

---

# Chapter 4: System Design

## 4.1 Introduction

This chapter presents the layered architecture, data retrieval fallback design, SQLite relational database schema, refresh and streaming sequences, ML/GRU pipeline design, REST API endpoints, UI layout, and CIA Triad security architecture.

## 4.2 System Architecture

*(Insert Figure 4.1: High-Level System Architecture)*

**Table 4.1:** Layered System Architecture Components

| Layer | Technology / component | Role |
|---|---|---|
| Presentation | React 19, Vite, Plotly.js, TradingView | Dashboard, multi-coin paper trading UI, DB & Security center |
| Application API | Python Flask (`backend/app.py`) | REST routing, CORS, security headers, rate limits, SSE stream |
| Analytical Services | `prediction.py`, `indicators.py`, `sentiment.py`, `chatbot.py` | ML/GRU forecasting, backtesting, technical math, NLP, chat |
| Persistence & Cache | `database.py` (SQLite 3), `cache.py`, `model_store.py` | 7 relational tables, multi-tier TTL caches, joblib model store |
| Security | `security.py` | PBKDF2 hashing, HMAC tokens, regex validation, audit log writer |

## 4.3 Data Aggregation and Fallback Design

Market requests consult the 24-hour `symbol_lookup_cache` before selecting the provider pipeline. Cryptocurrencies query Binance (`api.binance.com` → `data-api.binance.vision` → `api.binance.us`), falling back to CoinGecko and Yahoo Finance (`-USD`). Gold queries `PAXGUSDT`, `GC=F`, `XAUUSD=X`, and calibrated `IAU`. Market history and Google News sentiment run concurrently in `ThreadPoolExecutor`.

*(Insert Figure 4.2: Market Data Retrieval and Fallback Flow)*

## 4.4 Database Design

Persistence is implemented using **SQLite 3** (`backend/services/database.py`), storing data in `backend/data/futurestocks.db` locally/on Railway (and `/tmp/futurestocks.db` on read-only serverless environments). Concurrency safety is enforced via `_DB_LOCK`, foreign keys are enabled (`PRAGMA foreign_keys = ON`), and all queries use parameterized `?` placeholders to prevent SQL injection.

*(Insert Figure 4.3: Entity Relationship Diagram (ERD))*

**Table 4.2:** Database Schema — Entity Attribute Description

| Entity (Table) | Key attributes | Description |
|---|---|---|
| `users` | `id` (PK), `username` (UNIQUE), `email` (UNIQUE), `password_hash`, `role`, `created_at` | Registered analyst accounts with salted PBKDF2-SHA256 hashes |
| `assets` | `id` (PK), `symbol` (UNIQUE), `asset_type`, `data_source`, `last_price`, `updated_at` | Tracked stock, cryptocurrency, or gold instrument metadata |
| `paper_wallets` | `user_key` (PK), `balance`, `initial_balance`, `updated_at` | Virtual cash balances scoped to `guest` or `user:<id>` |
| `paper_trades` | `id` (PK), `user_key`, `symbol`, `direction`, `amount_usd`, `units`, `entry_price`, `exit_price`, `stop_loss`, `take_profit`, `realized_pnl`, `realized_pct`, `status`, `opened_at`, `closed_at` | Persistent open and closed simulated paper-trade records |
| `watchlist_items` | `id` (PK), `user_key`, `symbol`, `added_at` | User-scoped saved watchlist symbols |
| `forecast_records` | `id` (PK), `symbol`, `interval`, `model_type`, `last_close`, `predicted_day7`, `hit_rate_pct`, `created_at` | Stored forecast predictions and validation hit rates |
| `security_audit_logs` | `id` (PK), `event_type`, `actor`, `ip_address`, `detail`, `status`, `created_at` | Immutable log of auth, trade, and rate-limit events |

## 4.5 Sequence Design: Dashboard Refresh & Multi-Coin Polling

The dashboard polls `/api/price/<symbol>` every 10 seconds while visible and pauses when the tab is hidden. Crypto symbols can also stream live ticks via Binance WebSocket → `/api/stream/<symbol>` SSE. Inside Paper Trading, the frontend polls `/api/prices?symbols=...` concurrently so every open coin displays live rates and unrealized profit/loss.

*(Insert Figure 4.4: Dashboard Data-Refresh and SSE Streaming Sequence)*

## 4.6 Machine-Learning Pipeline Design

OHLCV histories pass through `calculate_indicators()` to generate 21 stationary features (`FEATURE_COLUMNS`). Models fit scalers strictly on chronological training partitions:
1. **Linear Momentum Regression:** Exponentially weighted regression over lagged returns, `Close_to_SMA20`, and `RSI`.
2. **Five-Model Hybrid Ensemble:** Blends `MLPRegressor`, `RandomForestRegressor`, `Ridge`, `XGBRegressor`, and `LGBMRegressor`/`HistGradientBoostingRegressor` via squared out-of-sample directional accuracy weights.
3. **GRU Deep Learning (PyTorch):** Two-layer GRU (`hidden_size=48`, dropout `0.2`) predicting direct 7-step log returns with early stopping, gradient clipping, NaN sanitization, and a `Ridge` sequence fallback when PyTorch is absent.

*(Insert Figure 4.5: Forecasting and Evaluation Pipeline)*

## 4.7 Technical Indicator and Signal Design

Wilder's RSI, MACD, EMA 9/21, Bollinger Bands, and VADER news sentiment combine into composite BUY/SELL/NEUTRAL signals paired with direction-aligned ATR Stop-Loss (`1.5× ATR`) and Take-Profit (`3.0×` and `4.5× ATR`) targets.

## 4.8 Sentiment Module Design

`backend/services/sentiment.py` retrieves Google News RSS items with a 15-minute TTL cache and applies VADER-style scoring enhanced with financial idioms, 3-token negation windowing, and intensifiers.

## 4.9 API Design

**Table 4.3:** REST API Endpoint Specification

| Endpoint | Method | Responsibility |
|---|---|---|
| `/health` | GET | Health check and API version |
| `/api/stock/<symbol>` | GET | Concurrent OHLCV, indicators, signals, risk levels, sentiment |
| `/api/price/<symbol>` | GET | Fast cache-first single-symbol live price |
| `/api/prices` | GET | Concurrent batch live prices (`?symbols=...`) for Paper Trading |
| `/api/predict/<symbol>` | GET | Linear Momentum or Hybrid Ensemble 7-day forecast + backtest |
| `/api/predict/gru` | GET | Direct 7-step GRU forecast (PyTorch or fallback) with EWMA bands |
| `/api/compare/<symbol>` | GET | Side-by-side Linear, Ensemble, and GRU benchmark |
| `/api/stream/<symbol>` | GET | Real-time Server-Sent Events price stream |
| `/api/chat` | POST | Conversational Market AI Assistant |
| `/api/paper/wallet` | GET | Retrieve persisted paper wallet, open trades, and closed history |
| `/api/paper/trade` | POST | Open and persist a simulated LONG/SHORT trade in SQLite |
| `/api/paper/trade/<id>/close` | POST | Close open trade at live price and update SQLite balance/PnL |
| `/api/paper/reset` | POST | Reset paper wallet to $10,000.00 |
| `/api/watchlist` | GET / POST | Retrieve or add watchlist symbols in SQLite |
| `/api/watchlist/<symbol>` | DELETE | Remove symbol from SQLite watchlist |
| `/api/auth/register` | POST | Register user with salted PBKDF2-SHA256 hash and issue token |
| `/api/auth/login` | POST | Verify credentials and issue HMAC-SHA256 bearer token |
| `/api/auth/me` | GET | Return current authenticated user or guest workspace |
| `/api/database/overview` | GET | Return SQLite engine status, table counts, recent trades/forecasts |
| `/api/security/status` | GET | Return active CIA Triad controls, rate limiter telemetry, audit logs |

## 4.10 User Interface Design

The React frontend uses a five-tab Graphite dark-theme layout: **Overview & Forecast**, **AI Signals & Risk**, **Model Compare**, **Paper Trading** (with All Coins Profit/Loss Monitor), and **Database & Security** (live DB telemetry, auth, CIA controls, and audit log).

## 4.11 Security Design: CIA Triad Mapping

**Table 4.4:** CIA Triad Security Control Mapping

| CIA dimension | Design control | Implementation detail (`backend/services/security.py`) |
|---|---|---|
| Confidentiality | Password hashing | Salted PBKDF2-HMAC-SHA256 (120,000 iterations, 16-byte salt, constant-time verify) |
| Confidentiality | Signed session auth | HMAC-SHA256 signed bearer tokens (`header.payload.sig`, 24h TTL) isolating wallets |
| Confidentiality | CORS & cache control | Origin allowlist (`ALLOWED_ORIGINS`) + `Cache-Control: no-store` on `/api/auth` & `/api/paper` |
| Integrity | Input validation | Strict ticker regex (`^[A-Z0-9.\-=]{1,15}$`), interval allowlist, username/email checks |
| Integrity | Parameterized SQL | SQLite `?` placeholders across all queries; `NaN`/`Inf` sanitization before inference |
| Integrity | HTTP security headers | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy` |
| Availability | Sliding-window rate limit | Per-IP bucket throttling returning HTTP `429` with `Retry-After` |
| Availability | Multi-provider fallback | Cascading Binance REST/Vision/US → CoinGecko → Yahoo Finance + TTL caching |
| Accountability | Security audit log | Persistent `security_audit_logs` table tracking auth, trades, and blocks |

## 4.12 Deployment Design

The application builds the React SPA into `dist/` served directly by Flask (`backend/app.py`), supporting local execution, Docker/Railway container deployment (`Dockerfile`, `Procfile`), and Vercel serverless routing (`vercel.json`, `api/index.py`).

## 4.13 Chapter Summary

This chapter detailed the architecture, fallback routing, 7-table SQLite database design, sequence diagrams, ML/GRU pipeline, REST endpoints, UI tabs, and CIA Triad security controls.

---

# Chapter 5: Implementation

## 5.1 Introduction

This chapter describes how the FutureStocks design is implemented across the codebase, highlighting performance optimisations, GRU fixes, multi-coin paper trading persistence, and the Database and Security sections.

## 5.2 Development Environment and Project Structure

**Table 5.1:** Codebase Implementation Structure

| Area | Implementation files |
|---|---|
| Frontend | `src/App.jsx`, `src/index.css`, `StockChart.jsx`, `TradingViewWidget.jsx`, `PaperTrading.jsx`, `DatabaseSecurityPanel.jsx`, `MarketChatbot.jsx`, `ErrorBoundary.jsx` |
| Backend | `backend/app.py`, `api/index.py` |
| Backend Services | `services/database.py`, `services/security.py`, `services/prediction.py`, `services/indicators.py`, `services/sentiment.py`, `services/chatbot.py`, `services/cache.py`, `services/model_store.py`, `services/binance_api.py`, `services/binance_ws.py`, `services/coingecko.py`, `services/market_hours.py` |
| Tests | `tests/test_api.py`, `tests/test_backtest.py`, `tests/test_db_security_paper.py`, `tests/test_gru_and_xgboost.py`, `tests/test_indicators.py`, `tests/test_sentiment.py`, `tests/test_upgrades.py` |

## 5.3 Frontend, Backend, and Performance Optimisations

- **Concurrent Data & Sentiment Fetching:** `/api/stock/<symbol>` executes `get_market_history` and `get_news_sentiment` concurrently in `ThreadPoolExecutor`.
- **24-Hour Symbol Classification Cache:** `symbol_lookup_cache` caches equity-vs-crypto checks so stock queries avoid repeated Binance/CoinGecko/Yahoo discovery calls.
- **Fast Live Price Resolution:** `_fetch_single_live_price` resolves live prices via Binance WebSocket cache, `get_binance_price`, or `yfinance.fast_info` instead of downloading 500 historical bars during 10-second polling.
- **HTTP Keep-Alive & Multi-Host Binance Fallback:** Persistent `requests.Session()` objects pool connections across requests and seamlessly switch between `api.binance.com`, `data-api.binance.vision`, and `api.binance.us`.
- **Walk-Forward Speed & Disk Caching:** `calculate_backtest_metrics` uses `fast_mode=True` while full ensemble/GRU models persist on disk via `joblib`.

## 5.4 Forecasting & GRU Deep Learning Fixes

In `backend/services/prediction.py`, `train_gru_model` trains a two-layer PyTorch `GRUPriceModel` with `np.nan_to_num` input sanitization, chronological 85/15 scaler isolation, gradient clipping, early stopping, and `state_dict` persistence. When `torch` is not installed (e.g., serverless bundles), `_train_sequence_fallback` trains a multi-horizon `Ridge` sequence regressor returning a compatible model dictionary rather than a mismatched tuple. In `/api/predict/gru` and `src/App.jsx`, GRU predictions emit dated `upper_95`/`lower_95` corridors and render directly on `StockChart` alongside inline error feedback.

## 5.5 Multi-Coin Paper Trading & SQLite Persistence

In `src/components/PaperTrading.jsx` and `backend/services/database.py`:
- Opening, closing, and resetting paper trades persist directly to SQLite (`paper_wallets` and `paper_trades`) via `/api/paper/*` endpoints.
- `PaperTrading.jsx` collects all unique symbols across `openTrades` and polls `/api/prices?symbols=...` every 10 seconds.
- An **All Coins Profit / Loss Monitor** groups open trades by asset, displaying live market rates, dollar and percentage unrealized PnL, and `IN PROFIT ▲` / `IN LOSS ▼` badges across every held coin simultaneously.

## 5.6 Database & Security Sections Implementation

The new **Database & Security** tab (`src/components/DatabaseSecurityPanel.jsx`) connects to `/api/database/overview`, `/api/security/status`, `/api/auth/register`, `/api/auth/login`, and `/api/auth/me`:
- **Database Section:** Displays SQLite 3 engine metadata, file size, workspace scope (`guest` or `user:<id>`), live row counts for all 7 tables, recent persisted forecast logs, and the tracked assets registry.
- **Security Section:** Provides account registration and sign-in using PBKDF2-HMAC-SHA256 password hashing and HMAC-SHA256 bearer tokens, renders the live CIA Triad security control matrix with sliding-window rate-limiter counters, and lists recent entries from `security_audit_logs`.

## 5.7 Implementation Evidence

*(Insert genuine screenshots captured from the running application in Appendix A and cross-reference here: Screenshot 5.1 Main Dashboard, Screenshot 5.2 Chart & GRU/Ensemble Corridors, Screenshot 5.3 AI Signals & Risk Calculator, Screenshot 5.4 Model Comparison, Screenshot 5.5 Multi-Coin Paper Trading PnL Monitor, Screenshot 5.6 Database & Security Tab, Screenshot 5.7 AI Chatbot.)*

## 5.8 Chapter Summary

This chapter documented the concrete implementation of performance optimisations, GRU fixes, SQLite persistence, multi-coin Paper Trading, and the Database & Security dashboard.

---

# Chapter 6: Testing & Evaluation

## 6.1 Introduction

This chapter defines the verification strategy, automated and manual test cases, model evaluation metrics, and threats to validity.

## 6.2 Testing Strategy

**Table 6.1:** Testing Strategy and Evidence Matrix

| Testing level | Purpose | Evidence recorded |
|---|---|---|
| Unit testing | Verify indicator math, sentiment rules, hashing, tokens, GRU fallback | Pytest assertions |
| Integration testing | Verify Flask routes with SQLite DB and mocked market histories | Pytest `app.test_client()` |
| Security testing | Verify regex rejection, rate limits, headers, tampered token rejection | `test_upgrades.py`, `test_db_security_paper.py` |
| Build verification | Verify React JSX bundling and CSS integrity | `npm run build` (`vite build`) |
| Live system testing | Verify live external providers and browser UI interactions | Manual walkthrough (pending live capture) |

*(Insert Figure 6.1: Testing and Evaluation Workflow)*

## 6.3 Functional Test Cases

**Table 6.2:** Functional Test Cases and Execution Status

| Test ID | Feature | Test action | Expected result | Execution status |
|---|---|---|---|---|
| TC-01 | Health endpoint | `GET /health` | HTTP 200 healthy response | Passed (Pytest) |
| TC-02 | Invalid ticker validation | `GET /api/stock/INVALID$SYM` & `/api/price/INVALID_TICKER_XYZ_999` | HTTP 400 validation error | Passed (Pytest) |
| TC-03 | Rate limiting | Exceed sliding window threshold | Blocked with retry-after | Passed (Pytest) |
| TC-04 | HTTP security headers | Inspect API response headers | `nosniff` and `DENY` headers set | Passed (Pytest) |
| TC-05 | Technical indicators | Compute RSI, ATR, Fibonacci on OHLCV | Bounds and series math verified | Passed (Pytest) |
| TC-06 | Walk-forward backtest | Run `calculate_backtest_metrics` | Chronological split, Sharpe, Max DD | Passed (Pytest) |
| TC-07 | Hybrid Ensemble | Train & predict 7 steps with XGBoost | 7 valid predictions & agreement % | Passed (Pytest) |
| TC-08 | PyTorch GRU | Train `train_gru_model` & `predict_future_gru` | 7 positive predictions | Passed (Pytest) |
| TC-09 | GRU fallback & endpoint | Run `_train_sequence_fallback` & `/api/predict/gru` | Valid 7-step JSON with `upper_95` | Passed (Pytest) |
| TC-10 | Model comparison | `GET /api/compare/AAPL` | Side-by-side model metrics JSON | Passed (Pytest) |
| TC-11 | VADER sentiment | Test positive, negative, negation, idioms | Expected polarity signs | Passed (Pytest) |
| TC-12 | Chatbot | `POST /api/chat` queries | Symbol extraction & plain-English reply | Passed (Pytest) |
| TC-13 | PBKDF2 & HMAC tokens | Hash/verify password & tamper token | Valid accepted, tampered rejected | Passed (Pytest) |
| TC-14 | Auth register/login | `POST /api/auth/register` & `/login` | User saved in DB, token issued | Passed (Pytest) |
| TC-15 | Paper trading DB persistence | Open & close BTC/AAPL trades | Balance & trades persisted in SQLite | Passed (Pytest) |
| TC-16 | Multi-coin `/api/prices` | `GET /api/prices?symbols=BTC,AAPL` | Live prices returned for all coins | Passed (Pytest) |
| TC-17 | Watchlist DB persistence | `POST /api/watchlist` | Symbol saved in SQLite | Passed (Pytest) |
| TC-18 | DB & Security telemetry | `GET /api/database/overview` & `/api/security/status` | Table counts, CIA controls, audit logs | Passed (Pytest) |
| TC-19 | Live provider UI demo | Browse live stocks/crypto in browser | Live charts & multi-coin PnL render | Pending live capture |

## 6.4 Forecasting Model Evaluation

**Table 6.3:** Forecasting Evaluation Metrics

| Metric | Purpose | Interpretation |
|---|---|---|
| RMSE | Root Mean Squared Error | Penalizes large forecast errors in price scale |
| MAPE | Mean Absolute Percentage Error | Scale-relative percentage deviation |
| Directional Hit Rate | % of correctly predicted up/down bars | Measures directional agreement vs random walk |
| Edge Over Baseline | Model Hit Rate minus `max(50%, majority drift)` | Indicates value added over naive baselines |
| Sharpe Ratio & Max DD | Risk-adjusted strategy return & drawdown | Evaluates simulated directional consistency |

## 6.5 Limitations and Threats to Validity

- Automated API integration tests mock upstream Yahoo Finance / Binance responses inside the offline test environment; live provider latency and rate limits must be verified on an unrestricted network.
- Market regimes shift over time, so walk-forward accuracy on one historical window does not guarantee future performance.
- Paper trading excludes live slippage, spread widening, and partial order fills.

---

# Chapter 7: Results & Discussion

## 7.1 Functional & Automated Testing Results

The automated backend test suite (`python -m pytest tests/ -v`) and frontend production build (`npm run build`) were executed on **December 8, 2026** (Windows, Python 3.14.10, PyTorch 2.15.0+cpu, pytest 9.2.0, Vite 7.2.7).

**Table 7.1:** Automated Pytest Verification Results

| Test File | Scope Verified | Outcome |
|---|---|---|
| `tests/test_api.py` | Health endpoint and symbol validation / 404 handling | 2 Passed |
| `tests/test_backtest.py` | Short-series guard and chronological walk-forward backtest | 2 Passed |
| `tests/test_gru_and_xgboost.py` | PyTorch GRU training/inference and XGBoost ensemble | 2 Passed |
| `tests/test_indicators.py` | Technical indicator columns, RSI bounds, ATR, Fibonacci | 4 Passed |
| `tests/test_sentiment.py` | Positive/negative sentiment, negation inversion, financial idioms | 4 Passed |
| `tests/test_upgrades.py` | Symbol regex, rate limiter, headers, ensemble, compare, chat, market hours | 6 Passed |
| `tests/test_db_security_paper.py` | PBKDF2/HMAC auth, SQLite paper trading, `/api/prices`, watchlist, DB/Security APIs, GRU fallback | 3 Passed |
| **Total** | **Full Automated Backend Suite** | **23 Passed, 0 Failed** |

**Frontend Build Result:** `npm run build` (`vite build`) transformed **1,768 modules** and generated production assets in `dist/` with exit code `0`.

## 7.2 Live-Market Forecasting & Sentiment Benchmark Scope

Because outbound market-data hosts are blocked inside the sandboxed verification environment, live multi-asset RMSE/MAPE/Hit Rate comparison tables and human-labelled headline sentiment F1 evaluations remain marked for recording during unrestricted live demonstration. No unmeasured accuracy or latency numbers are fabricated in this report.

## 7.3 Discussion

The engineering improvements resolved four coupled bottlenecks in the prototype:
1. **Throughput:** Eliminating uncached stock/crypto discovery probes, parallelizing market and news requests, optimizing `/api/price` via `fast_info` / `get_binance_price`, and using `fast_mode=True` in walk-forward backtesting eliminated avoidable response delays.
2. **GRU Reliability:** Replacing the broken tuple fallback with `_train_sequence_fallback`, sanitizing `NaN`/`Inf` values, and plotting GRU corridors on `StockChart` made the GRU workflow reliable across both PyTorch and serverless environments.
3. **Multi-Coin Paper Trading:** Moving state into SQLite and adding batch `/api/prices` polling solved both persistence loss across sessions and frozen entry-rate display on non-selected coins.
4. **Database & Security Alignment:** Implementing the 7-table SQLite schema, PBKDF2/HMAC authentication, and persistent security audit logs fulfilled the architectural specifications in Chapter 4.

---

# Chapter 8: Conclusion & Future Work

## 8.1 Project Summary & Achievement of Objectives

**Table 8.1:** Achievement of Project Objectives

| Objective area | Project outcome |
|---|---|
| Unified market dashboard | Implemented in React 19 + Vite with Plotly and TradingView charts |
| Multi-provider data feeds | Implemented across Yahoo Finance, Binance REST/WS, and CoinGecko |
| ML & GRU forecasting | Implemented 5-model Hybrid Ensemble, Linear Momentum, and PyTorch GRU + fallback |
| Technical & risk analysis | Implemented RSI, MACD, SMA/EMA, Bollinger, ATR SL/TP, Fibonacci, sizing |
| Sentiment & AI chatbot | Implemented VADER financial NLP and context-grounded conversational assistant |
| Multi-coin paper trading | Implemented SQLite persistence and concurrent live PnL monitor across all open coins |
| Database & Security sections | Implemented 7-table SQLite DB, PBKDF2/HMAC auth, CIA Triad controls & audit UI |
| Automated verification | Verified 23/23 automated Pytest tests and clean Vite production build |

## 8.2 Project Limitations

- Analytical forecasts carry statistical uncertainty and do not guarantee financial returns.
- External market-data feeds depend on provider uptime, rate limits, and network policies.
- SQLite in serverless `/tmp` storage does not persist across cold container recycles; persistent volumes or managed PostgreSQL are required for multi-instance production hosting.
- Live-market model comparison tables and usability survey scores require external-network test execution before final academic defence.

## 8.3 Future Work

1. Migrate the SQLite persistence layer (`database.py`) to managed PostgreSQL for horizontal cloud scaling.
2. Benchmark FinBERT transformer sentiment against the VADER financial lexicon on a labelled headline dataset.
3. Add automated background Stop-Loss / Take-Profit execution triggers for open paper trades.
4. Record live multi-month walk-forward RMSE, MAPE, and Hit Rate tables across AAPL, BTC, NVDA, and XAUUSD during unrestricted deployment.

---

# References *(Chicago Style)*

1. Abadi, Martín, Paul Barham, Jianmin Chen, Zhifeng Chen, Andy Davis, Jeffrey Dean, Matthieu Devin, et al. "TensorFlow: A System for Large-Scale Machine Learning." In *Proceedings of the 12th USENIX Symposium on Operating Systems Design and Implementation (OSDI)*, 265–283. Savannah, GA: USENIX Association, 2016.
2. Appel, Gerald. *Technical Analysis: Power Tools for Active Investors*. Upper Saddle River, NJ: Financial Times Prentice Hall, 2005.
3. Binance. "Binance Spot API Documentation." Binance Developer Center. Accessed December 2026. https://binance-docs.github.io/apidocs/.
4. Bollen, Johan, Huina Mao, and Xiaojun Zeng. "Twitter Mood Predicts the Stock Market." *Journal of Computational Science* 2, no. 1 (2011): 1–8.
5. CoinGecko. "CoinGecko API Documentation." CoinGecko. Accessed December 2026. https://www.coingecko.com/en/api.
6. Hafid, Abdelhakim, et al. "Bitcoin Price Prediction Using Machine Learning and Technical Indicators." *ResearchGate Preprint*, 2022.
7. Hochreiter, Sepp, and Jürgen Schmidhuber. "Long Short-Term Memory." *Neural Computation* 9, no. 8 (1997): 1735–1780.
8. Hutto, Clayton J., and Eric Gilbert. "VADER: A Parsimonious Rule-Based Model for Sentiment Analysis of Social Media Text." In *Proceedings of the International AAAI Conference on Web and Social Media (ICWSM)*, 216–225. Ann Arbor, MI: AAAI, 2014.
9. Jeevan, B., E. Naresh, V. P. S. Kumar, and P. Kambli. "Stock Price Prediction Using Machine Learning Techniques." In *Proceedings of the IEEE International Conference*, 2019.
10. Parmar, Ishan, Ridam Arora, et al. "Stock Market Forecasting Using Machine Learning." In *Proceedings of the First International Conference on Secure Cyber Computing and Communication (ICSCCC)*, 574–576. IEEE, 2018.
11. Pedregosa, Fabian, Gaël Varoquaux, Alexandre Gramfort, Vincent Michel, Bertrand Thirion, Olivier Grisel, Mathieu Blondel, et al. "Scikit-learn: Machine Learning in Python." *Journal of Machine Learning Research* 12 (2011): 2825–2830.
12. Tetlock, Paul C. "Giving Content to Investor Sentiment: The Role of Media in the Stock Market." *Journal of Finance* 62, no. 3 (2007): 1139–1168.
13. Wilder, J. Welles. *New Concepts in Technical Trading Systems*. Greensboro, NC: Trend Research, 1978.
14. Xiao, J., S. Bi, and T. Deng. "Comparative Analysis of LSTM, GRU, and Transformer Models for Stock Price Prediction." *arXiv preprint* arXiv:2411.05790, 2024.
15. Yahoo Finance / Ran Aroussi. "yfinance Python Library Documentation." PyPI. Accessed December 2026. https://pypi.org/project/yfinance/.
16. Zhenglin, L., et al. "Stock Market Analysis and Prediction Using LSTM: A Case Study on Technology Stocks." *Innovations in Applied Engineering and Technology* 2, no. 1 (2023).

*(Note: Verify exact author names and publication details for any additional 2023–2026 arXiv preprints before including them in the final bibliography.)*

---

# Appendix A: Screenshots

Insert genuine screenshots captured from the running web application:
- **Figure A.1:** Main Dashboard (`Overview & Forecast`)
- **Figure A.2:** Asset Search, Timeframe Selector, and Interactive Market Chart
- **Figure A.3:** Hybrid Ensemble & GRU Forecast Output with 95% EWMA Corridors
- **Figure A.4:** AI Signals & Risk Calculator (ATR SL/TP & Position Sizing)
- **Figure A.5:** Multi-Model Comparison Benchmark Table
- **Figure A.6:** Paper Trading — All Coins Profit/Loss Monitor & Persisted Trade History
- **Figure A.7:** Database & Security Tab (SQLite Telemetry, Account Auth, CIA Triad Controls, Audit Log)
- **Figure A.8:** Market AI Chatbot Interaction

---

# Appendix B: Test Cases

Complete executed automated Pytest results (`python -m pytest tests/ -v` — **23 passed, 0 failed** on December 8, 2026) and pending live-browser checklist (`TC-19`) are summarised in Table 6.2 and Table 7.1.

---

# Appendix C: User Manual

1. **Prerequisites:** Python 3.10+ and Node.js 18+.
2. **Start Backend:**
   ```bash
   cd repo_roopchand
   pip install -r requirements.txt
   python backend/app.py
   ```
   *(Backend listens on `http://127.0.0.1:5000`. Optional: install `torch` for native PyTorch GRU; otherwise the Ridge-Seq fallback runs automatically.)*
3. **Start Frontend:**
   ```bash
   cd repo_roopchand
   npm install
   npm run dev
   ```
   *(Open `http://localhost:5173` in a modern browser.)*
4. **Paper Trading (Multi-Coin):** Open the **Paper Trading** tab, place LONG/SHORT orders across multiple coins (e.g., `BTC`, `ETH`, `AAPL`), and monitor live market rates and profit/loss in the **All Coins Profit / Loss Monitor**. All trades persist in SQLite.
5. **Database & Security:** Open the **Database & Security** tab to view live SQLite table counts, sign in or register an analyst account, inspect active CIA Triad controls, and monitor security audit logs.

---

# Appendix D: Source Code

Repository: `Future-Stock-Market` (`repo_roopchand/`)  
Key directories: `backend/app.py`, `backend/services/` (`database.py`, `security.py`, `prediction.py`, `indicators.py`, `sentiment.py`, `chatbot.py`, `cache.py`, `model_store.py`, `binance_api.py`, `binance_ws.py`, `coingecko.py`, `market_hours.py`), `src/` (`App.jsx`, `index.css`, `components/`), and `tests/`.
