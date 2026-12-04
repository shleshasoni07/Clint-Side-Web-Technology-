from flask import Flask, render_template, request, redirect, session, jsonify
from db import get_db_connection

app = Flask(__name__)
app.secret_key = "expense_secret"


# ---------------- HOME ----------------
@app.route('/')
def home():
    return redirect('/login')


# ---------------- REGISTER ----------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute(
            "INSERT INTO users (email, password) VALUES (%s, %s)",
            (email, password)
        )
        db.commit()
        db.close()
        return redirect('/login')

    return render_template('register.html')


# ---------------- LOGIN ----------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)
        cursor.execute(
            "SELECT * FROM users WHERE email=%s AND password=%s",
            (email, password)
        )
        user = cursor.fetchone()
        db.close()

        if user:
            session['user_id'] = user['id']
            return redirect('/dashboard')

    return render_template('login.html')


# ---------------- DASHBOARD ----------------
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect('/login')

    search = request.args.get('search', '')
    filter_type = request.args.get('filter', '')
    sort_amount = request.args.get('sort', '')
    payment_mode = request.args.get('payment', '')

    query = "SELECT * FROM expenses WHERE user_id=%s"
    params = [session['user_id']]

    if search:
        query += " AND (category LIKE %s OR note LIKE %s)"
        params.extend([f"%{search}%", f"%{search}%"])

    if filter_type == 'day':
        query += " AND expense_date = CURDATE()"
    elif filter_type == 'week':
        query += " AND YEARWEEK(expense_date) = YEARWEEK(CURDATE())"
    elif filter_type == 'month':
        query += " AND MONTH(expense_date) = MONTH(CURDATE())"

    if payment_mode in ['cash', 'upi']:
        query += " AND payment_mode=%s"
        params.append(payment_mode)

    if sort_amount == 'low':
        query += " ORDER BY amount ASC"
    elif sort_amount == 'high':
        query += " ORDER BY amount DESC"
    else:
        query += " ORDER BY expense_date DESC"

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # FILTERED EXPENSES (for table)
    cursor.execute(query, tuple(params))
    expenses = cursor.fetchall()

    # FILTERED TOTAL (for "Showing Total")
    filtered_total = sum(float(e['amount']) for e in expenses)

    # ALL-TIME EXPENSE (for top card)
    cursor.execute(
        "SELECT SUM(amount) AS total FROM expenses WHERE user_id=%s",
        (session['user_id'],)
    )
    row = cursor.fetchone()
    total_expense = float(row['total']) if row['total'] else 0.0

    # ALL-TIME INCOME
    cursor.execute(
        "SELECT SUM(amount) AS total FROM income WHERE user_id=%s",
        (session['user_id'],)
    )
    income_row = cursor.fetchone()
    income = float(income_row['total']) if income_row['total'] else 0.0

    db.close()

    return render_template(
        'dashboard.html',
        expenses=expenses,
        income=income,
        total_expense=total_expense,   # all-time
        filtered_total=filtered_total, # filtered
        balance=income - total_expense
    )



# ---------------- ADD EXPENSE ----------------
@app.route('/add-expense', methods=['GET', 'POST'])
def add_expense():
    if 'user_id' not in session:
        return redirect('/login')

    if request.method == 'POST':
        amount = request.form['amount']
        category = request.form['category']
        date = request.form['date']
        note = request.form['note']
        payment_mode = request.form['payment_mode']
        recurring = 1 if 'recurring' in request.form else 0

        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute("""
            INSERT INTO expenses
            (user_id, amount, category, expense_date, note, payment_mode, recurring)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (session['user_id'], amount, category, date, note, payment_mode, recurring))
        db.commit()
        db.close()

        return redirect('/dashboard')

    return render_template('add_expense.html')


# ---------------- DELETE EXPENSE ----------------
@app.route('/delete-expense/<int:id>')
def delete_expense(id):
    if 'user_id' not in session:
        return redirect('/login')

    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute(
        "DELETE FROM expenses WHERE id=%s AND user_id=%s",
        (id, session['user_id'])
    )
    db.commit()
    db.close()

    return redirect('/dashboard')


# ---------------- ADD INCOME ----------------
@app.route('/add-income', methods=['GET', 'POST'])
def add_income():
    if 'user_id' not in session:
        return redirect('/login')

    if request.method == 'POST':
        amount = request.form['amount']
        source = request.form['source']
        date = request.form['date']
        note = request.form['note']

        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute("""
            INSERT INTO income (user_id, amount, source, income_date, note)
            VALUES (%s,%s,%s,%s,%s)
        """, (session['user_id'], amount, source, date, note))
        db.commit()
        db.close()

        return redirect('/dashboard')

    return render_template('add_income.html')

# ---------------- INCOME HISTORY----------------
@app.route('/income-history')
def income_history():
    if 'user_id' not in session:
        return redirect('/login')

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    cursor.execute("""
        SELECT income_date, source, amount, note
        FROM income
        WHERE user_id=%s
        ORDER BY income_date DESC
    """, (session['user_id'],))
    incomes = cursor.fetchall()
    db.close()

    return render_template('income-history.html', incomes=incomes)

# ---------------- EXPENSE HISTORY ----------------
@app.route('/expense-history')
def expense_history():
    if 'user_id' not in session:
        return redirect('/login')

    filter_type = request.args.get('filter', '')

    query = """
        SELECT expense_date, category, amount, note, payment_mode
        FROM expenses
        WHERE user_id=%s
    """
    params = [session['user_id']]

    if filter_type == 'day':
        query += " AND expense_date = CURDATE()"
    elif filter_type == 'week':
        query += " AND YEARWEEK(expense_date) = YEARWEEK(CURDATE())"
    elif filter_type == 'month':
        query += " AND MONTH(expense_date) = MONTH(CURDATE())"

    query += " ORDER BY expense_date DESC"

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    cursor.execute(query, tuple(params))
    expenses = cursor.fetchall()
    db.close()

    return render_template('expense_history.html', expenses=expenses)


# ---------------- EXPENSE STATS PAGE ----------------
@app.route('/expense-stats')
def expense_stats():
    if 'user_id' not in session:
        return redirect('/login')

    # ONLY loads page now
    return render_template('expense_stats.html')


# ---------------- PIE CHART API (NEW) ----------------
@app.route('/api/expense-pie')
def expense_pie_api():
    if 'user_id' not in session:
        return jsonify([])

    filter_type = request.args.get('filter', 'all')

    query = """
        SELECT category, SUM(amount) AS total
        FROM expenses
        WHERE user_id=%s
    """
    params = [session['user_id']]

    if filter_type == 'today':
        query += " AND expense_date = CURDATE()"

    elif filter_type == 'week':
        query += " AND YEARWEEK(expense_date) = YEARWEEK(CURDATE())"

    elif filter_type == 'month':
        query += """
            AND MONTH(expense_date) = MONTH(CURDATE())
            AND YEAR(expense_date) = YEAR(CURDATE())
        """

    elif filter_type == 'year':
        query += " AND YEAR(expense_date) = YEAR(CURDATE())"

    query += " GROUP BY category"

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    cursor.execute(query, tuple(params))
    data = cursor.fetchall()
    db.close()

    return jsonify(data)



# ---------------- LOGOUT ----------------
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

# ---------------- EDIT EXPENSE ----------------
@app.route('/edit-expense/<int:id>', methods=['GET', 'POST'])
def edit_expense(id):
    if 'user_id' not in session:
        return redirect('/login')

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # FETCH EXPENSE
    cursor.execute(
        "SELECT * FROM expenses WHERE id=%s AND user_id=%s",
        (id, session['user_id'])
    )
    expense = cursor.fetchone()

    if not expense:
        db.close()
        return "Expense not found", 404

    # UPDATE EXPENSE
    if request.method == 'POST':
        amount = request.form['amount']
        category = request.form['category']
        date = request.form['date']
        note = request.form['note']
        payment_mode = request.form['payment_mode']

        cursor.execute("""
            UPDATE expenses
            SET amount=%s, category=%s, expense_date=%s,
                note=%s, payment_mode=%s
            WHERE id=%s AND user_id=%s
        """, (amount, category, date, note, payment_mode, id, session['user_id']))

        db.commit()
        db.close()
        return redirect('/dashboard')

    db.close()
    return render_template('edit_expense.html', expense=expense)

# # ---------------- EXPENSE REPORT (INVOICE STYLE) ----------------
# @app.route('/expense-report')
# def expense_report():
#     if 'user_id' not in session:
#         return redirect('/login')

#     filter_type = request.args.get('filter', '')

#     query = """
#         SELECT expense_date, category, amount, note, payment_mode
#         FROM expenses
#         WHERE user_id=%s
#     """
#     params = [session['user_id']]

#     if filter_type == 'day':
#         query += " AND expense_date = CURDATE()"
#     elif filter_type == 'week':
#         query += " AND YEARWEEK(expense_date) = YEARWEEK(CURDATE())"
#     elif filter_type == 'month':
#         query += """
#             AND MONTH(expense_date) = MONTH(CURDATE())
#             AND YEAR(expense_date) = YEAR(CURDATE())
#         """
#     elif filter_type == 'year':
#         query += " AND YEAR(expense_date) = YEAR(CURDATE())"

#     query += " ORDER BY expense_date DESC"

#     db = get_db_connection()
#     cursor = db.cursor(dictionary=True)
#     cursor.execute(query, tuple(params))
#     expenses = cursor.fetchall()

#     # TOTAL CALCULATION
#     total_amount = sum(float(e['amount']) for e in expenses)

#     # USER DETAILS
#     cursor.execute("SELECT name, email FROM users WHERE id=%s", (session['user_id'],))
#     user = cursor.fetchone()

#     db.close()

#     from datetime import datetime

    # return render_template(
    #     'expense_report.html',
    #     expenses=expenses,
    #     total_amount=total_amount,
    #     user=user,
    #     current_date=datetime.now().strftime("%d-%m-%Y"),
    #     filter_type=filter_type if filter_type else "All"
    # )

if __name__ == '__main__':
    app.run(debug=True)
