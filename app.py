import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from sqlalchemy import create_engine, text

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env.local")
load_dotenv(BASE_DIR / ".env")

DATABASE_URL = os.getenv("DATABASE_URL")
if DATABASE_URL:
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
    elif DATABASE_URL.startswith("postgresql://"):
        DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_recycle=300,
    )
    IS_POSTGRES = True
else:
    if os.getenv("VERCEL"):
        raise RuntimeError("DATABASE_URL is required on Vercel.")
    DATA_DIR = BASE_DIR / "data"
    DATA_DIR.mkdir(exist_ok=True)
    engine = create_engine(
        f"sqlite:///{DATA_DIR / 'expenses.db'}",
        connect_args={"check_same_thread": False},
    )
    IS_POSTGRES = False

app = Flask(__name__)


def initialize_database():
    if IS_POSTGRES:
        query = """
            CREATE TABLE IF NOT EXISTS expenses (
                id BIGSERIAL PRIMARY KEY,
                title TEXT NOT NULL,
                amount DOUBLE PRECISION NOT NULL CHECK (amount > 0),
                category TEXT NOT NULL,
                expense_date TEXT NOT NULL,
                notes TEXT DEFAULT ''
            )
        """
    else:
        query = """
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                amount REAL NOT NULL CHECK (amount > 0),
                category TEXT NOT NULL,
                expense_date TEXT NOT NULL,
                notes TEXT DEFAULT ''
            )
        """
    with engine.begin() as connection:
        connection.execute(text(query))


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/health")
def health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return jsonify({"status": "ok", "database": "connected"})
    except Exception:
        app.logger.exception("Health check failed")
        return jsonify({"status": "error", "database": "unavailable"}), 503


@app.route("/api/expenses", methods=["GET"])
def get_expenses():
    with engine.connect() as connection:
        rows = connection.execute(text("""
            SELECT id, title, amount, category, expense_date, notes
            FROM expenses
            ORDER BY expense_date DESC, id DESC
        """)).mappings().all()
    return jsonify([dict(row) for row in rows])


@app.route("/api/expenses", methods=["POST"])
def add_expense():
    payload = request.get_json(silent=True) or {}
    required = ["title", "amount", "category", "expense_date"]
    missing = [field for field in required if not str(payload.get(field, "")).strip()]
    if missing:
        return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400

    try:
        amount = float(payload["amount"])
    except (TypeError, ValueError):
        return jsonify({"error": "Amount must be a valid number"}), 400

    if not pd.notna(amount) or amount <= 0:
        return jsonify({"error": "Amount must be greater than zero"}), 400

    values = {
        "title": str(payload["title"]).strip(),
        "amount": amount,
        "category": str(payload["category"]).strip(),
        "expense_date": str(payload["expense_date"]).strip(),
        "notes": str(payload.get("notes", "")).strip(),
    }

    with engine.begin() as connection:
        if IS_POSTGRES:
            expense_id = connection.execute(text("""
                INSERT INTO expenses (title, amount, category, expense_date, notes)
                VALUES (:title, :amount, :category, :expense_date, :notes)
                RETURNING id
            """), values).scalar_one()
        else:
            result = connection.execute(text("""
                INSERT INTO expenses (title, amount, category, expense_date, notes)
                VALUES (:title, :amount, :category, :expense_date, :notes)
            """), values)
            expense_id = result.lastrowid

    return jsonify({"message": "Expense added", "id": expense_id}), 201


@app.route("/api/expenses/<int:expense_id>", methods=["DELETE"])
def delete_expense(expense_id):
    with engine.begin() as connection:
        result = connection.execute(
            text("DELETE FROM expenses WHERE id = :id"),
            {"id": expense_id},
        )
    if result.rowcount == 0:
        return jsonify({"error": "Expense not found"}), 404
    return jsonify({"message": "Expense deleted"})


@app.route("/api/expenses/import", methods=["POST"])
def import_expenses():
    uploaded_file = request.files.get("file")
    if not uploaded_file or not uploaded_file.filename:
        return jsonify({"error": "Choose a CSV file to import"}), 400
    if not uploaded_file.filename.lower().endswith(".csv"):
        return jsonify({"error": "Please upload a .csv file"}), 400

    try:
        df = pd.read_csv(uploaded_file)
    except Exception:
        return jsonify({"error": "Could not read this CSV file"}), 400

    df.columns = [str(column).strip().lower() for column in df.columns]
    required = ["title", "amount", "category", "expense_date"]
    if not set(required).issubset(df.columns):
        return jsonify({
            "error": "CSV must include: title, amount, category, expense_date"
        }), 400

    df = df[required].copy()
    df["title"] = df["title"].astype("string").str.strip()
    df["category"] = df["category"].astype("string").str.strip()
    df["expense_date"] = pd.to_datetime(
        df["expense_date"], errors="coerce"
    ).dt.strftime("%Y-%m-%d")
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    df = df.dropna(subset=required)
    df = df[
        (df["title"] != "")
        & (df["category"] != "")
        & (df["amount"] > 0)
    ]

    if df.empty:
        return jsonify({"error": "No valid expense rows were found"}), 400

    records = df.to_dict(orient="records")
    with engine.begin() as connection:
        connection.execute(text("""
            INSERT INTO expenses (title, amount, category, expense_date)
            VALUES (:title, :amount, :category, :expense_date)
        """), records)

    return jsonify({
        "message": f"Imported {len(records)} expense(s)",
        "imported": len(records),
    }), 201


@app.route("/api/statistics")
def statistics():
    with engine.connect() as connection:
        totals = connection.execute(text("""
            SELECT
                COUNT(*) AS total_expenses,
                COALESCE(SUM(amount), 0) AS total_spent,
                COALESCE(AVG(amount), 0) AS average_expense
            FROM expenses
        """)).mappings().one()

        categories = connection.execute(text("""
            SELECT category, SUM(amount) AS total
            FROM expenses
            GROUP BY category
            ORDER BY total DESC
        """)).mappings().all()

    return jsonify({
        "total_expenses": totals["total_expenses"],
        "total_spent": round(float(totals["total_spent"]), 2),
        "average_expense": round(float(totals["average_expense"]), 2),
        "by_category": [dict(row) for row in categories],
    })


initialize_database()

if __name__ == "__main__":
    app.run(debug=True)
