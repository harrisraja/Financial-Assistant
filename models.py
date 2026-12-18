
from datetime import date

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import CheckConstraint, UniqueConstraint

db = SQLAlchemy()


class Transaction(db.Model):
    __tablename__ = "transactions"

    id = db.Column(db.Integer, primary_key=True)
    amount = db.Column(db.Float, nullable=False)
    transaction_type = db.Column(db.String(10), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    transaction_date = db.Column(db.Date, nullable=False, default=date.today)

    __table_args__ = (
        CheckConstraint(
            "amount > 0",
            name="ck_transaction_amount_positive"
        ),
        CheckConstraint(
            "transaction_type IN ('income', 'expense')",
            name="ck_transaction_type_valid"
        ),
    )


class Budget(db.Model):
    __tablename__ = "budgets"

    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(50), nullable=False)
    monthly_limit = db.Column(db.Float, nullable=False)
    month = db.Column(db.String(7), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "monthly_limit > 0",
            name="ck_budget_limit_positive"
        ),
        UniqueConstraint(
            "category",
            "month",
            name="uq_budget_category_month"
        ),
    )
