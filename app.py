import csv
import io
import math
import os
import re
from datetime import date, datetime

from dotenv import load_dotenv
from flask import Flask, Response, flash, jsonify, redirect, render_template, request, url_for

from sqlalchemy import func

from ai_service import AIServiceError, chatbot_response, generate_insights


from models import Budget, Transaction, db

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR,".env"))

app = Flask(__name__)

# --- RAILWAY VOLUME FIX ---
# Use Railway Volume if available, otherwise fallback to local 'instance' folder
DATA_DIR = os.getenv("RAILWAY_VOLUME_MOUNT_PATH") or os.path.join(BASE_DIR, "instance")
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "smartspend.db")

app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-key")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + DB_PATH
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

INCOME_CATEGORIES = ["Salary", "Allowance", "Freelancing", "Other Income"]
EXPENSE_CATEGORIES = [
    "Food", "Shopping","Travel","Education",
    "Entertainment","Healthcare", "Bills","Other",]

ALL_CATEGORIES = INCOME_CATEGORIES + EXPENSE_CATEGORIES
MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
MAX_AMOUNT = 1_000_000_000

@app.template_filter("inr")
def inr(value):
    """format a number as rupees, e.g. 3500 ->   Rs.3,500.00"""
    return "Rs{:,.2f}" .format(value or 0)

@app.context_processor
def inject_globals():
    """ Variables available in every template."""
    return{
        "income_categories": INCOME_CATEGORIES,
        "expense_categories": EXPENSE_CATEGORIES,
    }
def current_month():
    return date.today().strftime("%Y-%m")

def month_range(month):
    """ Return ( first day of month, first day of next month)."""
    year, mon = map(int, month.split("-"))
    start =date(year, mon, 1)
    end = date(year + 1, 1, 1) if mon ==12 else date(year, mon + 1,1)
    return start, end

def shift_month(month, delta):
    """ shift_month('2026-01', -1)   -> '2025-12'"""
    year, mon =map(int, month.split("-"))
    index = year * 12 + (mon - 1)   + delta
    return "{:04d}-{:02}" .format(index // 12, index % 12 +1)

def get_month_arg():
    month = request.values.get("month", "").strip()
    return month if MONTH_PATTERN.match(month) else current_month()

def parse_date(text):
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None

def sum_amount(tx_type, start=None, end=None):
    query = db.session.query(func.coalesce(func.sum(Transaction.amount), 0))
    query = query.filter(Transaction.transaction_type ==tx_type)
    if start:
        query = query.filter(Transaction.transaction_date >= start)
    if end:
        query = query.filter(Transaction.transaction_date < end)
    return round(float(query.scalar() or 0), 2)          



def expense_by_category(start, end):
    rows = (
        db.session.query(
            Transaction.category,
            db.func.sum(Transaction.amount)
        )
        .filter(
            Transaction.transaction_type == "expense",
            Transaction.transaction_date >= start,
            Transaction.transaction_date < end
        )
        .group_by(Transaction.category)
        .all()
    )

    return {
        category: float(amount or 0)
        for category, amount in rows
    }




def budget_status(month):
    start, end = month_range(month)

    budgets = Budget.query.filter_by(month=month).all()

    spent_map = expense_by_category(start, end)

    results = []

    for budget in budgets:
        spent = spent_map.get(budget.category, 0)
        limit = budget.monthly_limit

        results.append({
            "id": budget.id,
            "category": budget.category,
            "limit": float(limit),
            "spent": float(spent),
            "remaining": float(limit - spent),
            "percent": round(spent / limit * 100, 1) if limit else 0,
            "status": (
                "exceeded" if spent > limit
                else "warning" if spent >= limit * 0.8
                else "normal"
            )
        })

    return results


def recent_transactions(limit=5):
    return(
    Transaction.query
    .order_by(Transaction.transaction_date.desc(), Transaction.id.desc())
    .limit(limit)
    .all()
)  

def build_finance_summary():
    """The summary sent to Groq. Every figure here is calculated by Python."""
    month = current_month()
    start, end = month_range(month)
    last_month = shift_month(month, -1)
    last_start, last_end = month_range(last_month)

    total_income = sum_amount("income")
    total_expense = sum_amount("expense")
    month_income = sum_amount("income", start, end)
    month_expense = sum_amount("expense", start, end)
    last_expense = sum_amount("expense", last_start, last_end)
    categories = expense_by_category(start, end)

    highest = None
    if categories:
        name = max(categories, key=categories.get)
        highest = {"category": name, "amount": categories[name]}

    change = round(month_expense - last_expense, 2)
    change_percent = round(change / last_expense * 100, 1) if last_expense else None
    budgets = budget_status(month)

    return {
        "currency": "INR (Rs)",
        "current_month": month,
        "transaction_count": Transaction.query.count(),
        "all_time": {
            "total_income": total_income,
            "total_expenses": total_expense,
            "available_balance": round(total_income - total_expense, 2),
        },
        "this_month": {
            "income": month_income,
            "expenses": month_expense,
            "net_savings": round(month_income - month_expense, 2),
            "expenses_by_category": categories,
            "highest_spending_category": highest,
        },
        "last_month": {
            "month": last_month,
            "income": sum_amount("income", last_start, last_end),
            "expenses": last_expense,
            "expenses_by_category": expense_by_category(last_start, last_end),
        },
        "expense_change_vs_last_month": {"amount": change, "percent": change_percent},
        "total_budget_this_month": round(sum(b["limit"] for b in budgets), 2),
        "budgets_this_month": [
            {
                "category": b["category"],
                "monthly_limit": b["limit"],
                "spent": b["spent"],
                "remaining": b["remaining"],
                "percent_used": b["percent"],
                "status": b["status"],
            }
            for b in budgets
        ],
        "recent_transactions": [
            {
                "date": t.transaction_date.isoformat(),
                "type": t.transaction_type,
                "category": t.category,
                "amount": t.amount,
                "description": (t.description or "")[:80],
            }
            for t in recent_transactions(5)
        ],
    }  
def parse_amount(text):
    """ Return a valid positive amount or None"""
    try:
        amount = round(float(text),2)
    except(ValueError,TypeError):
        return None
    if not math.isfinite(amount) or amount <= 0 or amount >MAX_AMOUNT:
        return None
    return amount   

def validate_transaction_form(form):
    """Return (cleaned_data, list_of_error_messages)."""
    errors = []
    tx_type = form.get("transaction_type", "").strip().lower()
    category = form.get("category", "").strip()
    description = form.get("description", "").strip()

    if tx_type not in ("income", "expense"):
        errors.append("Please choose Income or Expense.")
    else:
        valid = INCOME_CATEGORIES if tx_type == "income" else EXPENSE_CATEGORIES
        if category not in valid:
            errors.append("Please choose a valid category for this transaction type.")

    amount = parse_amount(form.get("amount", "").strip())
    if amount is None:
        errors.append("Amount must be greater than 0.")

    tx_date = parse_date(form.get("transaction_date", "").strip())
    if tx_date is None:
        errors.append("Please enter a valid date.")

    if len(description) > 200:
        errors.append("Description must be 200 characters or fewer.")

    cleaned = {
        "amount": amount,
        "transaction_type": tx_type,
        "category": category,
        "description": description,
        "transaction_date": tx_date,
    }
    return cleaned, errors


def apply_filters(query, args):
    """ Apply the transaction filters (used by the list page and CSV export)."""
    tx_type = args.get("type", "")
    category = args.get("category", "")
    date_from = parse_date(args.get("date_from", ""))
    date_to = parse_date(args.get("date_to",""))

    if tx_type in ("income", "expense"):
        query = query.filter(Transaction.transaction_type == tx_type)
    if category in ALL_CATEGORIES:
        query =query.filter(Transaction.category == category)
    if date_from:
        query = query.filter(Transaction.transaction_date >= date_from)
    if date_to:
        query = query.filter(Transaction.transaction_date <= date_to)
    return query.order_by(Transaction.transaction_date.desc(), Transaction.id.desc())

@app.route("/")
def dashboard():
    month = current_month()
    total_income = sum_amount("income")
    total_expense = sum_amount("expense")
    budgets = budget_status(month)

    return render_template(
        "dashboard.html",
        total_income = total_income,
        total_expense = total_expense,
        balance = round(total_income - total_expense, 2),
        total_budget = round(sum(b["limit"] for b in budgets),2),
        budget_spent = round(sum(b["spent"] for b in budgets),2),
        budgets = budgets,
        recent = recent_transactions(5),
        month =month,)


@app.route("/transactions")
def transactions():
    filters = {
        "type": request.args.get("type", ""),
        "category": request.args.get("category", ""),
        "date_from": request.args.get("date_from", ""),
        "date_to": request.args.get("date_to", ""),
    }

    items = apply_filters(Transaction.query, request.args).all()

    return render_template(
        "transactions.html",
        items=items,
        filters=filters
    )


@app.route("/transactions/add", methods=["GET", "POST"])
def add_transaction():
    form = {
        "transaction_date": date.today().isoformat(),
        "transaction_type": "expense"
    }

    if request.method == "POST":
        cleaned, errors = validate_transaction_form(request.form)

        if errors:
            for message in errors:
                flash(message, "danger")
            form = request.form
        else:
            db.session.add(Transaction(**cleaned))
            db.session.commit()

            flash("Transaction added successfully.", "success")
            return redirect(url_for("transactions"))

    return render_template(
        "add_transaction.html",
        form=form,
        is_edit=False,
        action_url=url_for("add_transaction")
    )


@app.route("/transactions/edit/<int:tx_id>", methods=["GET", "POST"])
def edit_transaction(tx_id):
    tx = db.get_or_404(Transaction, tx_id)

    form = {
        "amount": tx.amount,
        "transaction_type": tx.transaction_type,
        "category": tx.category,
        "transaction_date": tx.transaction_date.isoformat(),
        "description": tx.description or "",
    }

    if request.method == "POST":
        cleaned, errors = validate_transaction_form(request.form)

        if errors:
            for message in errors:
                flash(message, "danger")
            form = request.form
        else:
            for key, value in cleaned.items():
                setattr(tx, key, value)

            db.session.commit()

            flash("Transaction updated successfully.", "success")
            return redirect(url_for("transactions"))

    return render_template(
        "add_transaction.html",
        form=form,
        is_edit=True,
        action_url=url_for("edit_transaction", tx_id=tx.id)
    )


@app.route("/transactions/delete/<int:tx_id>", methods=["POST"])
def delete_transaction(tx_id):
    tx = db.get_or_404(Transaction, tx_id)

    db.session.delete(tx)
    db.session.commit()

    flash("Transaction deleted.", "success")
    return redirect(url_for("transactions"))


@app.route("/export/csv")
def export_csv():
    """Download the filtered transactions as a CSV file."""

    def safe(text):
        text = str(text or "")
        return "'" + text if text[:1] in ("=", "+", "-", "@") else text

    output = io.StringIO()

    writer = csv.writer(output)

    writer.writerow([
        "Date",
        "Type",
        "Category",
        "Amount",
        "Description"
    ])

    for t in apply_filters(Transaction.query, request.args).all():
        writer.writerow([
            t.transaction_date.isoformat(),
            t.transaction_type,
            t.category,
            "{:.2f}".format(t.amount),
            safe(t.description)
        ])

    csv_data = "\ufeff" + output.getvalue()
    output.close()

    return Response(
        csv_data,
        mimetype="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=smartspend_transactions.csv"
        }
    )
  
@app.route("/budgets")
def budgets():
    month = get_month_arg()
    items = budget_status(month)
    total_budget = round(sum(b["limit"] for b in items), 2)
    total_spent = round(sum(b["spent"] for b in items), 2)
    return render_template(
        "budget.html",
        month = month, items=items,
        total_budget = total_budget, total_spent = total_spent,
        total_remaining =round(total_budget - total_spent, 2),
    )   

@app.route("/budgets/save", methods = ["POST"])
def save_budget():
    """Create a budget, or update it if that category already has one this month."""
    month = get_month_arg()
    category = request.form.get("category", "").strip()
    limit = parse_amount(request.form.get("monthly_limit", "").strip())
     
    if category not in EXPENSE_CATEGORIES:
        flash("Please choose a valid expense category.", "danger")
    elif limit is None:
        flash("Budget limit must be a number greater than 0.", "danger")
    else:
        budget = Budget.query.filter_by(category=category, month=month).first()
        if budget:
            budget.monthly_limit = limit
            flash("Budget for {} updated.".format(category), "success")
        else:
            db.session.add(Budget(category=category, monthly_limit=limit, month=month))
            flash("Budget for {} saved.".format(category), "success")
        db.session.commit()
    return redirect(url_for("budgets", month=month))


@app.route("/budgets/delete/<int:budget_id>", methods=["POST"])
def delete_budget(budget_id):
    budget = db.get_or_404(Budget,budget_id)
    month = budget.month
    db.session.delete(budget)
    db.session.commit()
    flash("Budget deleted.","success")
    return redirect(url_for("budgets", month=month))

@app.route("/budgets/copy", methods=["POST"])
def copy_budgets():
    """ copy last month's budgets into the selected month(skips existing ones )"""
    month = get_month_arg()
    copied = 0
    for old in Budget.query.filter_by(month=shift_month(month, -1)).all():
        exists = Budget.query.filter_by(category=old.category, month=month).first()
        if not exists:
            db.session.add(Budget(category=old.category, monthly_limit=old.monthly_limit, month=month))
            copied += 1
    db.session.commit()
    if copied:
        flash("Copied {} budget(s) from last month.".format(copied), "success")
    else:
        flash("Nothing to copy from last month.", "warning")
    return redirect(url_for("budgets", month=month))


@app.route("/chatbot")
def chatbot():
    return render_template("chatbot.html")


@app.route("/api/chart-data")
def api_chart_data():
    month = current_month()
    start,end = month_range(month)
    categories = expense_by_category(start, end)

    trend_labels, trend_values = [], []

    for back in range(5, -1, -1):
        label = shift_month(month, -back)
        m_start, m_end = month_range(label)
        trend_labels.append(label)
        trend_values.append(sum_amount("expense" , m_start, m_end))

    budgets = budget_status(month)
    return jsonify({
        "income_vs_expense":{
            "income": sum_amount("income"),
            "expense": sum_amount("expense")
        },
        "categories":{
            "labels":list(categories.keys()),
            "values":list(categories.values()),
        },
        "trend":{"labels": trend_labels, "values": trend_values},
        "budget_vs_actual":{
            "labels":[b["category"] for b in budgets],
            "budget":[b["limit"] for b in budgets],
            "spent":[b["spent"] for b in budgets],
        },
    })    
@app.route("/api/insights", methods = ["POST"])
def api_insights():
    summary = build_finance_summary()
    if summary["transaction_count"] == 0:
        return jsonify({"ok": False, "error":"Add some transactions first, then try again."}), 400
    try:
       return jsonify({"ok": True, "insights": generate_insights(summary)})
    except AIServiceError as error:
       return jsonify({"ok":False, "error" :str(error)}),502

@app.route("/api/chat", methods = ["POST"])
def api_chat():
    data = request.get_json(silent=True) or {}   
    question = str(data.get("message", "")).strip()
    history = data.get("history",[])

    if not question:
       return jsonify({"ok":False,"error": "Please type a question."}), 400
    if len(question) >500:
       return jsonify({ "ok":False, "error": "Please keep your question under 500 characters."}),400
    if not isinstance(history, list):
       history=[]
    try:
       answer = chatbot_response(question,build_finance_summary(),history)
       return jsonify({"ok" : True, "answer": answer})
    except AIServiceError as error:
       return jsonify({"ok":False, "error": str(error)}),502

@app.route("/insights")

def insights():
    return render_template("insights.html", summary=build_finance_summary())


def seed_sample_data():
    """Add sample data if the database is empty."""
    if Transaction.query.count() or Budget.query.count():
        return

    rows = [
        # (date, type, category, amount, description)
        # Income
        ("2026-12-01", "income", "Salary", 60000, "Monthly salary"),
        ("2026-12-05", "income", "Allowance", 3000, "Family allowance"),
        ("2026-12-10", "income", "Freelancing", 8000, "Freelance project payment"),
        ("2026-11-01", "income", "Salary", 60000, "Monthly salary"),
        ("2026-11-05", "income", "Allowance", 3000, "Family allowance"),
        # December expenses
        ("2026-12-03", "expense", "Bills", 12000, "House rent"),
        ("2026-12-08", "expense", "Bills", 1450, "Electricity bill"),
        ("2026-12-10", "expense", "Bills", 799, "Internet bill"),
        ("2026-12-04", "expense", "Food", 1150, "Groceries"),
        ("2026-12-07", "expense", "Food", 420, "Swiggy order"),
        ("2026-12-12", "expense", "Food", 680, "Lunch with friends"),
        ("2026-12-14", "expense", "Food", 350, "Vegetables & fruits"),
        ("2026-12-05", "expense", "Travel", 300, "Uber ride"),
        ("2026-12-11", "expense", "Travel", 1200, "Petrol"),
        ("2026-12-09", "expense", "Shopping", 2800, "Clothes"),
        ("2026-12-13", "expense", "Entertainment", 649, "Netflix"),
        ("2026-12-15", "expense", "Entertainment", 900, "Movie tickets"),
        ("2026-12-06", "expense", "Healthcare", 750, "Pharmacy"),
        ("2026-12-16", "expense", "Education", 1999, "Online course"),
        ("2026-12-17", "expense", "Other", 500, "Gift"),
        # November expenses
        ("2026-11-03", "expense", "Bills", 12000, "House rent"),
        ("2026-11-08", "expense", "Bills", 1380, "Electricity bill"),
        ("2026-11-06", "expense", "Food", 3200, "Groceries and eating out"),
        ("2026-11-10", "expense", "Travel", 1500, "Petrol and rides"),
        ("2026-11-18", "expense", "Shopping", 3500, "Amazon order"),
        ("2026-11-22", "expense", "Entertainment", 1100, "Weekend outing"),
        ("2026-11-25", "expense", "Healthcare", 1200, "Doctor consultation"),
    ]
    for d, t, c, a, desc in rows:
        db.session.add(Transaction(
            transaction_date=datetime.strptime(d, "%Y-%m-%d").date(),
            transaction_type=t, category=c, amount=a, description=desc))

    budgets = [
        ("Bills", 15000), ("Food", 2000), ("Travel", 3000), ("Shopping", 4000),
        ("Entertainment", 2000), ("Healthcare", 2000), ("Education", 2500),
    ]
    for c, limit in budgets:
        db.session.add(Budget(category=c, monthly_limit=limit, month="2026-12"))

    db.session.commit()

# --- STARTUP FIX ---
# This block runs when Gunicorn imports the app, ensuring tables exist and sample data is loaded
with app.app_context():
    db.create_all()
    seed_sample_data()

if __name__ == "__main__":
    app.run(debug=True)
