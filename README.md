# SmartSpend - Personal Finance Assistant

This is a personal finance web app I made using Flask and SQLite. You can record your income and expenses, set monthly budgets for each category and see everything on a dashboard with charts. There is also an AI part (using Groq) that explains your spending and answers questions about your money.

I made this project to learn how to build a full Flask app and connect it with an AI model.

<br>

## Try it

Live demo: https://financial-assistant-production-6209f217.up.railway.app/

<br>

## Screenshot

<img width="2528" height="1119" alt="image" src="https://github.com/user-attachments/assets/abc60dd5-4ab7-4cac-8e7d-55cec16bb26e" />


<br>

## What it can do

- Add, edit and delete income and expense transactions
- Filter transactions by type, category and date, and export them to a CSV file
- Set a monthly budget for each category and copy budgets from the previous month
- See which budgets are normal, near the limit (80%) or exceeded
- Dashboard with total income, expenses, balance and charts (income vs expense, spending by category, 6 month trend, budget vs actual)
- AI Insights page that gives a spending analysis, budget analysis, 3 saving suggestions and a monthly summary
- Chatbot where you can ask things like "Where did I spend the most this month?"
- All amounts are in Indian Rupees

All the numbers (totals, balance, budget percentages) are calculated by my Python code. The AI only explains the numbers it is given, so it can't make up figures.

## Tech used

- Python (Flask, Flask-SQLAlchemy)
- SQLite
- Groq API (AI model)
- HTML, CSS, JavaScript, Bootstrap 5
- Chart.js for the charts

## How to run it

You need Python installed and a free API key from [Groq](https://console.groq.com).

```
git clone https://github.com/harrisraja/Financial-Assistant.git
cd Financial-Assistant
pip install -r requirements.txt
```

Create a file named `.env` in the project folder and add:

```
GROQ_API_KEY=your_groq_key
```

Then run:

```
python app.py
```

Open http://127.0.0.1:5000 in your browser.

Some sample transactions and budgets are added automatically the first time you run it, so the dashboard is not empty. The database is created in the `instance` folder.

Optional settings in `.env`: `GROQ_MODEL` to use a different model and `SECRET_KEY` for the Flask secret key.

Do not upload your `.env` file to GitHub. It is in `.gitignore` so git skips it.

## Folder structure

```
app.py            - routes and calculations
models.py         - database tables (transactions, budgets)
ai_service.py     - all the Groq AI code
templates/        - html pages (base.html is the common layout)
static/css        - styles
static/js         - charts.js and chatbot.js
instance/         - SQLite database (created automatically)
```

## Things I want to add later

- Login so more than one person can use it
- Recurring transactions like rent and subscriptions
- Choose a different currency
- Download a monthly report as PDF

## Made by

Harris Raja - [GitHub](https://github.com/harrisraja)
