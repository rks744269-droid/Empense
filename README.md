# ExpenseIQ

ExpenseIQ is a Flask + SQLite expense tracker with CSV import and spending analytics.

## Run locally (Windows)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000.

## Deploy to Vercel

1. Upload this project folder to a GitHub repository (keep `app.py`, `api/`, `templates/`, `static/`, `requirements.txt`, and `vercel.json` at the repository root).
2. In Vercel, choose **Add New → Project**, import that GitHub repository, and deploy with the detected Python runtime.
3. No build command is required for this Flask function.

## Important database limitation

The included Vercel setup stores SQLite data in `/tmp/expenses.db`. Vercel serverless storage is temporary and may be reset between deployments or function instances. This is for a demo only; records are not guaranteed to persist. For a real multi-user or portfolio production deployment, connect a managed database such as Neon Postgres and move the SQL queries to it. Do not store bank credentials or sensitive transaction data in this demo.

## API endpoints

- `GET /api/health`
- `GET /api/expenses`
- `POST /api/expenses`
- `POST /api/expenses/import` (CSV)
- `GET /api/statistics`

CSV import requires columns: `title`, `amount`, `category`, `expense_date`.
