# Dipex — OCR-Based Financial Awareness Platform

Scan any UPI payment screenshot (PhonePe, GPay, Paytm) and automatically extract
the amount, merchant, UPI ID, and date using Tesseract OCR + OpenCV.
A trained ML classifier then auto-categorises the expense into one of 7 categories.

## Tech Stack

| Layer       | Technology                              |
|-------------|-----------------------------------------|
| Backend     | Python 3.11 + FastAPI (async)           |
| OCR         | Tesseract 5 + OpenCV (preprocessing)   |
| ML          | Scikit-learn RandomForestClassifier     |
| Database    | PostgreSQL (via asyncpg + SQLAlchemy)   |
| Auth        | JWT (python-jose + bcrypt)              |
| Mobile      | React Native + Expo (separate folder)   |

---

## Project Structure

```
dipex/
├── app/
│   ├── __init__.py
│   ├── main.py            ← FastAPI app entry point
│   ├── database.py        ← Async SQLAlchemy engine + session
│   ├── models.py          ← ORM table definitions
│   ├── schemas.py         ← Pydantic request/response models
│   ├── auth.py            ← JWT + bcrypt helpers
│   ├── deps.py            ← get_current_user dependency
│   ├── ocr/
│   │   ├── __init__.py
│   │   └── pipeline.py    ← preprocess → extract_text → parse_fields
│   ├── ml/
│   │   ├── __init__.py
│   │   ├── classifier.py  ← train + predict (RandomForest)
│   │   └── model.joblib   ← auto-generated on first run
│   └── routers/
│       ├── __init__.py
│       ├── auth.py        ← POST /auth/register, /auth/login
│       ├── upload.py      ← POST /upload, GET /result/{job_id}
│       ├── transactions.py← GET/PUT/DELETE /transactions
│       ├── dashboard.py   ← GET /dashboard/summary
│       └── budgets.py     ← POST /budgets, GET /budgets/alerts
├── requirements.txt
├── .env                   ← your local config (never commit this)
├── .env.example           ← safe template to share
├── Dockerfile
└── docker-compose.yml
```

---

## Option A — Run with Docker (Recommended, zero setup)

### Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed and running

### Steps

```bash
# 1. Open this folder in VS Code terminal (Ctrl+` to open terminal)
cd dipex

# 2. Start everything (PostgreSQL + API server)
docker-compose up --build

# 3. Visit the interactive API docs
# Open your browser: http://localhost:8000/docs
```

That's it. Docker handles PostgreSQL, Tesseract, Python, and ML model training automatically.

To stop: press `Ctrl+C` in the terminal, then run `docker-compose down`.

---

## Option B — Run Locally in VS Code (without Docker)

### Step 1 — Install Tesseract on your machine

**Windows:**
1. Download installer from https://github.com/UB-Mannheim/tesseract/wiki
2. Run the installer (keep default path: `C:\Program Files\Tesseract-OCR`)
3. Add to PATH: Search "Environment Variables" → System Variables → Path → Add `C:\Program Files\Tesseract-OCR`
4. Restart VS Code after adding to PATH

**Mac:**
```bash
brew install tesseract
```

**Ubuntu/Debian:**
```bash
sudo apt update && sudo apt install -y tesseract-ocr tesseract-ocr-eng
```

Verify installation:
```bash
tesseract --version
```

### Step 2 — Install PostgreSQL

**Windows:** Download from https://www.postgresql.org/download/windows/
**Mac:** `brew install postgresql@16 && brew services start postgresql@16`
**Ubuntu:** `sudo apt install postgresql && sudo service postgresql start`

Create the database:
```bash
psql -U postgres
```
```sql
CREATE USER dipex WITH PASSWORD 'dipex123';
CREATE DATABASE dipex_db OWNER dipex;
\q
```

### Step 3 — Set up Python environment in VS Code

```bash
# In VS Code terminal (Ctrl+`)

# Create virtual environment
python -m venv venv

# Activate it
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

# Install all dependencies
pip install -r requirements.txt
```

VS Code will detect the venv and ask "Do you want to use this environment?" — click Yes.

### Step 4 — Configure environment

The `.env` file is already included with default values. If your PostgreSQL
credentials are different, edit `.env`:

```env
DATABASE_URL=postgresql+asyncpg://dipex:dipex123@localhost:5432/dipex_db
SECRET_KEY=supersecretkey_change_in_production_please
ACCESS_TOKEN_EXPIRE_MINUTES=60
```

### Step 5 — Train the ML model

```bash
python -m app.ml.classifier
```

You will see output like:
```
Generating training data...
Model saved to app/ml/model.joblib
Testing predictions:
  Zomato ₹450 → Food (87% confidence)
  Uber ₹200 → Transport (91% confidence)
  Amazon ₹1500 → Shopping (84% confidence)
```

### Step 6 — Run the API server

```bash
uvicorn app.main:app --reload
```

You should see:
```
INFO:     Uvicorn running on http://127.0.0.1:8000
INFO:     Application startup complete.
```

### Step 7 — Open API docs in browser

```
http://localhost:8000/docs
```

---

## Testing the API

### Using the built-in Swagger UI (easiest)

1. Open `http://localhost:8000/docs`
2. Click `POST /auth/register` → Try it out → fill in email/name/password → Execute
3. Copy the `access_token` from the response
4. Click the green "Authorize" button at the top → paste the token → Authorize
5. Now test any other endpoint

### Using curl

```bash
# Register
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","name":"Test User","password":"pass123"}'

# Login (copy the access_token from response)
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"pass123"}'

# Upload a UPI screenshot
curl -X POST http://localhost:8000/upload \
  -H "Authorization: Bearer YOUR_TOKEN_HERE" \
  -F "file=@/path/to/screenshot.jpg"

# Check job result (use job_id from upload response)
curl http://localhost:8000/result/JOB_ID_HERE \
  -H "Authorization: Bearer YOUR_TOKEN_HERE"

# Get dashboard summary
curl http://localhost:8000/dashboard/summary \
  -H "Authorization: Bearer YOUR_TOKEN_HERE"

# List all transactions
curl http://localhost:8000/transactions \
  -H "Authorization: Bearer YOUR_TOKEN_HERE"
```

---

## API Endpoints Reference

| Method | Endpoint                  | Auth | Description                        |
|--------|---------------------------|------|------------------------------------|
| POST   | /auth/register            | No   | Create account, returns JWT        |
| POST   | /auth/login               | No   | Login, returns JWT                 |
| POST   | /upload                   | Yes  | Upload UPI screenshot              |
| GET    | /result/{job_id}          | Yes  | Poll OCR job result                |
| GET    | /transactions             | Yes  | List transactions (paginated)      |
| PUT    | /transactions/{id}        | Yes  | Correct a transaction category     |
| DELETE | /transactions/{id}        | Yes  | Delete a transaction               |
| GET    | /dashboard/summary        | Yes  | Spending summary + category totals |
| POST   | /budgets                  | Yes  | Set monthly category budget        |
| GET    | /budgets/alerts           | Yes  | Categories > 80% of budget        |
| GET    | /health                   | No   | Health check                       |

---

## ML Categories

The classifier predicts one of these 7 categories:

| Category      | Example merchants                        |
|---------------|------------------------------------------|
| Food          | Zomato, Swiggy, McDonald's, Starbucks    |
| Transport     | Ola, Uber, Metro Rail, IRCTC             |
| Shopping      | Amazon, Flipkart, Myntra, DMart          |
| Bills         | Jio, Airtel, Electricity, LPG            |
| Entertainment | Netflix, BookMyShow, Spotify, PVR        |
| Health        | Apollo Pharmacy, 1mg, Gym, Hospital      |
| Other         | ATM, Donation, Salon, Miscellaneous      |

---

## Troubleshooting

**`TesseractNotFoundError`**
Tesseract is not in your PATH. Follow Step 1 above and restart VS Code.

**`connection refused` on port 5432**
PostgreSQL is not running. Start it: `brew services start postgresql` (Mac)
or `sudo service postgresql start` (Linux).

**`ModuleNotFoundError`**
Your venv is not activated. Run `venv\Scripts\activate` (Windows) or
`source venv/bin/activate` (Mac/Linux).

**Low OCR accuracy on your screenshots**
Make sure the screenshot is clear and not blurry. The pipeline handles
dark mode, slight skew, and noise automatically.
