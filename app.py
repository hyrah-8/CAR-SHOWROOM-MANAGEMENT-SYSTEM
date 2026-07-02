from tabnanny import check
from flask import Flask, render_template, request, redirect, session, url_for, flash
from flask import Flask, render_template, request, redirect, session, url_for, flash, make_response
from flask_mysqldb import MySQL
from flask_mysqldb import MySQLdb
from flask_mail import Mail, Message
from threading import Timer
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask import make_response
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.pagesizes import letter, landscape
from datetime import datetime
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
from io import BytesIO
import config
import os

app = Flask(__name__, static_folder='static')
app.secret_key = 'hyrah_car_project_2026_secure_key'

UPLOAD_FOLDER = os.path.join('static', 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

app.config['MYSQL_HOST'] = config.MYSQL_HOST
app.config['MYSQL_USER'] = config.MYSQL_USER
app.config['MYSQL_PASSWORD'] = config.MYSQL_PASSWORD
app.config['MYSQL_DB'] = config.MYSQL_DB

mysql = MySQL(app)

# =========================
# MAIL CONFIGURATION
# =========================
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'carshowroomproject1@gmail.com'
app.config['MAIL_PASSWORD'] = 'ncar wknf gldf evag'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
mail = Mail(app)

# =========================
# payment success and delivery email function
# =========================

def send_delivery_mail_later(customer_email, customer_name, car_name, booking_id):
    with app.app_context():
        try:
            msg = Message(
                subject="Payment Successful - Car Delivery Details",
                sender=app.config['MAIL_USERNAME'],
                recipients=[customer_email]
            )

            msg.body = f"""
Hello {customer_name},

Your payment for {car_name} has been received successfully.

Booking ID: {booking_id}

Delivery Details:
Your car delivery process has started.
Our showroom team will verify your payment and contact you shortly.

Expected Delivery:
Within 3 to 5 working days after document verification.

Next Steps:
1. Keep your ID proof ready.
2. Our executive will call you for delivery confirmation.
3. You can visit the showroom or wait for delivery update.

Thank you for choosing Car Showroom.

Regards,
Car Showroom Team
"""

            mail.send(msg)
            print("Delivery email sent successfully")

        except Exception as e:
            print("DELIVERY EMAIL ERROR:", e)

@app.after_request
def add_header(response):
    response.cache_control.no_store = True
    response.cache_control.no_cache = True
    response.cache_control.must_revalidate = True
    response.cache_control.max_age = 0
    return response


def save_uploaded_file(file_storage):
    if file_storage and file_storage.filename:
        filename = secure_filename(file_storage.filename)
        file_storage.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        return filename
    return None


def clean_price(value):
    if not value:
        return 0
    value = str(value).replace(',', '').replace('₹', '').strip()
    return int(float(value)) if value else 0

def generate_pdf(title, table_data, subtitle=""):

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(letter),
        rightMargin=20,
        leftMargin=20,
        topMargin=30,
        bottomMargin=20
    )

    elements = []

    # =========================
    # TITLE
    # =========================

    title_style = ParagraphStyle(
        'title',
        fontSize=24,
        leading=30,
        alignment=1,
        textColor=colors.HexColor('#0b1c2d'),
        spaceAfter=12,
        fontName='Helvetica-Bold'
    )

    subtitle_style = ParagraphStyle(
        'subtitle',
        fontSize=10,
        leading=15,
        alignment=0,
        textColor=colors.HexColor('#555555'),
        spaceAfter=20
    )

    elements.append(
        Paragraph(title, title_style)
    )

    if subtitle:
        elements.append(
            Paragraph(subtitle, subtitle_style)
        )

    # =========================
    # DYNAMIC SUMMARY TABLE
    # =========================

    summary_data = []

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # =====================================
    # MONTHLY SALES REPORT
    # =====================================

    if title == "Monthly Sales Report":

       cursor.execute("""
        SELECT
            COUNT(*) AS total_sales,

            IFNULL(SUM(car.price), 0) AS total_revenue,

            SUM(
                CASE
                    WHEN booking.booking_status = 'Pending'
                    THEN 1
                    ELSE 0
                END
            ) AS pending_bookings

        FROM booking

        JOIN car
            ON booking.car_id = car.id
       """)

       data = cursor.fetchone()

       cursor.execute("""
        SELECT COUNT(*) AS total_test_drives
        FROM test_drive
        """)

       test_drive_data = cursor.fetchone()

       summary_data = [
        [
            'Total Sales',
            'Revenue',
            'Pending Bookings',
            'Test Drives'
        ],
        [
            str(data['total_sales']),
            "Rs. {:,}".format(int(data['total_revenue'])),
            str(data['pending_bookings']),
            str(test_drive_data['total_test_drives'])
         ]
     ]

    # =====================================
    # MONTHLY BOOKING REPORT
    # =====================================

    elif title == "Monthly Booking Report":

         cursor.execute("""
            SELECT

                COUNT(*) AS total_bookings,

                SUM(
                    CASE
                        WHEN booking_status='Approved'
                        THEN 1
                        ELSE 0
                    END
                ) AS approved,

                SUM(
                    CASE
                        WHEN booking_status='Delivered'
                        THEN 1
                        ELSE 0
                    END
                ) AS delivered,

                SUM(
                    CASE
                        WHEN booking_status='Cancelled'
                        THEN 1
                        ELSE 0
                    END
                ) AS cancelled

            FROM booking
        """)

         booking_data = cursor.fetchone()

         summary_data = [
            [
                'Total Bookings',
                'Approved',
                'Delivered',
                'Cancelled'
            ],
            [
                str(booking_data['total_bookings'] or 0),
                str(booking_data['approved'] or 0),
                str(booking_data['delivered'] or 0),
                str(booking_data['cancelled'] or 0)
            ]
        ]

    # =====================================
    # MONTHLY PAYMENT REPORT
    # =====================================

    elif title == "Monthly Payment Report":

        cursor.execute("""
            SELECT

                COUNT(*) AS total_payments,

                SUM(amount) AS total_collected,

                SUM(
                    CASE
                        WHEN payment_status='Paid'
                        THEN 1
                        ELSE 0
                    END
                ) AS paid,

                SUM(
                    CASE
                        WHEN payment_status='Pending'
                        THEN 1
                        ELSE 0
                    END
                ) AS pending

            FROM payment
        """)

        payment_data = cursor.fetchone()

        summary_data = [
            [
                'Total Payments',
                'Total Collected',
                'Paid',
                'Pending'
            ],
            [
                str(payment_data['total_payments'] or 0),

                "Rs. {:,}".format(
                    int(payment_data['total_collected'] or 0)
                ),

                str(payment_data['paid'] or 0),

                str(payment_data['pending'] or 0)
            ]
        ]

    # =====================================
    # CAR STOCK REPORT
    # =====================================

    elif title == "Car Stock Report":

         cursor.execute("""
        SELECT
            COUNT(*) AS total_models,
            COUNT(*) AS available_qty,
            COUNT(DISTINCT brand_id) AS total_brands
        FROM car
    """)

         stock_data = cursor.fetchone()

         summary_data = [
        [
            'Total Models',
            'Available Cars',
            'Low Stock',
            'Brands'
        ],
        [
            str(stock_data['total_models'] or 0),
            str(stock_data['available_qty'] or 0),
            '0',
            str(stock_data['total_brands'] or 0)
        ]
    ]

    # =====================================
    # MONTHLY CAR IMPORT REPORT
    # =====================================

    elif title == "Monthly Car Import Report":

        cursor.execute("""
            SELECT

                COUNT(*) AS total_imports,

                SUM(quantity) AS total_quantity,

                SUM(total_cost) AS total_cost,

                COUNT(DISTINCT supplier_name) AS suppliers

            FROM car_import
        """)

        import_data = cursor.fetchone()

        summary_data = [
            [
                'Total Imports',
                'Quantity',
                'Total Cost',
                'Suppliers'
            ],
            [
                str(import_data['total_imports'] or 0),
                str(import_data['total_quantity'] or 0),

                "Rs. {:,}".format(
                    int(import_data['total_cost'] or 0)
                ),

                str(import_data['suppliers'] or 0)
            ]
        ]

    # =====================================
    # PROFIT ANALYSIS REPORT
    # =====================================

    elif title == "Profit Analysis Report":

    # total profit and rows
         cursor.execute("""
        SELECT
            IFNULL(SUM(car.price - IFNULL(car_import.import_cost,0)), 0)
            AS total_profit,

            COUNT(*) AS total_rows

        FROM car

        LEFT JOIN car_import
            ON car.id = car_import.car_id
    """)

         profit_data = cursor.fetchone()

    # high profit model
         cursor.execute("""
        SELECT
            car.car_name AS high_profit_model,

            (car.price - IFNULL(car_import.import_cost,0)) AS profit

        FROM car

        LEFT JOIN car_import
            ON car.id = car_import.car_id

        ORDER BY profit DESC

        LIMIT 1
    """)

         high_profit_data = cursor.fetchone()

         summary_data = [
        [
            'Total Profit',
            'High Profit Model',
            'Rows',
            'Period'
        ],
        [
            "Rs. {:,}".format(
                int(profit_data['total_profit'] or 0)
            ),

            high_profit_data['high_profit_model']
            if high_profit_data else 'N/A',

            str(profit_data['total_rows'] or 0),

            'Monthly'
        ]
    ]
    # =====================================
    # BRAND SALES ANALYTICS
    # =====================================

    elif title == "Brand-wise Sales Analytics":

        cursor.execute("""
            SELECT
                brand.brand_name AS top_brand,

                COUNT(booking.booking_id) AS total_bookings,

                SUM(car.price) AS total_revenue

            FROM booking

            JOIN car
                ON booking.car_id = car.id

            JOIN brand
                ON car.brand_id = brand.id

            GROUP BY brand.brand_name

            ORDER BY total_bookings DESC

            LIMIT 1
        """)

        top_brand_data = cursor.fetchone()

        cursor.execute("""
            SELECT COUNT(*) AS total_brands
            FROM brand
        """)

        brand_count = cursor.fetchone()

        cursor.execute("""
            SELECT COUNT(*) AS total_bookings
            FROM booking
        """)

        booking_count = cursor.fetchone()

        summary_data = [
            [
                'Top Brand',
                'Total Brands',
                'Total Bookings',
                'Total Revenue'
            ],
            [
                top_brand_data['top_brand']
                if top_brand_data else 'N/A',

                str(brand_count['total_brands'] or 0),

                str(booking_count['total_bookings'] or 0),

                "Rs. {:,}".format(
                    int(top_brand_data['total_revenue'] or 0)
                ) if top_brand_data else "Rs. 0"
            ]
        ]

    # =====================================
    # MONTHLY REVENUE DASHBOARD
    # =====================================

    elif title == "Monthly Revenue Dashboard":

        cursor.execute("""
            SELECT
                SUM(amount) AS total_revenue,

                COUNT(payment_id) AS total_payments,

                YEAR(MAX(payment_date)) AS report_year

            FROM payment
        """)

        revenue_data = cursor.fetchone()

        cursor.execute("""
            SELECT
                DATE_FORMAT(payment_date, '%M %Y') AS best_month,

                SUM(amount) AS month_revenue

            FROM payment

            GROUP BY
                YEAR(payment_date),
                MONTH(payment_date),
                DATE_FORMAT(payment_date, '%M %Y')

            ORDER BY month_revenue DESC

            LIMIT 1
        """)

        best_month_data = cursor.fetchone()

        summary_data = [
            [
                'Total Revenue',
                'Best Month',
                'Total Payments',
                'Year'
            ],
            [
                "Rs. {:,}".format(
                    int(revenue_data['total_revenue'] or 0)
                ),

                best_month_data['best_month']
                if best_month_data else 'N/A',

                str(revenue_data['total_payments'] or 0),

                str(revenue_data['report_year'] or 0)
            ]
        ]

    # =====================================
    # DEFAULT
    # =====================================

    else:

        summary_data = [
            [
                'Report',
                'Rows',
                'Generated',
                'System'
            ],
            [
                title,
                str(len(table_data)-1),
                datetime.now().strftime("%d-%m-%Y"),
                'Car Showroom'
            ]
        ]

    cursor.close()

    # =========================
    # SUMMARY TABLE DESIGN
    # =========================

    summary_table = Table(
        summary_data,
        colWidths=[90,90,90,90]
    )

    summary_table.setStyle(TableStyle([

        ('BACKGROUND', (0,0), (-1,0),
         colors.HexColor('#0b1c5c')),

        ('TEXTCOLOR', (0,0), (-1,0),
         colors.white),

        ('FONTNAME', (0,0), (-1,0),
         'Helvetica-Bold'),

        ('FONTSIZE', (0,0), (-1,0),
         10),

        ('BACKGROUND', (0,1), (-1,-1),
         colors.HexColor('#edf3ef')),

        ('TEXTCOLOR', (0,1), (-1,-1),
         colors.black),

        ('ALIGN', (0,0), (-1,-1),
         'CENTER'),

        ('GRID', (0,0), (-1,-1),
         1, colors.grey),

        ('TOPPADDING', (0,0), (-1,-1),
         10),

        ('BOTTOMPADDING', (0,0), (-1,-1),
         10),
    ]))

    elements.append(summary_table)

    elements.append(Spacer(1, 25))

    # =========================
    # MAIN TABLE
    # =========================

    page_width = landscape(letter)[0] - 40
    column_count = len(table_data[0])
    col_width = page_width / column_count

    table = Table(
    table_data,

    colWidths=[
        55,   # ID
        95,   # Car
        80,   # Brand
        110,  # Supplier
        55,   # Qty
        85,   # Import Cost
        85,   # Total Cost
        80,   # Date
        70    # Status
    ],

    repeatRows=1
)

    table.setStyle(TableStyle([

        ('BACKGROUND', (0,0), (-1,0),
         colors.HexColor('#17324a')),

        ('TEXTCOLOR', (0,0), (-1,0),
         colors.white),

        ('FONTNAME', (0,0), (-1,0),
         'Helvetica-Bold'),

        ('FONTSIZE', (0,0), (-1,0),
         10),

        ('GRID', (0,0), (-1,-1),
         0.7, colors.grey),

        ('ROWBACKGROUNDS', (0,1), (-1,-1), [
            colors.HexColor('#f9f9f9'),
            colors.HexColor('#ececec')
        ]),

        ('TOPPADDING', (0,0), (-1,-1),
         7),

        ('BOTTOMPADDING', (0,0), (-1,-1),
         7),
    ]))

    elements.append(table)

    # =========================
    # FOOTER
    # =========================

    elements.append(Spacer(1, 20))

    footer_style = ParagraphStyle(
        'footer',
        fontSize=9,
        alignment=1,
        textColor=colors.grey
    )

    footer = Paragraph(
        "Generated by Car Showroom Management System",
        footer_style
    )

    elements.append(footer)

    doc.build(elements)

    pdf = buffer.getvalue()

    buffer.close()

    return pdf


def pdf_response(title, table_data, filename, mode='download', subtitle=""):

    pdf = generate_pdf(
        title,
        table_data,
        subtitle
    )

    response = make_response(pdf)

    response.headers['Content-Type'] = 'application/pdf'

    if mode == 'view':

        response.headers['Content-Disposition'] = \
            f'inline; filename={filename}'

    else:

        response.headers['Content-Disposition'] = \
            f'attachment; filename={filename}'

    return response

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute('SELECT * FROM users WHERE email=%s', (email,))
        user = cursor.fetchone()
        cursor.close()

        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['user_name'] = user['user_name']
            session['user_email'] = user['email']
            return redirect('/')

        flash('Invalid email or password', 'danger')

    return render_template('login.html')



@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('user_name', None)
    session.pop('user_email', None)
    return redirect('/')


@app.route('/profile')
def profile():
    if 'user_id' not in session:
        return redirect('/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute('SELECT * FROM users WHERE id=%s', (session['user_id'],))
    user = cursor.fetchone()

    cursor.execute("""
        SELECT enquiry.*, car.car_name
        FROM enquiry
        JOIN car ON enquiry.car_id = car.id
        WHERE enquiry.user_email = %s
        ORDER BY enquiry.id DESC
    """, (user['email'],))
    enquiries = cursor.fetchall()

    cursor.execute("""
    SELECT 
        booking.booking_id AS id,
        booking.booking_status AS status,
        booking.preferred_date,
        car.car_name,
        car.price
    FROM booking
    JOIN car ON booking.car_id = car.id
    WHERE booking.user_id = %s
    ORDER BY booking.booking_id DESC
    """, (session['user_id'],))
    bookings = cursor.fetchall()

    cursor.close()

    return render_template(
        'profile.html',
        user=user,
        enquiries=enquiries,
        bookings=bookings
    )


@app.route('/edit-profile', methods=['GET', 'POST'])
def edit_profile():
    if 'user_id' not in session:
        return redirect('/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')

        cursor.execute(
            'UPDATE users SET user_name=%s, email=%s WHERE id=%s',
            (name, email, session['user_id']),
        )
        mysql.connection.commit()
        cursor.close()

        session['user_name'] = name
        session['user_email'] = email
        flash('Profile updated successfully!', 'success')
        return redirect('/profile')

    cursor.execute('SELECT * FROM users WHERE id=%s', (session['user_id'],))
    user = cursor.fetchone()
    cursor.close()

    return render_template('edit_profile.html', user=user)

@app.route('/enquiry/<int:id>', methods=['GET', 'POST'])
def enquiry(id):

    if 'user_id' not in session:
        return redirect('/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # Get logged-in user
    cursor.execute(
        "SELECT * FROM users WHERE id=%s",
        (session['user_id'],)
    )
    user = cursor.fetchone()

    if not user:
        cursor.close()
        session.clear()
        return redirect('/login')

    # Get car details
    cursor.execute(
        "SELECT * FROM car WHERE id=%s",
        (id,)
    )
    car = cursor.fetchone()

    if not car:
        cursor.close()
        flash("Car not found!", "danger")
        return redirect('/cars')

    if request.method == 'POST':

        message = request.form.get('message')

        if not message:
            flash("Please enter your enquiry message.", "danger")
            return redirect('/enquiry/' + str(id))

        cursor.execute("""
            INSERT INTO enquiry
            (car_id, user_name, user_email, user_mobile, message, status)
            VALUES (%s, %s, %s, %s, %s, 'Pending')
        """, (
            id,
            user['user_name'],
            user['email'],
            user['mobile'],
            message
        ))

        mysql.connection.commit()
        cursor.close()

        flash("Enquiry sent successfully!", "success")
        return redirect(request.referrer)

    cursor.close()

    return render_template(
        'enquiry.html',
        car=car,
        user=user
    )


@app.route('/feedback/<int:booking_id>', methods=['GET', 'POST'])
def feedback(booking_id):

    if 'user_id' not in session:
        return redirect('/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT 
            booking.booking_id,
            booking.user_id,
            booking.car_id,
            booking.booking_status,
            car.car_name
        FROM booking
        JOIN car ON booking.car_id = car.id
        WHERE booking.booking_id=%s
        AND booking.user_id=%s
    """, (booking_id, session['user_id']))

    booking = cursor.fetchone()

    if not booking:
        flash("Booking not found", "danger")
        return redirect('/profile')

    if booking['booking_status'] != 'Delivered':
        flash("Feedback allowed only after car delivery", "warning")
        return redirect('/profile')

    if request.method == 'POST':
        rating = request.form['rating']
        review_title = request.form['review_title']
        message = request.form['message']

        cursor.execute("""
            INSERT INTO feedback
            (booking_id, user_id, car_id, rating, review_title, message, feedback_status)
            VALUES (%s,%s,%s,%s,%s,%s,'Pending')
        """, (
            booking_id,
            session['user_id'],
            booking['car_id'],
            rating,
            review_title,
            message
        ))

        mysql.connection.commit()
        cursor.close()

        flash("Feedback submitted successfully!", "success")
        return redirect('/profile')

    cursor.close()
    return render_template('feedback.html', booking=booking)

@app.route('/book/<int:car_id>', methods=['POST'])
def book_car(car_id):
    if 'user_id' not in session:
        return redirect('/login')

    user_id = session['user_id']

    cur = mysql.connection.cursor()
    cur.execute("""
        INSERT INTO booking(user_id, car_id, status)
        VALUES(%s, %s, 'Pending')
    """, (user_id, car_id))
    mysql.connection.commit()

    return redirect('/my-bookings')

@app.route('/payment/<int:booking_id>', methods=['GET', 'POST'])
def payment(booking_id):
    if 'user_id' not in session:
        return redirect('/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT booking.*, car.car_name, car.price
        FROM booking
        JOIN car ON booking.car_id = car.id
        WHERE booking.booking_id=%s
    """, (booking_id,))
    booking = cursor.fetchone()

    if request.method == 'POST':
        amount = request.form['amount']
        payment_method = request.form['payment_method']
        transaction_id = request.form['transaction_id']
        payment_date = request.form['payment_date']
        billing_notes = request.form.get('billing_notes')

        screenshot = request.files.get('payment_screenshot')
        screenshot_name = None

        if screenshot and screenshot.filename:
            screenshot_name = secure_filename(screenshot.filename)
            screenshot.save(os.path.join(app.config['UPLOAD_FOLDER'], screenshot_name))

        cursor.execute("""
            INSERT INTO payment
            (booking_id, amount, payment_method, transaction_id, payment_screenshot, payment_status, payment_date)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (
            booking_id,
            amount,
            payment_method,
            transaction_id,
            screenshot_name,
            'Paid',
            payment_date
        ))

        cursor.execute("""
            UPDATE booking SET booking_status='Confirmed'
            WHERE booking_id=%s
        """, (booking_id,))

        mysql.connection.commit()
        Timer(
    300,
    send_delivery_mail_later,
    args=[
        booking['email'],
        booking['full_name'],
        booking['car_name'],
        booking_id
    ]
).start()
        cursor.close()

        flash('Payment completed successfully!', 'success')
        return redirect('/profile')

    cursor.close()
    return render_template('payment.html', booking=booking)

@app.route('/')
def index():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    category = request.args.get('category', 'SUV')

    cursor.execute('SELECT * FROM car WHERE category=%s ORDER BY id DESC LIMIT 4', (category,))
    category_cars = cursor.fetchall()

    cursor.execute('SELECT * FROM car ORDER BY id DESC LIMIT 6')
    latest_cars = cursor.fetchall()
    cursor.close()

    return render_template(
        'index.html',
        cars=latest_cars,
        category_cars=category_cars,
        category=category,
    )

# =========================
# TEST DRIVE PAGE
# =========================
@app.route('/test-drive', methods=['GET', 'POST'])
def test_drive():

    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        mobile = request.form.get('mobile')
        message = request.form.get('message')

        cursor = mysql.connection.cursor()
        cursor.execute("""
            INSERT INTO test_drive (name, email, mobile, message, status)
            VALUES (%s, %s, %s, %s, 'Pending')
        """, (name, email, mobile, message))

        mysql.connection.commit()
        cursor.close()

        flash("Test drive request submitted successfully!", "success")
        return redirect(url_for('test_drive'))

    return render_template('test_drive.html')


@app.route('/cars')
def car_list():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT car.*, brand.brand_name
        FROM car
        JOIN brand ON car.brand_id = brand.id
        ORDER BY brand.brand_name ASC, car.id DESC
    """)
    all_cars = cursor.fetchall()

    cursor.execute("SELECT * FROM brand ORDER BY brand_name ASC")
    brands = cursor.fetchall()

    for brand in brands:
        brand['cars'] = [
            car for car in all_cars
            if car['brand_id'] == brand['id']
        ]

    cursor.close()

    return render_template(
        "car_list.html",
        cars=all_cars,
        brands=brands
    )


@app.route('/car/<int:id>')
def car_details(id):

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # CAR DETAILS
    cursor.execute(
        "SELECT * FROM car WHERE id=%s",
        (id,)
    )

    car = cursor.fetchone()

    # APPROVED FEEDBACKS
    cursor.execute("""
        SELECT feedback.*, users.user_name
        FROM feedback
        JOIN users
        ON feedback.user_id = users.id
        WHERE feedback.car_id=%s
        AND feedback.feedback_status='Approved'
        ORDER BY feedback.id DESC
    """, (id,))

    reviews = cursor.fetchall()

    cursor.close()

    return render_template(
        'car_details.html',
        car=car,
        reviews=reviews
    )

@app.route('/company')
def company():

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT * FROM brand
        ORDER BY brand_name ASC
    """)

    brands = cursor.fetchall()

    cursor.close()

    return render_template('company.html', brands=brands)



@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/contact')
def contact():
    return render_template('contact.html')


@app.route('/wishlist')
def wishlist():
    if 'user_id' not in session:
        return redirect('/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute(
        """
        SELECT car.*
        FROM wishlist
        JOIN car ON car.id = wishlist.car_id
        WHERE wishlist.user_id=%s
        ORDER BY wishlist.id DESC
        """,
        (session['user_id'],),
    )
    data = cursor.fetchall()
    cursor.close()
    return render_template('wishlist.html', wishlist=data)


@app.route('/add-wishlist/<int:id>')
def add_wishlist(id):
    if 'user_id' not in session:
        return redirect('/login')

    cursor = mysql.connection.cursor()
    cursor.execute(
        'INSERT INTO wishlist(user_id, car_id) VALUES(%s,%s)',
        (session['user_id'], id),
    )
    mysql.connection.commit()
    cursor.close()
    return redirect('/cars')


@app.route('/remove-wishlist/<int:id>')
def remove_wishlist(id):
    if 'user_id' not in session:
        return redirect('/login')

    cursor = mysql.connection.cursor()
    cursor.execute(
        'DELETE FROM wishlist WHERE user_id=%s AND car_id=%s',
        (session['user_id'], id),
    )
    mysql.connection.commit()
    cursor.close()
    return redirect('/wishlist')

@app.route('/booking/<int:id>', methods=['GET', 'POST'])
def booking(id):
    if 'user_id' not in session:
        flash('Please login first', 'danger')
        return redirect('/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("SELECT * FROM car WHERE id=%s", (id,))
    car = cursor.fetchone()

    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        mobile = request.form.get('mobile')
        preferred_date = request.form.get('preferred_date')
        message = request.form.get('message')

        cursor.execute("""
            INSERT INTO booking
            (car_id, user_id, user_name, user_email, user_mobile, preferred_date, message, status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,'Pending')
        """, (
            id,
            session['user_id'],
            name,
            email,
            mobile,
            preferred_date,
            message
        ))

        mysql.connection.commit()
        cursor.close()

        flash('Booking request sent successfully!', 'success')
        return redirect('/booking/' + str(id))

    cursor.close()
    return render_template('booking.html', car=car)



# =========================
# ADMIN ROUTES
# =========================
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute('SELECT * FROM admin WHERE email=%s', (email,))
        admin = cursor.fetchone()
        cursor.close()

        if admin and check_password_hash(admin['password'], password):
            session['admin_id'] = admin['id']
            session['admin_name'] = admin['name']
            session['role'] = admin['role']

            if admin['role'] == 'admin':
                return redirect('/admin/dashboard')
            elif admin['role'] == 'sales':
                return redirect('/sales/dashboard')

        flash('Email or Password Incorrect', 'danger')

    return render_template('admin/login.html')
def admin_only():
    if 'admin_id' not in session:
        return redirect('/admin/login')

    if session.get('role') != 'admin':
        return redirect('/sales/dashboard')


def sales_only():
    if 'admin_id' not in session:
        return redirect('/admin/login')

    if session.get('role') != 'sales':
        return redirect('/admin/dashboard')

@app.route('/admin/logout')
def admin_logout():

    session.pop('admin_id', None)
    session.pop('admin_name', None)
    session.pop('role', None)

    flash("logged out successfully!", "success")

    return redirect(url_for('index'))


@app.route('/admin/dashboard')
def admin_dashboard():
    check = admin_only()
    if check:
        return check
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor()
    cursor.execute('SELECT COUNT(*) FROM brand')
    total_brands = cursor.fetchone()[0]

    cursor.execute('SELECT COUNT(*) FROM car')
    total_cars = cursor.fetchone()[0]

    cursor.execute('SELECT COUNT(*) FROM users')
    total_users = cursor.fetchone()[0]

    cursor.execute('SELECT COUNT(*) FROM enquiry')
    total_enquiry = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM enquiry WHERE status='Answered'")
    answered_enquiry = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM enquiry WHERE status='Pending'")
    unanswered_enquiry = cursor.fetchone()[0]
    cursor.close()

    return render_template(
        'admin/dashboard.html',
        admin_name=session.get('admin_name'),
        total_brands=total_brands,
        total_cars=total_cars,
        total_users=total_users,
        total_enquiry=total_enquiry,
        answered_enquiry=answered_enquiry,
        unanswered_enquiry=unanswered_enquiry,
    )

@app.route('/sales/dashboard')
def sales_dashboard():
    check = sales_only()
    if check:
        return check

    cursor = mysql.connection.cursor()

    cursor.execute('SELECT COUNT(*) FROM enquiry')
    total_enquiry = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM enquiry WHERE status='Answered'")
    answered_enquiry = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM enquiry WHERE status='Pending'")
    unanswered_enquiry = cursor.fetchone()[0]

    cursor.execute('SELECT COUNT(*) FROM test_drive')
    total_test_drive = cursor.fetchone()[0]

    cursor.execute('SELECT COUNT(*) FROM booking')
    total_booking = cursor.fetchone()[0]

    cursor.close()

    return render_template(
        'sales/dashboard.html',
        total_enquiry=total_enquiry,
        answered_enquiry=answered_enquiry,
        unanswered_enquiry=unanswered_enquiry,
        total_test_drive=total_test_drive,
        total_booking=total_booking
    )

@app.route('/sales/enquiry')
def sales_enquiry():
    check = sales_only()
    if check:
        return check
    return redirect('/sales/enquiry/search')


@app.route('/sales/reports')
def sales_reports():
    check = sales_only()
    if check:
        return check

    return render_template('sales/reports.html')


def create_sales_booking_table():

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT
            booking.booking_id,
            booking.full_name,
            booking.email,
            booking.mobile,
            booking.preferred_date,
            booking.booking_status,
            car.car_name
        FROM booking
        JOIN car ON booking.car_id = car.id
        ORDER BY booking.booking_id DESC
    """)

    bookings = cursor.fetchall()
    cursor.close()

    table_data = [[
        'Booking ID',
        'Customer',
        'Email',
        'Mobile',
        'Car',
        'Date',
        'Status'
    ]]

    for b in bookings:
        table_data.append([
            b['booking_id'],
            b['full_name'],
            b['email'],
            b['mobile'],
            b['car_name'],
            str(b['preferred_date']),
            b['booking_status']
        ])

    return table_data


@app.route('/sales/report/booking/view')
def sales_booking_report_view():

    check = sales_only()
    if check:
        return check

    table_data = create_sales_booking_table()

    return pdf_response(
        "Sales Staff Booking Report",
        table_data,
        "sales_booking_report.pdf",
        "view"
    )


@app.route('/sales/report/booking')
def sales_booking_report_download():

    check = sales_only()
    if check:
        return check

    table_data = create_sales_booking_table()

    return pdf_response(
        "Sales Staff Booking Report",
        table_data,
        "sales_booking_report.pdf",
        "download"
    )

@app.route('/sales/report/enquiry/view')
def sales_enquiry_report_view():

    check = sales_only()
    if check:
        return check

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT enquiry.*, car.car_name
        FROM enquiry
        JOIN car ON enquiry.car_id = car.id
        ORDER BY enquiry.id DESC
    """)

    enquiries = cursor.fetchall()
    cursor.close()

    table_data = [['ID', 'Customer', 'Email', 'Car', 'Status']]

    for e in enquiries:
        table_data.append([
            e['id'],
            e['user_name'],
            e['user_email'],
            e['car_name'],
            e['status']
        ])

    return pdf_response("Enquiry Report", table_data, "enquiry_report.pdf", "view")


@app.route('/sales/report/enquiry')
def sales_enquiry_report_download():

    check = sales_only()
    if check:
        return check

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT enquiry.*, car.car_name
        FROM enquiry
        JOIN car ON enquiry.car_id = car.id
        ORDER BY enquiry.id DESC
    """)

    enquiries = cursor.fetchall()
    cursor.close()

    table_data = [['ID', 'Customer', 'Email', 'Car', 'Status']]

    for e in enquiries:
        table_data.append([
            e['id'],
            e['user_name'],
            e['user_email'],
            e['car_name'],
            e['status']
        ])

    return pdf_response("Enquiry Report", table_data, "enquiry_report.pdf", "download")

@app.route('/sales/report/test-drive/view')
def sales_test_drive_report_view():
    check = sales_only()
    if check:
        return check

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM test_drive ORDER BY id DESC")
    data = cursor.fetchall()
    cursor.close()

    table_data = [['ID', 'Name', 'Email', 'Mobile', 'Status']]

    for r in data:
        table_data.append([
            r['payment_id'],
            r['name'],
            r['email'],
            r['mobile'],
            r['status']
        ])

    return pdf_response("Test Drive Report", table_data, "test_drive_report.pdf", "view")


@app.route('/sales/report/test-drive')
def sales_test_drive_report_download():
    check = sales_only()
    if check:
        return check

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM test_drive ORDER BY id DESC")
    data = cursor.fetchall()
    cursor.close()

    table_data = [['ID', 'Name', 'Email', 'Mobile', 'Status']]

    for r in data:
        table_data.append([
            r['payment_id'],
            r['name'],
            r['email'],
            r['mobile'],
            r['status']
        ])

    return pdf_response("Test Drive Report", table_data, "test_drive_report.pdf", "download")

@app.route('/sales/report/customers/view')
def sales_customer_report_view():
    check = sales_only()
    if check:
        return check

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT id, user_name, email, mobile FROM users ORDER BY id DESC")
    data = cursor.fetchall()
    cursor.close()

    table_data = [['ID', 'Name', 'Email', 'Mobile']]

    for u in data:
        table_data.append([
            u['id'],
            u['user_name'],
            u['email'],
            u['mobile']
        ])

    return pdf_response("Customer Report", table_data, "customer_report.pdf", "view")


@app.route('/sales/report/customers')
def sales_customer_report_download():
    check = sales_only()
    if check:
        return check

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT id, user_name, email, mobile FROM users ORDER BY id DESC")
    data = cursor.fetchall()
    cursor.close()

    table_data = [['ID', 'Name', 'Email', 'Mobile']]

    for u in data:
        table_data.append([
            u['id'],
            u['user_name'],
            u['email'],
            u['mobile']
        ])

    return pdf_response("Customer Report", table_data, "customer_report.pdf", "download")

@app.route('/sales/report/summary/view')
def sales_summary_report_view():
    check = sales_only()
    if check:
        return check

    cursor = mysql.connection.cursor()

    cursor.execute("SELECT COUNT(*) FROM enquiry")
    total_enquiry = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM booking")
    total_booking = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM test_drive")
    total_test_drive = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM users")
    total_customers = cursor.fetchone()[0]

    cursor.close()

    table_data = [
        ['Report Item', 'Total Count'],
        ['Total Enquiries', total_enquiry],
        ['Total Bookings', total_booking],
        ['Total Test Drive Requests', total_test_drive],
        ['Total Customers', total_customers]
    ]

    return pdf_response("Sales Summary Report", table_data, "sales_summary_report.pdf", "view")


@app.route('/sales/report/summary')
def sales_summary_report_download():
    check = sales_only()
    if check:
        return check

    cursor = mysql.connection.cursor()

    cursor.execute("SELECT COUNT(*) FROM enquiry")
    total_enquiry = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM booking")
    total_booking = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM test_drive")
    total_test_drive = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM users")
    total_customers = cursor.fetchone()[0]

    cursor.close()

    table_data = [
        ['Report Item', 'Total Count'],
        ['Total Enquiries', total_enquiry],
        ['Total Bookings', total_booking],
        ['Total Test Drive Requests', total_test_drive],
        ['Total Customers', total_customers]
    ]

    return pdf_response("Sales Summary Report", table_data, "sales_summary_report.pdf", "download")


@app.route('/sales/payment')
def sales_payment():
    check = sales_only()
    if check:
        return check
    return redirect('/sales/booking')


@app.route('/sales/customers')
def sales_customers():
    check = sales_only()
    if check:
        return check

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""
        SELECT id, user_name, email, mobile
        FROM users
        ORDER BY id DESC
    """)
    customers = cursor.fetchall()
    cursor.close()

    return render_template('sales/customers.html', customers=customers)




@app.route('/admin/brand/add', methods=['GET', 'POST'])
def add_brand():
    if 'admin_id' not in session:
        return redirect('/admin/login')

    if request.method == 'POST':
        brand_name = request.form.get('brand_name')
        description = request.form.get('description')
        logo_filename = save_uploaded_file(request.files.get('logo'))

        cursor = mysql.connection.cursor()
        cursor.execute(
            'INSERT INTO brand (brand_name, description, logo) VALUES (%s, %s, %s)',
            (brand_name, description, logo_filename),
        )
        mysql.connection.commit()
        cursor.close()

        flash('Brand added successfully!', 'success')
        return redirect('/admin/brand/manage')

    return render_template('admin/brand/add_brand.html')


@app.route('/admin/brand/manage')
def manage_brand():
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute('SELECT * FROM brand ORDER BY id DESC')
    brands = cursor.fetchall()
    cursor.close()
    return render_template('admin/brand/manage_brand.html', brands=brands)


@app.route('/admin/brand/delete/<int:id>')
def delete_brand(id):
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor()
    cursor.execute('DELETE FROM brand WHERE id=%s', (id,))
    mysql.connection.commit()
    cursor.close()
    flash('Brand deleted successfully!', 'danger')
    return redirect('/admin/brand/manage')


@app.route('/admin/brand/edit/<int:id>', methods=['GET', 'POST'])
def edit_brand(id):
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute('SELECT * FROM brand WHERE id=%s', (id,))
    brand = cursor.fetchone()

    if not brand:
        cursor.close()
        flash('Brand not found!', 'danger')
        return redirect('/admin/brand/manage')

    if request.method == 'POST':
        brand_name = request.form.get('brand_name')
        description = request.form.get('description')
        logo_filename = save_uploaded_file(request.files.get('logo'))

        if logo_filename:
            cursor.execute(
                'UPDATE brand SET brand_name=%s, description=%s, logo=%s WHERE id=%s',
                (brand_name, description, logo_filename, id),
            )
        else:
            cursor.execute(
                'UPDATE brand SET brand_name=%s, description=%s WHERE id=%s',
                (brand_name, description, id),
            )

        mysql.connection.commit()
        cursor.close()
        flash('Brand updated successfully!', 'success')
        return redirect('/admin/brand/manage')

    cursor.close()
    return render_template('admin/brand/edit_brand.html', brand=brand)


@app.route('/admin/car/add', methods=['GET', 'POST'])
def add_car():
    check = admin_only()
    if check:
        return check
    
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute('SELECT * FROM brand')
    brands = cursor.fetchall()

    if request.method == 'POST':
        form = request.form

        featured_image = save_uploaded_file(request.files.get('featured_image'))
        car_image1 = save_uploaded_file(request.files.get('car_image1'))
        car_image2 = save_uploaded_file(request.files.get('car_image2'))
        car_image3 = save_uploaded_file(request.files.get('car_image3'))
        car_image4 = save_uploaded_file(request.files.get('car_image4'))

        category = form.get('category')
        car_type = category
        price = clean_price(form.get('price'))

        cursor.execute(
            """
            INSERT INTO car (
                brand_id, car_name, featured_image,
                car_image1, car_image2, car_image3, car_image4,
                car_type, category, body_color, model_year, body_type,
                price, car_number, car_length, car_width, car_height,
                seating_capacity, fuel_type, displacement,
                max_power, max_torque, mileage, transmission,
                no_of_gear, air_condition, power_window,
                center_locking, abs, air_bags,
                front_type, rear_type, description,
                fuel_capacity, boot_space, fog_lamp, engine_display
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            (
                form.get('brand_id'), form.get('car_name'), featured_image,
                car_image1, car_image2, car_image3, car_image4,
                car_type, category, form.get('body_color'), form.get('model_year'), form.get('body_type'),
                price, form.get('car_number'), form.get('car_length'), form.get('car_width'), form.get('car_height'),
                form.get('seating_capacity'), form.get('fuel_type'), form.get('displacement'),
                form.get('max_power'), form.get('max_torque'), form.get('mileage'), form.get('transmission'),
                form.get('no_of_gear'), form.get('air_condition', 'No'), form.get('power_window', 'No'),
                form.get('center_locking', 'No'), form.get('abs', 'No'), form.get('air_bags', 'No'),
                form.get('front_type'), form.get('rear_type'), form.get('description'),
                form.get('fuel_capacity'), form.get('boot_space'), form.get('fog_lamp', 'No'), form.get('engine_display'),
            ),
        )
        mysql.connection.commit()
        cursor.close()

        flash('Car Added Successfully!', 'success')
        return redirect('/admin/car/manage')

    cursor.close()
    return render_template('admin/car/add_car.html', brands=brands)


@app.route('/admin/car/manage')
def manage_car():
    check = admin_only()
    if check:
        return check

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute(
        """
        SELECT car.*, brand.brand_name
        FROM car
        JOIN brand ON car.brand_id = brand.id
        ORDER BY car.id DESC
        """
    )
    car_rows = cursor.fetchall()
    cursor.close()
    return render_template('admin/car/manage_car.html', cars=car_rows)


@app.route('/admin/car/delete/<int:id>', methods=['POST', 'GET'])
def delete_car(id):
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor()
    cursor.execute('DELETE FROM car WHERE id=%s', (id,))
    mysql.connection.commit()
    cursor.close()
    flash('Car Deleted Successfully!', 'danger')
    return redirect('/admin/car/manage')


@app.route('/admin/car/edit/<int:id>', methods=['GET', 'POST'])
def edit_car(id):
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute('SELECT * FROM car WHERE id=%s', (id,))
    car = cursor.fetchone()
    cursor.execute('SELECT * FROM brand')
    brands = cursor.fetchall()

    if not car:
        cursor.close()
        flash('Car not found!', 'danger')
        return redirect('/admin/car/manage')

    if request.method == 'POST':
        form = request.form

        def update_image(field):
            new_filename = save_uploaded_file(request.files.get(field))
            return new_filename or car.get(field)

        price = clean_price(form.get('price'))
        category = form.get('category')
        car_type = category

        cursor.execute(
            """
            UPDATE car SET
                brand_id=%s, car_name=%s, featured_image=%s,
                car_image1=%s, car_image2=%s, car_image3=%s, car_image4=%s,
                car_type=%s, category=%s, body_color=%s, model_year=%s, body_type=%s,
                price=%s, car_number=%s, car_length=%s, car_width=%s, car_height=%s,
                seating_capacity=%s, fuel_type=%s, displacement=%s,
                max_power=%s, max_torque=%s, mileage=%s, transmission=%s,
                no_of_gear=%s, air_condition=%s, power_window=%s,
                center_locking=%s, abs=%s, air_bags=%s,
                front_type=%s, rear_type=%s, description=%s,
                fuel_capacity=%s, boot_space=%s, fog_lamp=%s, engine_display=%s
            WHERE id=%s
            """,
            (
                form.get('brand_id'), form.get('car_name'), update_image('featured_image'),
                update_image('car_image1'), update_image('car_image2'), update_image('car_image3'), update_image('car_image4'),
                car_type, category, form.get('body_color'), form.get('model_year'), form.get('body_type'),
                price, form.get('car_number'), form.get('car_length'), form.get('car_width'), form.get('car_height'),
                form.get('seating_capacity'), form.get('fuel_type'), form.get('displacement'),
                form.get('max_power'), form.get('max_torque'), form.get('mileage'), form.get('transmission'),
                form.get('no_of_gear'), form.get('air_condition', 'No'), form.get('power_window', 'No'),
                form.get('center_locking', 'No'), form.get('abs', 'No'), form.get('air_bags', 'No'),
                form.get('front_type'), form.get('rear_type'), form.get('description'),
                form.get('fuel_capacity'), form.get('boot_space'), form.get('fog_lamp', 'No'), form.get('engine_display'),
                id,
            ),
        )
        mysql.connection.commit()
        cursor.close()
        flash('Car Updated Successfully!', 'success')
        return redirect('/admin/car/manage')

    cursor.close()
    return render_template('admin/car/edit_car.html', car=car, brands=brands)

@app.route('/admin/users')
def admin_users():
    check = admin_only()
    if check:
        return check

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""
        SELECT id, user_name, email, mobile
        FROM users
        ORDER BY id DESC
    """)
    users = cursor.fetchall()
    cursor.close()

    return render_template('admin/users.html', users=users)

@app.route('/admin/staff')
def admin_staff():
    check = admin_only()
    if check:
        return check

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""
        SELECT id, name, email, role
        FROM admin
        WHERE role='sales'
        ORDER BY id DESC
    """)
    staff = cursor.fetchall()
    cursor.close()

    return render_template('admin/staff.html', staff=staff)


# ============================================
# MONTHLY SALES REPORT
# ============================================

def create_monthly_sales_report_table():

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT
            booking.booking_id,
            booking.full_name,
            car.car_name,
            booking.preferred_date,
            car.price,
            booking.booking_status
        FROM booking
        JOIN car ON booking.car_id = car.id
        ORDER BY booking.booking_id DESC
    """)

    rows = cursor.fetchall()
    cursor.close()

    table_data = [[
        'Sale ID',
        'Customer',
        'Car',
        'Sales Staff',
        'Booking Date',
        'Price',
        'Status'
    ]]

    for r in rows:
        table_data.append([
            r['booking_id'],
            r['full_name'],
            r['car_name'],
            'Sales Staff',
            str(r['preferred_date']),
            "Rs. {:,}".format(int(r['price'])),
            r['booking_status']
        ])

    return table_data

@app.route('/admin/report/sales/view')
def admin_sales_report_view():

    check = admin_only()
    if check:
        return check

    pdf = generate_pdf(
        "Monthly Sales Report",
        create_monthly_sales_report_table(),
        "Car Showroom Management System - Sample PDF | Period: Jan 2026 to May 2026"
    )

    response = make_response(pdf)

    response.headers['Content-Type'] = 'application/pdf'

    response.headers['Content-Disposition'] = \
        'inline; filename=monthly_sales_report.pdf'

    return response


@app.route('/admin/report/sales')
def admin_sales_report_download():

    check = admin_only()
    if check:
        return check

    pdf = generate_pdf(
        "Monthly Sales Report",
        create_monthly_sales_report_table(),
        "Car Showroom Management System - Sample PDF | Period: Jan 2026 to May 2026"
    )

    response = make_response(pdf)

    response.headers['Content-Disposition'] = \
        'attachment; filename=monthly_sales_report.pdf'

    response.headers['Content-Type'] = 'application/pdf'

    return response


# ============================================
# MONTHLY BOOKING REPORT
# ============================================

def create_monthly_booking_report_table():

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT
            booking.booking_id,
            booking.full_name,
            booking.email,
            booking.mobile,
            car.car_name,
            booking.preferred_date,
            booking.booking_status

        FROM booking

        JOIN car
            ON booking.car_id = car.id

        ORDER BY booking.booking_id DESC
    """)

    rows = cursor.fetchall()
    cursor.close()

    table_data = [[
        'Booking ID',
        'Customer',
        'Email',
        'Mobile',
        'Car',
        'Preferred Date',
        'Status'
    ]]

    for r in rows:

        table_data.append([
            r['booking_id'],
            r['full_name'],
            r['email'],
            r['mobile'],
            r['car_name'],
            str(r['preferred_date']),
            r['booking_status']
        ])

    return table_data


@app.route('/admin/report/booking/view')
def admin_booking_report_view():

    check = admin_only()
    if check:
        return check

    pdf = generate_pdf(
        "Monthly Booking Report",
        create_monthly_booking_report_table(),
        "Detailed customer bookings with monthly tracking."
    )

    response = make_response(pdf)

    response.headers['Content-Disposition'] = \
        'inline; filename=monthly_booking_report.pdf'

    response.headers['Content-Type'] = 'application/pdf'

    return response


@app.route('/admin/report/booking')
def admin_booking_report_download():

    check = admin_only()
    if check:
        return check

    pdf = generate_pdf(
        "Monthly Booking Report",
        create_monthly_booking_report_table(),
        "Detailed customer bookings with monthly tracking."
    )

    response = make_response(pdf)

    response.headers['Content-Disposition'] = \
        'attachment; filename=monthly_booking_report.pdf'

    response.headers['Content-Type'] = 'application/pdf'

    return response


# ============================================
# MONTHLY PAYMENT REPORT
# ============================================

def create_monthly_payment_report_table():

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT
            payment.payment_id,
            booking.booking_id,
            booking.full_name,
            car.car_name,
            payment.amount,
            payment.payment_method,
            payment.payment_date,
            payment.payment_status

        FROM payment

        JOIN booking
            ON payment.booking_id = booking.booking_id

        JOIN car
            ON booking.car_id = car.id

        ORDER BY payment.payment_id DESC
    """)

    rows = cursor.fetchall()
    cursor.close()

    table_data = [[
        'Payment ID',
        'Booking ID',
        'Customer',
        'Car',
        'Amount',
        'Method',
        'Date',
        'Status'
    ]]

    for r in rows:

        table_data.append([
            r['payment_id'],
            r['booking_id'],
            r['full_name'],
            r['car_name'],
            "Rs. {:,}".format(int(r['amount'])),
            r['payment_method'],
            str(r['payment_date']),
            r['payment_status']
        ])

    return table_data


@app.route('/admin/report/payment/view')
def admin_payment_report_view():

    check = admin_only()
    if check:
        return check

    pdf = generate_pdf(
        "Monthly Payment Report",
        create_monthly_payment_report_table(),
        "Payment collections, methods and verification status."
    )

    response = make_response(pdf)

    response.headers['Content-Disposition'] = \
        'inline; filename=monthly_payment_report.pdf'

    response.headers['Content-Type'] = 'application/pdf'

    return response


@app.route('/admin/report/payment')
def admin_payment_report_download():

    check = admin_only()
    if check:
        return check

    pdf = generate_pdf(
        "Monthly Payment Report",
        create_monthly_payment_report_table(),
        "Payment collections, methods and verification status."
    )

    response = make_response(pdf)

    response.headers['Content-Disposition'] = \
        'attachment; filename=monthly_payment_report.pdf'

    response.headers['Content-Type'] = 'application/pdf'

    return response

# =========================
# ADMIN ADVANCED REPORTS
# =========================

@app.route('/admin/reports')
def admin_reports():
    check = admin_only()
    if check:
        return check

    return render_template('admin/reports.html')

# ============================================
# CAR STOCK REPORT
# ============================================

def create_stock_report_table():

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT
            brand.brand_name,
            car.car_name,
            car.category,
            car.model_year,
            car.body_color,
            car.price

        FROM car

        JOIN brand
            ON car.brand_id = brand.id

        ORDER BY brand.brand_name ASC
    """)

    rows = cursor.fetchall()

    cursor.close()

    table_data = [[
        'Brand',
        'Car',
        'Category',
        'Year',
        'Color',
        'Selling Price'
    ]]

    for r in rows:

        table_data.append([

            r['brand_name'],

            r['car_name'],

            r['category'],

            r['model_year'],

            r['body_color'],

            "Rs. {:,}".format(
                int(r['price'])
            ) if r['price'] else "Rs. 0"

        ])

    return table_data


@app.route('/admin/report/stock/view')
def admin_stock_report_view():

    check = admin_only()

    if check:
        return check

    pdf = generate_pdf(
        "Car Stock Report",
        create_stock_report_table(),
        "Current showroom vehicle inventory and stock availability."
    )

    response = make_response(pdf)

    response.headers['Content-Type'] = 'application/pdf'

    response.headers['Content-Disposition'] = \
        'inline; filename=stock_report.pdf'

    return response


@app.route('/admin/report/stock')
def admin_stock_report_download():

    check = admin_only()

    if check:
        return check

    pdf = generate_pdf(
        "Car Stock Report",
        create_stock_report_table(),
        "Current showroom vehicle inventory and stock availability."
    )

    response = make_response(pdf)

    response.headers['Content-Type'] = 'application/pdf'

    response.headers['Content-Disposition'] = \
        'attachment; filename=stock_report.pdf'

    return response






# 5. CAR IMPORT REPORT
def create_import_report_table():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT
            car_import.id,
            car.car_name,
            brand.brand_name,
            car_import.supplier_name,
            car_import.quantity,
            car_import.import_cost,
            car_import.total_cost,
            car_import.import_date,
            car_import.status
        FROM car_import
        JOIN car ON car_import.car_id = car.id
        JOIN brand ON car_import.brand_id = brand.id
        ORDER BY car_import.import_date DESC
    """)

    rows = cursor.fetchall()
    cursor.close()

    table_data = [['ID', 'Car', 'Brand', 'Supplier', 'Qty', 'Import Cost', 'Total Cost', 'Date', 'Status']]

    for r in rows:
        table_data.append([
            r['id'],
            r['car_name'],
            r['brand_name'],
            r['supplier_name'],
            r['quantity'],
            str(r['import_cost']),
            str(r['total_cost']),
            str(r['import_date']),
            r['status']
        ])

    return table_data


@app.route('/admin/report/import/view')
def admin_import_report_view():
    check = admin_only()
    if check:
        return check

    return pdf_response(
        "Monthly Car Import Report",
        create_import_report_table(),
        "car_import_report.pdf",
        "view"
    )


@app.route('/admin/report/import')
def admin_import_report_download():
    check = admin_only()
    if check:
        return check

    return pdf_response(
        "Monthly Car Import Report",
        create_import_report_table(),
        "car_import_report.pdf",
        "download"
    )


# 6. PROFIT ANALYSIS REPORT
def create_profit_report_table():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT
            car.car_name,
            brand.brand_name,
            car.price AS selling_price,
            IFNULL(car_import.import_cost, 0) AS import_cost,
            (car.price - IFNULL(car_import.import_cost, 0)) AS profit
        FROM car
        JOIN brand ON car.brand_id = brand.id
        LEFT JOIN car_import ON car.id = car_import.car_id
        ORDER BY profit DESC
    """)

    rows = cursor.fetchall()
    cursor.close()

    table_data = [['Car', 'Brand', 'Selling Price', 'Import Cost', 'Profit']]

    for r in rows:
        table_data.append([
            r['car_name'],
            r['brand_name'],
            str(r['selling_price']),
            str(r['import_cost']),
            str(r['profit'])
        ])

    return table_data


@app.route('/admin/report/profit/view')
def admin_profit_report_view():
    check = admin_only()
    if check:
        return check

    return pdf_response(
        "Profit Analysis Report",
        create_profit_report_table(),
        "profit_report.pdf",
        "view"
    )


@app.route('/admin/report/profit')
def admin_profit_report_download():
    check = admin_only()
    if check:
        return check

    return pdf_response(
        "Profit Analysis Report",
        create_profit_report_table(),
        "profit_report.pdf",
        "download"
    )


# 7. BRAND-WISE SALES ANALYTICS
def create_brand_sales_report_table():

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT
            brand.brand_name,

            COUNT(booking.booking_id) AS total_bookings,

            SUM(car.price) AS total_revenue,

            SUM(
                CASE
                    WHEN booking.booking_status = 'Delivered'
                    THEN 1
                    ELSE 0
                END
            ) AS delivered_sales

        FROM booking

        JOIN car
            ON booking.car_id = car.id

        JOIN brand
            ON car.brand_id = brand.id

        GROUP BY brand.brand_name

        ORDER BY total_bookings DESC
    """)

    rows = cursor.fetchall()

    cursor.close()

    # =========================
    # MAIN TABLE
    # =========================

    table_data = [[
        'Brand',
        'Total Bookings',
        'Total Revenue',
        'Delivered Sales'
    ]]

    for r in rows:

        revenue = "Rs. {:,}".format(
            int(r['total_revenue'])
        ) if r['total_revenue'] else "Rs. 0"

        table_data.append([

            r['brand_name'],

            r['total_bookings'],

            revenue,

            r['delivered_sales']

        ])

    return table_data

@app.route('/admin/report/brand-sales/view')
def admin_brand_sales_report_view():

    check = admin_only()

    if check:
        return check

    table_data = create_brand_sales_report_table()

    subtitle = """
    Brand level sales count, revenue and delivered vehicle analytics.
    """

    pdf = generate_pdf(
        "Brand-wise Sales Analytics",
        table_data,
        subtitle
    )

    response = make_response(pdf)

    response.headers['Content-Type'] = 'application/pdf'

    response.headers['Content-Disposition'] = \
        'inline; filename=brand_sales_report.pdf'

    return response





# 8. MONTHLY REVENUE DASHBOARD REPORT
def create_monthly_revenue_report_table():

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT
            DATE_FORMAT(payment.payment_date, '%M %Y') AS month_name,

            COUNT(DISTINCT booking.booking_id) AS total_bookings,

            COUNT(payment.payment_id) AS total_payments,

            SUM(payment.amount) AS total_revenue,

            SUM(
                CASE
                    WHEN booking.booking_status = 'Delivered'
                    THEN 1
                    ELSE 0
                END
            ) AS delivered_cars,

            YEAR(payment.payment_date) AS revenue_year,

            MONTH(payment.payment_date) AS revenue_month

        FROM payment

        JOIN booking
            ON payment.booking_id = booking.booking_id

        GROUP BY
            YEAR(payment.payment_date),
            MONTH(payment.payment_date),
            DATE_FORMAT(payment.payment_date, '%M %Y')

        ORDER BY
            revenue_year ASC,
            revenue_month ASC
    """)

    rows = cursor.fetchall()
    cursor.close()

    table_data = [[
        'Month',
        'Bookings',
        'Payments',
        'Revenue',
        'Delivered Cars'
    ]]

    for r in rows:

        revenue = "Rs. {:,}".format(
            int(r['total_revenue'])
        ) if r['total_revenue'] else "Rs. 0"

        table_data.append([
            r['month_name'],
            r['total_bookings'],
            r['total_payments'],
            revenue,
            r['delivered_cars']
        ])

    return table_data


@app.route('/admin/report/monthly-revenue/view')
def admin_monthly_revenue_report_view():

    check = admin_only()
    if check:
        return check

    pdf = generate_pdf(
        "Monthly Revenue Dashboard",
        create_monthly_revenue_report_table(),
        "Monthly booking, payment and revenue dashboard sample."
    )

    response = make_response(pdf)
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = \
        'inline; filename=monthly_revenue_dashboard.pdf'

    return response


@app.route('/admin/report/monthly-revenue')
def admin_monthly_revenue_report_download():

    check = admin_only()
    if check:
        return check

    pdf = generate_pdf(
        "Monthly Revenue Dashboard",
        create_monthly_revenue_report_table(),
        "Monthly booking, payment and revenue dashboard sample."
    )

    response = make_response(pdf)
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = \
        'attachment; filename=monthly_revenue_dashboard.pdf'

    return response



@app.route('/admin/feedback')
def admin_feedback():

    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT feedback.*, users.user_name, users.email, car.car_name
        FROM feedback
        JOIN users ON feedback.user_id = users.id
        JOIN car ON feedback.car_id = car.id
        ORDER BY feedback.id DESC
    """)

    feedbacks = cursor.fetchall()
    cursor.close()

    return render_template('admin/feedback.html', feedbacks=feedbacks)

@app.route('/admin/feedback/approve/<int:id>')
def approve_feedback(id):
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor()
    cursor.execute("UPDATE feedback SET feedback_status='Approved' WHERE id=%s", (id,))
    mysql.connection.commit()
    cursor.close()

    flash("Feedback approved successfully!", "success")
    return redirect('/admin/feedback')


@app.route('/admin/feedback/reject/<int:id>')
def reject_feedback(id):
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor()
    cursor.execute("UPDATE feedback SET feedback_status='Rejected' WHERE id=%s", (id,))
    mysql.connection.commit()
    cursor.close()

    flash("Feedback rejected!", "danger")
    return redirect('/admin/feedback')

@app.route('/sales/booking/deliver/<int:id>')
def deliver_booking(id):

    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor()

    cursor.execute("""
        UPDATE booking
        SET booking_status='Delivered'
        WHERE booking_id=%s
    """, (id,))

    mysql.connection.commit()
    cursor.close()

    flash('Car marked as delivered!', 'success')

    return redirect('/sales/booking')


# =========================
# ADMIN ENQUIRY MANAGEMENT
# =========================
@app.route('/sales/enquiry/search', methods=['GET', 'POST'])
def search_enquiry():
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    enquiries = []

    if request.method == 'POST':
        keyword = request.form.get('keyword', '')
        cursor.execute(
            """
            SELECT enquiry.*, car.car_name
            FROM enquiry
            JOIN car ON enquiry.car_id = car.id
            WHERE user_name LIKE %s
               OR user_email LIKE %s
               OR user_mobile LIKE %s
               OR car.car_name LIKE %s
            ORDER BY enquiry.id DESC
            """,
            (f'%{keyword}%', f'%{keyword}%', f'%{keyword}%', f'%{keyword}%'),
        )
        enquiries = cursor.fetchall()

    cursor.close()
    return render_template('sales/enquiry/search_enquiry.html', enquiries=enquiries)


@app.route('/sales/enquiry/unanswered')
def unanswered_enquiry():
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute(
        """
        SELECT enquiry.*, car.car_name
        FROM enquiry
        JOIN car ON enquiry.car_id = car.id
        WHERE enquiry.status='Pending'
        ORDER BY enquiry.id DESC
        """
    )
    enquiries = cursor.fetchall()
    cursor.close()
    return render_template('sales/enquiry/unanswered_enquiry.html', enquiries=enquiries)


@app.route('/sales/enquiry/answered')
def answered_enquiry():
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute(
        """
        SELECT enquiry.*, car.car_name
        FROM enquiry
        JOIN car ON enquiry.car_id = car.id
        WHERE enquiry.status='Answered'
        ORDER BY enquiry.id DESC
        """
    )
    enquiries = cursor.fetchall()
    cursor.close()
    return render_template('sales/enquiry/answered_enquiry.html', enquiries=enquiries)


# ==============================
# ANSWER ENQUIRY
# ==============================
@app.route('/sales/enquiry/answer/<int:id>', methods=['GET', 'POST'])
def answer_enquiry(id):

    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT enquiry.*, car.car_name
        FROM enquiry
        JOIN car ON enquiry.car_id = car.id
        WHERE enquiry.id=%s
    """, (id,))
    enquiry = cursor.fetchone()

    if not enquiry:
        cursor.close()
        flash("Enquiry not found!", "danger")
        return redirect('/admin/enquiry/unanswered')

    if request.method == 'POST':
        reply = request.form.get('reply')

        cursor.execute("""
            UPDATE enquiry
            SET reply=%s, status='Answered'
            WHERE id=%s
        """, (reply, id))

        mysql.connection.commit()

        # Send email to user
        try:
            msg = Message(
                subject="Reply to Your Car Enquiry",
                sender=app.config['MAIL_USERNAME'],
                recipients=[enquiry['user_email']]
            )

            msg.body = f"""
Hello {enquiry['user_name']},

Your enquiry for car: {enquiry['car_name']}

Your Message:
{enquiry['message']}

Admin Reply:
{reply}

Thank you for contacting us.

Car Showroom Team
"""

            mail.send(msg)
            flash("Enquiry answered and email sent successfully!", "success")

        except Exception as e:
            flash("Enquiry answered, but email was not sent. Check mail settings.", "warning")
            print("MAIL ERROR:", e)

        cursor.close()
        return redirect('/admin/enquiry/answered')

    cursor.close()
    return render_template('admin/enquiry/answer_enquiry.html', enquiry=enquiry)


@app.route('/sales/enquiry/delete/<int:id>')
def delete_enquiry(id):
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor()
    cursor.execute('DELETE FROM enquiry WHERE id=%s', (id,))
    mysql.connection.commit()
    cursor.close()
    flash('Enquiry deleted successfully!', 'danger')
    return redirect(request.referrer or '/sales/enquiry/search')

# ==============================
# TEST DRIVE REQUEST MANAGEMENT
# ==============================
@app.route('/sales/test-drive')
def sales_test_drive():

    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM test_drive ORDER BY id DESC")
    requests = cursor.fetchall()
    cursor.close()

    return render_template('sales/test_drive.html', requests=requests)

@app.route('/sales/test-drive/approve/<int:id>')
def approve_test_drive(id):
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor()
    cursor.execute("UPDATE test_drive SET status='Approved' WHERE id=%s", (id,))
    mysql.connection.commit()
    cursor.close()

    flash("Test drive request approved!", "success")
    return redirect('/sales/test-drive')


@app.route('/sales/test-drive/reject/<int:id>')
def reject_test_drive(id):
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor()
    cursor.execute("UPDATE test_drive SET status='Rejected' WHERE id=%s", (id,))
    mysql.connection.commit()
    cursor.close()

    flash("Test drive request rejected!", "warning")
    return redirect('/sales/test-drive')


@app.route('/sales/test-drive/delete/<int:id>')
def delete_test_drive(id):
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor()
    cursor.execute("DELETE FROM test_drive WHERE id=%s", (id,))
    mysql.connection.commit()
    cursor.close()

    flash("Test drive request deleted!", "danger")
    return redirect('/sales/test-drive')

@app.route('/sales/booking')
def sales_booking():
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute("""
        SELECT 
            booking.booking_id AS id,
            booking.full_name AS user_name,
            booking.email AS user_email,
            booking.mobile AS user_mobile,
            booking.preferred_date,
            booking.message,
            booking.booking_status AS status,
            car.car_name,
            car.featured_image,
            car.price
        FROM booking
        JOIN car ON booking.car_id = car.id
        ORDER BY booking.booking_id DESC
    """)

    bookings = cursor.fetchall()
    cursor.close()

    return render_template('sales/booking.html', bookings=bookings)


@app.route('/sales/booking/approve/<int:id>')
def approve_booking(id):
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor()

    cursor.execute("""
        UPDATE booking
        SET status='Approved'
        WHERE booking_id=%s
    """, (id,))

    mysql.connection.commit()
    cursor.close()

    flash("Booking approved successfully!", "success")


    if not booking:
        flash("Booking not found!", "danger")
        return redirect('/sales/booking')

    # Update status
    cursor.execute("""
        UPDATE booking
        SET status='Approved'
        WHERE id=%s
    """, (id,))

    mysql.connection.commit()

    # SEND EMAIL
    try:

        msg = Message(
            subject='Car Booking Approved',
            sender=app.config['MAIL_USERNAME'],
            recipients=[booking['user_email']]
        )

        msg.body = f"""
Hello {booking['user_name']},

Your booking for {booking['car_name']} has been approved successfully.

Preferred Date:
{booking['preferred_date']}

Please login to your account for further updates.

Thank you,
Car Showroom Team
"""

        mail.send(msg)

        flash("Booking approved and email sent successfully!", "success")

    except Exception as e:

        print("MAIL ERROR:", e)

        flash("Booking approved, but email not sent.", "warning")

    cursor.close()

    return redirect('/sales/booking')

@app.route('/admin/pages/about', methods=['GET', 'POST'])
def edit_about():
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM pages WHERE page_type='about'")
    page = cursor.fetchone()

    if request.method == 'POST':
        cursor.execute(
            "UPDATE pages SET title=%s, description=%s WHERE page_type='about'",
            (request.form.get('title'), request.form.get('description')),
        )
        mysql.connection.commit()
        cursor.close()
        flash('About Page Updated', 'success')
        return redirect('/admin/pages/about')

    cursor.close()
    return render_template('admin/pages/about_us.html', page=page)


@app.route('/admin/pages/contact', methods=['GET', 'POST'])
def edit_contact():
    if 'admin_id' not in session:
        return redirect('/admin/login')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM pages WHERE page_type='contact'")
    page = cursor.fetchone()

    if request.method == 'POST':
        cursor.execute(
            "UPDATE pages SET title=%s, description=%s WHERE page_type='contact'",
            (request.form.get('title'), request.form.get('description')),
        )
        mysql.connection.commit()
        cursor.close()
        flash('Contact Page Updated', 'success')
        return redirect('/admin/pages/contact')

    cursor.close()
    return render_template('admin/pages/contact_us.html', page=page)


if __name__ == '__main__':
    app.run(debug=True)
