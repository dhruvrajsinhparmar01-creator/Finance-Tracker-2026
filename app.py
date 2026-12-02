import os
from dotenv import load_dotenv

load_dotenv()
SENDER_EMAIL = os.getenv("SENDER_EMAIL")
SENDER_PASSWORD = os.getenv("SENDER_PASSWORD")

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 465

import smtplib
from flask import jsonify
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from werkzeug.security import check_password_hash
from flask import Flask, render_template, request,session,redirect,url_for,flash
from werkzeug.security import generate_password_hash
from datetime import datetime

import calendar
import random
from datetime import datetime, timedelta
OTP_Storage = {}
def Send_OTP(Receiver_Email):

    OTP = str(random.randint(100000, 999999))

    Message = MIMEMultipart()
    Message['From'] = SENDER_EMAIL
    Message['To'] = Receiver_Email
    Message['Subject'] = "Finance Tracker - Password Reset OTP"

    Body = f"""
    Hello,

    Your OTP for changing your Finance Tracker password is: {OTP}

    This OTP is valid for 5 minutes.

    Do not share this OTP with anyone.
    """

    Message.attach(MIMEText(Body, 'plain'))

    try:
        with smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT, timeout=20) as Server:
            Server.login(SENDER_EMAIL, SENDER_PASSWORD)
            Server.send_message(Message)

        OTP_Storage[Receiver_Email] = {
            'OTP': OTP,
            'Expiry': datetime.now() + timedelta(minutes=5)
        }

        return True

    except Exception as Error:
        print("Email Error:", Error)
        return False
    
import oracledb

connection = oracledb.connect(
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    dsn=os.getenv("DB_DSN")
)

connection.call_timeout = 30000
cursor = connection.cursor()

cursor.execute("SELECT COUNT(*) FROM USERS")

print("FLASK DATABASE TEST:", cursor.fetchone())

cursor.close()

print("Oracle Database Connected Successfully!")

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")

@app.route('/',methods=['GET','POST'])
def home():
    if request.method=='POST':
        email=request.form['email']
        password=request.form['password']

        cursor=connection.cursor()

        cursor.execute(
            "Select password FROM users where email=:email",
            {'email':email}
        )

        result=cursor.fetchone()
        cursor.close()

        if result and check_password_hash(result[0],password):
            session['user_email'] = email
            return redirect(url_for('dashboard'))
        else:
            flash("Invalid Email or Password!", "error")
        
    return render_template('index.html')

@app.route('/register', methods=['POST', 'GET'])
def register():

    if request.method == 'POST':

        print("REGISTER POST REQUEST RECEIVED")

        firstname = request.form['firstname']
        surname = request.form['surname']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']

        if password != confirm_password:
            flash("Password Does Not Match!", "error")
            return render_template('Register.html')

        hashed_password = generate_password_hash(password)
        fullname = firstname + " " + surname

        cursor = None
        

        try:
            connection.rollback()
            
            cursor = connection.cursor()

            print("DATABASE CURSOR CREATED")
            print("BEFORE INSERT")
            print("FULLNAME:", fullname)
            print("FIRSTNAME:", firstname)
            print("SURNAME:", surname)
            print("EMAIL:", email)
            print("PASSWORD HASH CREATED:", bool(hashed_password))
            cursor.execute("""
                INSERT INTO users
                (fullname, email, password, firstname, surname)
                 VALUES (:fullname, :email, :password, :firstname, :surname)
                """, {
                'fullname': fullname,
                'email': email,
                'password': hashed_password,
                'firstname': firstname,
                'surname': surname
                })
            print("AFTER INSERT")

            connection.commit()

            print("DATABASE INSERT SUCCESSFUL")

        except oracledb.IntegrityError as Error:
            connection.rollback()
            print("DATABASE ERROR:", Error)
            flash("Email Already Registered!", "error")
            return render_template('Register.html')
        except Exception as Error:
            connection.rollback()

            print("REGISTRATION ERROR:", str(Error))
            import traceback
            traceback.print_exc()

            flash("Registration Failed! Please Try Again.", "error")
            return render_template('Register.html')

        finally:
            if cursor:
                cursor.close()

        email_sent = Send_Registration_Email(email, fullname)

        print("EMAIL STATUS:", email_sent)

        if email_sent:
            flash("Registration Successful! Welcome Email Sent!", "success")
        else:
            flash("Registration Successful! But Welcome Email Could Not Be Sent.", "error")

        return redirect(url_for('home'))

    return render_template('Register.html')

@app.route('/dashboard')
def dashboard():

    if 'user_email' not in session:
        return redirect(url_for('home'))

    # SELECT MONTH AND YEAR

    Current_Date = datetime.now()

    Selected_Month = request.args.get('month', Current_Date.month, type=int)
    Selected_Year = request.args.get('year', Current_Date.year, type=int)

    if not (1 <= Selected_Month <= 12 and 2000 <= Selected_Year <= 2100):
        Selected_Month = Current_Date.month
        Selected_Year = Current_Date.year

    Month_Name = calendar.month_name[Selected_Month]

    cursor = connection.cursor()

    # TOTAL INCOME

    cursor.execute("""
        SELECT NVL(SUM(Amount), 0)
        FROM transactions
        WHERE user_id = (
            SELECT user_id FROM users
            WHERE email = :email
        )
        AND Transaction_Type = 'Income'
        AND EXTRACT(MONTH FROM Transaction_Date) = :Month
        AND EXTRACT(YEAR FROM Transaction_Date) = :Year
    """, {
        'email': session['user_email'],
        'Month': Selected_Month,
        'Year': Selected_Year
    })

    total_income = float(cursor.fetchone()[0])

    # TOTAL EXPENSE

    cursor.execute("""
        SELECT NVL(SUM(Amount), 0)
        FROM transactions
        WHERE user_id = (
            SELECT user_id FROM users
            WHERE email = :email
        )
        AND Transaction_Type = 'Expense'
        AND EXTRACT(MONTH FROM Transaction_Date) = :Month
        AND EXTRACT(YEAR FROM Transaction_Date) = :Year
    """, {
        'email': session['user_email'],
        'Month': Selected_Month,
        'Year': Selected_Year
    })

    total_expense = float(cursor.fetchone()[0])

    total_balance = total_income - total_expense

    # RECENT TRANSACTIONS

    cursor.execute("""
        SELECT Transaction_Type, Amount, Category,
               Description, Transaction_Date
        FROM transactions
        WHERE user_id = (
            SELECT user_id FROM users
            WHERE email = :email
        )
        AND EXTRACT(MONTH FROM Transaction_Date) = :Month
        AND EXTRACT(YEAR FROM Transaction_Date) = :Year
        ORDER BY Transaction_Date DESC
        FETCH FIRST 5 ROWS ONLY
    """, {
        'email': session['user_email'],
        'Month': Selected_Month,
        'Year': Selected_Year
    })

    Recent_Transactions = cursor.fetchall()

    # EXPENSE CATEGORY CHART

    cursor.execute("""
        SELECT Category, SUM(Amount)
        FROM transactions
        WHERE Transaction_Type = 'Expense'
        AND User_ID = (
            SELECT User_ID FROM users
            WHERE Email = :email
        )
        AND EXTRACT(MONTH FROM Transaction_Date) = :Month
        AND EXTRACT(YEAR FROM Transaction_Date) = :Year
        GROUP BY Category
        ORDER BY SUM(Amount) DESC
    """, {
        'email': session['user_email'],
        'Month': Selected_Month,
        'Year': Selected_Year
    })

    Category_Data = cursor.fetchall()

    Category_Labels = [row[0] for row in Category_Data]
    Category_Amounts = [float(row[1]) for row in Category_Data]

    # BUDGET SUMMARY

    cursor.execute("""
        SELECT Monthly_Budget
        FROM budgets
        WHERE User_ID = (
            SELECT User_ID FROM users
            WHERE Email = :email
        )
    """, {
        'email': session['user_email']
    })

    Budget = cursor.fetchone()

    Monthly_Budget = float(Budget[0]) if Budget else 0

    Amount_Spent = total_expense

    Remaining_Budget = Monthly_Budget - Amount_Spent

    if Monthly_Budget > 0:
        Budget_Percentage = min(
            (Amount_Spent / Monthly_Budget) * 100, 100
        )
    else:
        Budget_Percentage = 0

    # USER PROFILE

    cursor.execute("""
        SELECT Firstname, Surname
        FROM users
        WHERE Email = :email
    """, {
        'email': session['user_email']
    })

    User_Profile = cursor.fetchone()

    if User_Profile is not None:

        Firstname = User_Profile[0] or ""
        Surname = User_Profile[1] or ""

        if Firstname and Surname:
            Profile_Initials = Firstname[0].upper() + Surname[0].upper()
        elif Firstname:
            Profile_Initials = Firstname[0].upper()
        else:
            Profile_Initials = "U"

    else:
        Profile_Initials = "U"

    cursor.close()

    return render_template(
        'dashboard.html',
        total_balance=total_balance,
        total_income=total_income,
        total_expense=total_expense,
        Recent_Transactions=Recent_Transactions,
        Category_Labels=Category_Labels,
        Category_Amounts=Category_Amounts,
        Monthly_Budget=Monthly_Budget,
        Amount_Spent=Amount_Spent,
        Remaining_Budget=Remaining_Budget,
        Budget_Percentage=Budget_Percentage,
        Profile_Initials=Profile_Initials,
        Selected_Month=Selected_Month,
        Selected_Year=Selected_Year,
        Month_Name=Month_Name
    )

@app.route('/send_otp', methods=['POST'])
def send_otp():

    if 'user_email' not in session:
        return redirect(url_for('home'))

    Receiver_Email = session['user_email']

    if Send_OTP(Receiver_Email):
        flash("OTP Sent Successfully to Your Registered Email!", "success")
    else:
        flash("Unable to Send OTP. Please Try Again!", "error")

    return redirect(url_for('change_password'))
def Send_Registration_Email(Receiver_Email, Fullname):

    Message = MIMEMultipart()
    Message['From'] = SENDER_EMAIL
    Message['To'] = Receiver_Email
    Message['Subject'] = "Welcome to Finance Tracker!"

    Body = f"""
    Hello {Fullname},

    Congratulations!

    Your Finance Tracker account has been
    successfully created.

    Thank you for joining us!

    Happy Tracking!

    Team Finance Tracker
    """

    Message.attach(MIMEText(Body, 'plain'))

    try:
        print("SMTP SSL CONNECTION STARTED")

        with smtplib.SMTP_SSL(
            SMTP_SERVER, SMTP_PORT, timeout=20
        ) as Server:

            print("SMTP SSL CONNECTED")
            print("SENDER EMAIL:", SENDER_EMAIL)
            print("PASSWORD AVAILABLE:", bool(SENDER_PASSWORD))

            Server.login(SENDER_EMAIL, SENDER_PASSWORD)

            print("GMAIL LOGIN SUCCESSFUL")

            Result = Server.send_message(Message)

            print("SMTP DELIVERY RESULT:", Result)
            print("EMAIL SENT TO:", Receiver_Email)
        return True

    except Exception as Error:
        print("REGISTRATION EMAIL ERROR:", repr(Error))
        return False
@app.route('/verify_otp', methods=['POST'])
def verify_otp():

    if 'user_email' not in session:
        return redirect(url_for('home'))

    Receiver_Email = session['user_email']
    Entered_OTP = request.form['OTP']

    Stored_Data = OTP_Storage.get(Receiver_Email)

    if not Stored_Data:
        flash("Please Generate OTP First!", "error")
        return redirect(url_for('change_password'))

    if datetime.now() > Stored_Data['Expiry']:
        OTP_Storage.pop(Receiver_Email, None)
        flash("OTP Expired! Please Generate New OTP.", "error")
        return redirect(url_for('change_password'))

    if Entered_OTP == Stored_Data['OTP']:

        session['otp_verified'] = True

        flash("OTP Verified Successfully!", "success")
        return render_template('change_password.html')

    else:
        flash("Invalid OTP! Please Try Again.", "error")
        return redirect(url_for('change_password'))

@app.route('/change_password', methods=['GET', 'POST'])
def change_password():

    if 'user_email' not in session:
        return redirect(url_for('home'))

    if request.method == 'POST':

        if not session.get('otp_verified'):
            flash("Please Verify OTP First!", "error")
            return redirect(url_for('change_password'))

        New_Password = request.form['New_Password']
        Confirm_Password = request.form['Confirm_Password']

        if New_Password != Confirm_Password:
            flash("Passwords Do Not Match!", "error")
            return redirect(url_for('change_password'))

        if len(New_Password) < 8:
            flash("Password Must Be At Least 8 Characters!", "error")
            return redirect(url_for('change_password'))

        Hashed_Password = generate_password_hash(New_Password)

        cursor = connection.cursor()

        cursor.execute("""
            UPDATE users
            SET Password = :password
            WHERE Email = :email
        """, {
            'password': Hashed_Password,
            'email': session['user_email']
        })

        connection.commit()
        cursor.close()

        OTP_Storage.pop(session['user_email'], None)
        session.pop('otp_verified', None)

        flash("Password Changed Successfully!", "success")
        return redirect(url_for('dashboard'))

    return render_template('change_password.html')
    
@app.route('/clear_all_data', methods=['GET', 'POST'])
def clear_all_data():

    if 'user_email' not in session:
        return redirect(url_for('home'))

    if request.method == 'POST':

        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM transactions
            WHERE User_ID = (
                SELECT User_ID FROM users
                WHERE Email = :email
            )
        """, {'email': session['user_email']})

        connection.commit()
        cursor.close()

        flash("All Transactions Cleared Successfully!", "success")
        return redirect(url_for('dashboard'))

    return render_template('clear_all_data.html')

@app.route('/delete_account', methods=['GET', 'POST'])
def delete_account():

    if 'user_email' not in session:
        return redirect(url_for('home'))

    if request.method == 'POST':

        Password = request.form['Password']

        cursor = connection.cursor()

        cursor.execute("""
            SELECT Password FROM users
            WHERE Email = :email
        """, {'email': session['user_email']})

        User = cursor.fetchone()

        if not User or not check_password_hash(User[0], Password):
            cursor.close()
            flash("Incorrect Password!", "error")
            return redirect(url_for('delete_account'))

        cursor.execute("""
            SELECT User_ID FROM users
            WHERE Email = :email
        """, {'email': session['user_email']})

        User_ID = cursor.fetchone()[0]

        cursor.execute(
            "DELETE FROM transactions WHERE User_ID = :id",
            {'id': User_ID}
        )

        cursor.execute(
            "DELETE FROM categories WHERE User_ID = :id",
            {'id': User_ID}
        )

        cursor.execute(
            "DELETE FROM budgets WHERE User_ID = :id",
            {'id': User_ID}
        )

        cursor.execute(
            "DELETE FROM users WHERE User_ID = :id",
            {'id': User_ID}
        )

        connection.commit()
        cursor.close()

        session.clear()

        flash("Account Deleted Successfully!", "success")
        return redirect(url_for('home'))

    return render_template('delete_account.html')

@app.route('/logout')
def logout():
    session.clear()

    return redirect(url_for('home'))

@app.route('/add_transaction', methods=['GET', 'POST'])
def add_transaction():

    if 'user_email' not in session:
        return redirect(url_for('home'))

    if request.method == 'POST':

        Transaction_type = request.form['Transaction_type']
        Amount = request.form['Amount']
        Category = request.form['Category']
        Description = request.form['Description']
        Transaction_Date = datetime.strptime(
            request.form['Transaction_Date'],'%Y-%m-%d'
        )

        try:
            cursor = connection.cursor()

            cursor.execute("""
                INSERT INTO transactions
                (user_id, transaction_type, amount, category, description, transaction_date)

                VALUES (
                    (SELECT user_id FROM users WHERE email = :email),
                    :Transaction_type,
                    :Amount,
                    :Category,
                    :Description,
                    :Transaction_Date
                )
            """, {
                'email': session['user_email'],
                'Transaction_type': Transaction_type,
                'Amount': float(Amount),
                'Category': Category,
                'Description': Description,
                'Transaction_Date': Transaction_Date
            })

            connection.commit()
            cursor.close()

            flash("Transaction Added Successfully!", "success")
            return redirect(url_for('dashboard'))

        except oracledb.Error as e:
            connection.rollback()
            return f"Database Error: {e}"

    cursor = connection.cursor()

    cursor.execute("""
        SELECT Category_Name, Category_Type
        FROM categories
        ORDER BY Category_Name
    """)
    Categories = cursor.fetchall()

    cursor.close()

    return render_template('add_transaction.html', Categories=Categories)


@app.route('/Transaction_history')
def Transaction_history():
    if 'user_email' not in session:
        return redirect(url_for('home'))
    cursor=connection.cursor()

    cursor.execute("""
    select transaction_id,transaction_type,amount,category,
    description,transaction_date from transactions where user_id=
    
    (
    select user_id from users
    where email=:email
    )
    ORDER BY Transaction_Date desc
    """,{
        'email': session['user_email']
    })
    Transactions=cursor.fetchall()
    print(Transactions)
    print(session['user_email'])
    cursor.close()
    return render_template(
        'Transaction_history.html',
        transactions=Transactions
    )
# UPDATE TRANSACTION

@app.route('/edit_transaction/<int:transaction_id>', methods=['GET', 'POST'])
def edit_transaction(transaction_id):

    if 'user_email' not in session:
        return redirect(url_for('home'))

    cursor = connection.cursor()

    if request.method == 'POST':

        Transaction_Type = request.form['Transaction_Type']
        Amount = request.form['Amount']
        Category = request.form['Category']
        Description = request.form['Description']
        Transaction_Date = datetime.strptime(
            request.form['Transaction_Date'], '%Y-%m-%d'
        )

        cursor.execute("""
            UPDATE transactions
            SET transaction_type = :Transaction_Type,
                amount = :Amount,
                category = :Category,
                description = :Description,
                transaction_date = :Transaction_Date
            WHERE transaction_id = :Transaction_ID
            AND user_id = (
                SELECT user_id FROM users
                WHERE email = :Email
            )
        """, {
            'Transaction_Type': Transaction_Type,
            'Amount': Amount,
            'Category': Category,
            'Description': Description,
            'Transaction_Date': Transaction_Date,
            'Transaction_ID': transaction_id,
            'Email': session['user_email']
        })

        connection.commit()
        cursor.close()

        return redirect(url_for('Transaction_history'))

    cursor.execute("""
        SELECT transaction_id, transaction_type, amount,
               category, description, transaction_date
        FROM transactions
        WHERE transaction_id = :Transaction_ID
        AND user_id = (
            SELECT user_id FROM users
            WHERE email = :Email
        )
    """, {
        'Transaction_ID': transaction_id,
        'Email': session['user_email']
    })

    transaction = cursor.fetchone()
    cursor.close()

    if transaction is None:
        return redirect(url_for('Transaction_history'))

    return render_template(
        'edit_transaction.html',
        transaction=transaction
    )


# DELETE SINGLE TRANSACTION

@app.route('/delete_transaction/<int:transaction_id>', methods=['POST'])
def delete_transaction(transaction_id):

    if 'user_email' not in session:
        return redirect(url_for('home'))

    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM transactions
        WHERE transaction_id = :Transaction_ID
        AND user_id = (
            SELECT user_id FROM users
            WHERE email = :Email
        )
    """, {
        'Transaction_ID': transaction_id,
        'Email': session['user_email']
    })

    connection.commit()
    cursor.close()

    return redirect(url_for('Transaction_history'))

@app.route('/Category_report')
def Category_report():
    if 'user_email' not in session:
        return redirect(url_for('home'))

    cursor=connection.cursor()

    cursor.execute("""
    select Category,SUM(Amount)
    from transactions
    where Transaction_type='Expense'
    AND user_id=(
    Select user_id from users
    where email=:email
    )
    GROUP BY Category
    ORDER BY SUM(Amount) DESC
    """,{
        'email': session['user_email']
    })
    Category_report=cursor.fetchall()
    cursor.close()

    return render_template(
        'category_report.html',
        Category_report=Category_report
    )

@app.route('/categories',methods=['GET','POST'])
def categories():
    if 'user_email' not in session:
        return redirect(url_for('home'))

    if request.method=='POST':
        Category_Name=request.form['Category_Name']
        Category_Type=request.form['Category_Type']

        cursor=connection.cursor()

        cursor.execute("""
        insert into categories 
        (Category_Name,Category_type,User_ID)
        VALUES (
        :Category_Name, 
        :Category_Type,
        (select User_ID FROM users where email=:email)
        )
        """,{
            'Category_Name': Category_Name,
            'Category_Type': Category_Type,
            'email': session['user_email']
        })
        connection.commit()
        cursor.close()
        return redirect(url_for('categories'))

    cursor=connection.cursor()

    cursor.execute("""
    Select Category_ID,Category_Name,Category_Type
    from categories
    ORDER BY Category_Type,Category_Name""")

    Categories=cursor.fetchall()

    cursor.close()
    return render_template(
        'categories.html',
        Categories=Categories
    )

@app.route('/edit_category/<int:category_id>',methods=['POST','GET'])
def edit_category(category_id):
    if 'user_email' not in session:
        return redirect(url_for('home'))
    cursor=connection.cursor()

    if request.method=='POST':
        Category_Name=request.form['Category_Name']

        cursor.execute(""" 
        Update categories
        SET Category_Name=:Category_Name
        where Category_ID=:Category_id
        """,{
            'Category_Name': Category_Name,
            'Category_id':category_id
        })
        connection.commit()
        connection.close()

        return redirect(url_for('categories'))
    cursor.execute("""
    Select Category_ID,Category_Name,Category_Type
    from categories 
    where Category_ID=:category_id
    """,{'category_id': category_id})

    Category=cursor.fetchone()
    cursor.close()

    return render_template('edit_category.html',Category=Category)

@app.route('/delete_category/<int:category_id>')
def delete_category(category_id):

    if 'user_email' not in session:
        return redirect(url_for('home'))

    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM categories
        WHERE Category_ID = :category_id
    """, {
        'category_id': category_id
    })

    connection.commit()

    cursor.close()

    flash("Category Deleted Successfully!", "success")

    return redirect(url_for('categories'))

@app.route('/monthly_report')
def monthly_report():

    if 'user_email' not in session:
        return redirect(url_for('home'))

    Current_Date = datetime.now()

    selected_Month = request.args.get('month', Current_Date.month, type=int)
    selected_Year = request.args.get('year', Current_Date.year, type=int)

    if not (1 <= selected_Month <= 12 and 2026 <= selected_Year <= 2100):
        selected_Month = Current_Date.month
        selected_Year = Current_Date.year

    cursor = connection.cursor()

    # Selected Month Income and Expense
    cursor.execute("""
        SELECT
            NVL(SUM(CASE
                WHEN Transaction_Type = 'Income'
                THEN Amount ELSE 0 END), 0),

            NVL(SUM(CASE
                WHEN Transaction_Type = 'Expense'
                THEN Amount ELSE 0 END), 0)

        FROM transactions

        WHERE User_ID = (
            SELECT User_ID FROM users
            WHERE Email = :email
        )
        AND EXTRACT(MONTH FROM Transaction_Date) = :month
        AND EXTRACT(YEAR FROM Transaction_Date) = :year
    """, {
        'email': session['user_email'],
        'month': selected_Month,
        'year': selected_Year
    })

    Report = cursor.fetchone()

    # Last 6 Months Income and Expense
    Selected_Date = f"{selected_Year}-{selected_Month:02d}-01"

    cursor.execute("""
        SELECT
            TO_CHAR(TRUNC(Transaction_Date, 'MM'), 'YYYY-MM'),

            NVL(SUM(CASE
                WHEN Transaction_Type = 'Income'
                THEN Amount ELSE 0 END), 0),

            NVL(SUM(CASE
                WHEN Transaction_Type = 'Expense'
                THEN Amount ELSE 0 END), 0)

        FROM transactions

        WHERE User_ID = (
            SELECT User_ID FROM users
            WHERE Email = :email
        )

        AND Transaction_Date >= ADD_MONTHS(
            TO_DATE(:selected_date, 'YYYY-MM-DD'), -5
        )

        AND Transaction_Date < ADD_MONTHS(
            TO_DATE(:selected_date, 'YYYY-MM-DD'), 1
        )

        GROUP BY TRUNC(Transaction_Date, 'MM')
        ORDER BY TRUNC(Transaction_Date, 'MM')

    """, {
        'email': session['user_email'],
        'selected_date': Selected_Date
    })

    Monthly_Data = cursor.fetchall()
    cursor.close()

    # Store Monthly Data
    Monthly_Dict = {
        row[0]: (float(row[1]), float(row[2]))
        for row in Monthly_Data
    }

    # Generate All 6 Month Labels
    Month_Labels = []
    Income_Data = []
    Expense_Data = []

    for i in range(5, -1, -1):

        Month_Index = selected_Year * 12 + selected_Month - 1 - i

        Year = Month_Index // 12
        Month = Month_Index % 12 + 1

        Month_Date = datetime(Year, Month, 1)

        Label = Month_Date.strftime('%b %Y')
        Key = Month_Date.strftime('%Y-%m')

        Month_Labels.append(Label)

        Income, Expense = Monthly_Dict.get(Key, (0, 0))

        Income_Data.append(Income)
        Expense_Data.append(Expense)

    Monthly_Income = float(Report[0])
    Monthly_Expense = float(Report[1])
    Monthly_Saving = Monthly_Income - Monthly_Expense

    return render_template(
        'monthly_report.html',
        Monthly_Income=Monthly_Income,
        Monthly_Expense=Monthly_Expense,
        Monthly_Saving=Monthly_Saving,
        Month_Labels=Month_Labels,
        Income_Data=Income_Data,
        Expense_Data=Expense_Data,
        selected_Month=selected_Month,
        selected_Year=selected_Year,
        calendar=calendar
    )
@app.route('/set_budget',methods=['GET','POST'])
def set_budget():
    if 'user_email' not in session:
        return redirect(url_for('home'))
    cursor=connection.cursor()
    if request.method=='POST':
        Monthly_Budget=request.form['Monthly_Budget']

        cursor.execute("""
            MERGE INTO budgets B
            USING (
                SELECT User_ID
                FROM users
                WHERE Email = :email
            ) U
            ON (B.User_ID = U.User_ID)
            WHEN MATCHED THEN
                UPDATE SET B.Monthly_Budget = :Monthly_Budget
            WHEN NOT MATCHED THEN
                INSERT (User_ID, Monthly_Budget)
                VALUES (U.User_ID, :Monthly_Budget)
        """, {
            'email': session['user_email'],
            'Monthly_Budget': Monthly_Budget
        })
        connection.commit()
        cursor.close()
        flash("Monthly Budget Saved Successfully!","success")
        return redirect(url_for('dashboard'))
    cursor.execute("""
    Select Monthly_Budget
    from budgets
    where User_ID=(
    select USer_ID from users
    where Email=:email)
    
    """,{'email':session['user_email']})
    Budget=cursor.fetchone()
    cursor.close()
    return render_template('set_budget.html',Budget=Budget)

@app.route('/settings')
def settings():

    if 'user_email' not in session:
        return redirect(url_for('home'))

    cursor = connection.cursor()

    cursor.execute("""
        SELECT FULLNAME, EMAIL, FIRSTNAME, SURNAME
        FROM USERS
        WHERE EMAIL = :Email
    """, {
        'Email': session['user_email']
    })

    User = cursor.fetchone()
    cursor.close()

    if User is None:
        return redirect(url_for('home'))

    return render_template(
        'settings.html',
        User=User
    )
# EDIT PROFILE

@app.route('/edit_profile', methods=['GET', 'POST'])
def edit_profile():

    if 'user_email' not in session:
        return redirect(url_for('home'))

    cursor = connection.cursor()

    if request.method == 'POST':

        Firstname = request.form['Firstname']
        Surname = request.form['Surname']
        Fullname = Firstname + " " + Surname

        cursor.execute("""
            UPDATE USERS
            SET FIRSTNAME = :Firstname,
                SURNAME = :Surname,
                FULLNAME = :Fullname
            WHERE EMAIL = :Email
        """, {
            'Firstname': Firstname,
            'Surname': Surname,
            'Fullname': Fullname,
            'Email': session['user_email']
        })

        connection.commit()
        cursor.close()

        flash("Profile Updated Successfully!", "success")

        return redirect(url_for('settings'))

    cursor.execute("""
        SELECT FULLNAME, EMAIL, FIRSTNAME, SURNAME
        FROM USERS
        WHERE EMAIL = :Email
    """, {
        'Email': session['user_email']
    })

    User = cursor.fetchone()
    cursor.close()

    return render_template('edit_profile.html', User=User)

# FINBOT CHATBOT PAGE

@app.route('/chatbot')
def chatbot():

    if 'user_email' not in session:
        return redirect(url_for('home'))

    return render_template('chatbot.html')


# FINBOT RESPONSE

@app.route('/chatbot_response', methods=['POST'])
def chatbot_response():

    if 'user_email' not in session:
        return jsonify({'reply': 'Please login first.'}), 401

    data = request.get_json()
    message = data.get('message', '').lower().strip()

    if any(word in message for word in ['hello', 'hi', 'hey']):
        reply = "Hello! 👋 Welcome to Finance Tracker. How can I help you?"

    elif 'transaction' in message and 'add' in message:
        reply = "To add a transaction, open your Dashboard and select Add Transaction. Enter the type, amount, category and date, then save."

    elif 'budget' in message:
        reply = "To manage your budget, open the Set Budget page from your Dashboard. Enter your monthly budget and save it."

    elif 'monthly report' in message or 'report' in message:
        reply = "Open Monthly Report from your Dashboard to view your monthly income, expenses and savings."

    elif 'update' in message:
        reply = "Open Transaction History, click the three dots (⋮) next to a transaction and select Update."

    elif 'delete' in message:
        reply = "Open Transaction History, click the three dots (⋮) next to the transaction and select Delete."

    elif 'income' in message:
        reply = "Income is the money you receive, such as salary, business income or other earnings. Select Income when adding a transaction."

    elif 'expense' in message:
        reply = "Expense is the money you spend, such as shopping, food, rent or travel. Select Expense when adding a transaction."

    elif 'saving' in message or 'savings' in message:
        reply = "Your savings are calculated as Total Income minus Total Expenses."

    elif 'password' in message:
        reply = "You can change your password using the Change Password option on the login page."

    else:
        reply = (
            "Sorry! I couldn't understand your question. 😕\n\n"
            "For further assistance, please contact our "
            "Customer Support Team.\n\n"
            "📧 Email: FinanceTracker@gmail.com\n\n"
            "We will be happy to help you!"
    )

    return jsonify({'reply': reply})

# VIEW PROFILE

@app.route('/view_profile')
def view_profile():

    if 'user_email' not in session:
        return redirect(url_for('home'))

    cursor = connection.cursor()

    cursor.execute("""
        SELECT FULLNAME, EMAIL, FIRSTNAME, SURNAME
        FROM USERS
        WHERE EMAIL = :Email
    """, {
        'Email': session['user_email']
    })

    User = cursor.fetchone()
    cursor.close()

    if User is None:
        return redirect(url_for('settings'))

    return render_template(
        'view_profile.html',
        User=User
    )
@app.route('/predict_expense')
def predict_expense():

    if 'user_email' not in session:
        return redirect(url_for('home'))

    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            TO_CHAR(TRUNC(Transaction_Date, 'MM'), 'YYYY-MM'),
            NVL(SUM(Amount), 0)
        FROM transactions
        WHERE User_ID = (
            SELECT User_ID FROM users
            WHERE Email = :email
        )
        AND Transaction_Type = 'Expense'
        AND Transaction_Date >= ADD_MONTHS(TRUNC(SYSDATE, 'MM'), -5)
        AND Transaction_Date < ADD_MONTHS(TRUNC(SYSDATE, 'MM'), 1)
        GROUP BY TRUNC(Transaction_Date, 'MM')
        ORDER BY TRUNC(Transaction_Date, 'MM')
    """, {'email': session['user_email']})

    Monthly_Expenses = cursor.fetchall()
    cursor.close()

    Expenses = [float(row[1]) for row in Monthly_Expenses]

    from expense_prediction import predict_next_month_expense

    Prediction = predict_next_month_expense(Expenses)
    # AI Financial Advice

    Financial_Advice = []

    if Prediction is not None and Expenses:
        Average_Expense = sum(Expenses) / len(Expenses)

        if Prediction > Average_Expense:
            Financial_Advice.append(
                "Your predicted expenses are higher than your average expenses. Try to reduce unnecessary spending."
            )
        else:
            Financial_Advice.append(
                "Great! Your predicted expenses are under control. Keep maintaining your spending habits."
            )

        if Expenses[-1] > Average_Expense:
            Financial_Advice.append(
                "Your latest monthly expense is above your average. Review your spending habits."
            )
        else:
            Financial_Advice.append(
                "Your latest monthly expense is within your average spending range. Keep it up!"
            )

        Suggested_Saving = round(Prediction * 0.10, 2)
        Financial_Advice.append(
            f"Try to save at least ₹{Suggested_Saving} next month."
        )
    else:
        Financial_Advice.append(
            "Great! Your predicted expenses are under control. Keep maintaining your spending habits."
        ) if Prediction is not None else None
        if Prediction is None:
            Financial_Advice.append(
                "Add at least 3 months of expense data to receive financial advice."
            )

    # Prepare Chart Data
    Chart_Labels = [row[0] for row in Monthly_Expenses]
    Chart_Expenses = [float(row[1]) for row in Monthly_Expenses]

    if Monthly_Expenses:
        Last_Month = datetime.strptime(
            Monthly_Expenses[-1][0], '%Y-%m'
        )
    else:
        Last_Month = datetime.now().replace(day=1)

    if Last_Month.month == 12:
        Next_Month = Last_Month.replace(year=Last_Month.year + 1, month=1)
    else:
        Next_Month = Last_Month.replace(month=Last_Month.month + 1)

    Chart_Labels.append(Next_Month.strftime('%Y-%m'))

    if Prediction is not None:
        Chart_Expenses.append(Prediction)
    else:
        Chart_Expenses.append(None)

    return render_template(
        'expense_prediction.html',
        Prediction=Prediction,
        Monthly_Expenses=Monthly_Expenses,
        Chart_Labels=Chart_Labels,
        Chart_Expenses=Chart_Expenses,
        Financial_Advice=Financial_Advice
    )

if __name__ == '__main__':
    app.run(debug=True)

