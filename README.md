# DealMind — AI Sales Intelligence Agent

DealMind is a full-stack AI Sales Intelligence CRM built with **Python + Flask**, **SQLite**, **Hindsight by Vectorize** (long-term agent memory), **Groq API** (ultra-fast LLM inference), and **Chart.js**.

It demonstrates how an AI sales assistant retains customer conversations over time, isolates memory per customer, recalls historical context (budgets, requirements, pricing objections, commitments) across fresh chat sessions, and generates grounded sales intelligence and follow-up emails.

---

## Architecture Overview

```
HACKATHON/
├── app.py                        # Flask application factory & entry point
├── config.py                     # Environment-based configuration (.env)
├── requirements.txt              # Python dependencies
├── .env.example                  # Required environment variables template
├── scripts/
│   ├── init_db.py                # Standalone SQLite init + sample data CLI
│   └── seed_data.py              # Realistic B2B dataset (includes Rahul – ABC Technologies)
├── backend/
│   ├── db.py                     # SQLite schema & parameterized query helpers
│   ├── auth.py                   # PBKDF2 password hashing & session protection
│   ├── prompts.py                # Grounded LLM prompt templates
│   ├── hindsight_service.py      # Official hindsight-client SDK integration (per-customer banks)
│   ├── groq_service.py           # Official groq SDK integration
│   ├── assistant_service.py      # 9-step AI workflow: Identify -> Recall -> SQLite -> Groq -> Retain
│   └── routes/                   # Modular Flask blueprints (auth, dashboard, customers, deals, assistant, memory, followups, settings)
├── templates/
│   ├── login.html                # Professional split-screen Sign In / Registration page
│   └── index.html                # Main commercial SaaS application shell
├── static/
│   ├── css/style.css             # Navy/White/Light-Blue SaaS UI stylesheet
│   └── js/
│       ├── api.js                # Fetch client, toast notifications, formatters
│       └── app.js                # SPA router, Chart.js dashboards, 5-step Hindsight demo
└── tests/
    ├── test_app.py               # Automated pytest suite
    └── test_live_integrations.py # Live Groq + Hindsight smoke verification script
```

---

## 1. Windows Setup Commands

Open **PowerShell** in the project directory (`c:\Users\sirig\Desktop\HACKATHON`):

```powershell
# 1. Create and activate a Python virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create your .env file from the template
Copy-Item .env.example .env
```

Edit `.env` and fill in your credentials (instructions below).

---

## 2. Groq API Setup

1. Sign in at **[https://console.groq.com/](https://console.groq.com/)**.
2. Go to **API Keys** → **Create API Key**.
3. Copy the key (`gsk_...`) into `.env`:
   ```env
   GROQ_API_KEY=gsk_your_actual_key_here
   GROQ_MODEL=llama-3.3-70b-versatile
   ```

---

## 3. Hindsight by Vectorize Setup

Official docs: **[https://hindsight.vectorize.io/](https://hindsight.vectorize.io/)** | GitHub: **[https://github.com/vectorize-io/hindsight](https://github.com/vectorize-io/hindsight)**

You can connect DealMind to either **Hindsight Cloud** or a **Self-Hosted Docker Hindsight** instance:

### Option A: Hindsight Cloud
```env
HINDSIGHT_BASE_URL=https://api.hindsight.vectorize.io
HINDSIGHT_API_KEY=your_hindsight_api_key_here
```

### Option B: Local Self-Hosted Hindsight (Docker)
Run Hindsight locally (see official docs for your LLM key configuration) on port `8888`, then set:
```env
HINDSIGHT_BASE_URL=http://localhost:8888
HINDSIGHT_API_KEY=
```

> **Per-Customer Memory Isolation:** Every customer created in DealMind receives a unique Hindsight `bank_id` (`dealmind-u<user_id>-c<customer_id>`). All `retain`, `recall`, `reflect`, and `list_memories` calls for that customer are scoped strictly to their isolated bank.

---

## 4. Initialize Database & Launch Application

```powershell
# Initialize SQLite tables and seed sample data (Rahul Sharma – ABC Technologies + 4 other accounts)
.\.venv\Scripts\python.exe scripts\init_db.py

# Launch DealMind
.\.venv\Scripts\python.exe app.py
```

Open your browser to **[http://127.0.0.1:5000](http://127.0.0.1:5000)**.

### Pre-seeded Demo Login
- **Email:** `demo@dealmind.ai`
- **Password:** `DealMind@2026`

*(If you initialized the database before adding `HINDSIGHT_API_KEY` to `.env`, open **Hindsight Memory → Customer Memory Bank Inspector → Sync Pending** to push all sample interactions into Hindsight.)*

---

## 5. Hackathon Demonstration Walkthrough (Rahul – ABC Technologies)

1. Navigate to **Hindsight Memory** in the left sidebar.
2. Select **Rahul Sharma — ABC Technologies** in Step 1.
3. Click each Rahul preset (or type your own) and click **Save via Hindsight Retain**:
   - Interaction 1: `"My budget is ₹50,000. I am interested in the premium plan."`
   - Interaction 2: `"I like the features, but the pricing is too high."`
   - Interaction 3: `"I need a discount and want to discuss next week."`
4. Click **Step 3: Start New Chat Session** (clears chat history to prove zero short-term context cheating).
5. Ask: `"What do you remember about Rahul, and what should I discuss next?"`
6. Click **Step 5: Recall & Generate Response** to inspect the recalled Hindsight memory facts and Groq's contextual recommendation.

---

## 6. Running Tests

### Automated Test Suite (pytest)
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

### Live Integration Verification (when `.env` has real API keys)
```powershell
.\.venv\Scripts\python.exe tests\test_live_integrations.py
```
