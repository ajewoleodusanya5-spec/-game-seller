import os, sqlite3, uuid
from functools import wraps
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DATA_DIR", BASE_DIR / "data"))
UPLOAD_DIR = Path(os.environ.get("UPLOAD_DIR", DATA_DIR / "uploads"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "game_seller.db"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-before-deploying")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT, game TEXT NOT NULL, title TEXT NOT NULL,
            level TEXT, emotes TEXT, skins TEXT, details TEXT, price TEXT NOT NULL,
            image TEXT, status TEXT NOT NULL DEFAULT 'Available', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, wanted_account TEXT,
            game TEXT NOT NULL, account_description TEXT NOT NULL, customer_name TEXT NOT NULL,
            contact TEXT NOT NULL, customer_budget TEXT, admin_trade_value TEXT,
            final_balance TEXT, status TEXT NOT NULL DEFAULT 'Pending',
            admin_note TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT, token TEXT UNIQUE NOT NULL,
            account_id INTEGER NOT NULL, account_title TEXT NOT NULL, game TEXT NOT NULL,
            customer_name TEXT NOT NULL, contact TEXT NOT NULL, amount TEXT,
            status TEXT NOT NULL DEFAULT 'Pending', payment_reference TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""")

init_db()

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("admin_login"))
        return fn(*args, **kwargs)
    return wrapper

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route("/")
def home():
    with db() as con:
        accounts = con.execute("SELECT * FROM accounts WHERE status='Available' ORDER BY id DESC").fetchall()
    return render_template("index.html", accounts=accounts)

@app.route("/account/<int:account_id>")
def account_detail(account_id):
    with db() as con:
        account = con.execute("SELECT * FROM accounts WHERE id=? AND status='Available'", (account_id,)).fetchone()
    if not account:
        abort(404)
    return render_template("account.html", account=account)

@app.route("/buy/<int:account_id>", methods=["POST"])
def buy_account(account_id):
    data = request.form
    required = ["customer_name", "contact"]
    if not all(data.get(k, "").strip() for k in required):
        flash("Please enter your name and contact details.", "error")
        return redirect(url_for("account_detail", account_id=account_id))
    with db() as con:
        account = con.execute("SELECT * FROM accounts WHERE id=? AND status='Available'", (account_id,)).fetchone()
        if not account:
            flash("Sorry, this account is no longer available.", "error")
            return redirect(url_for("home"))
        token = uuid.uuid4().hex
        con.execute("""INSERT INTO orders (token,account_id,account_title,game,customer_name,contact)
            VALUES (?,?,?,?,?,?)""", (token, account_id, account["title"], account["game"],
            data["customer_name"].strip(), data["contact"].strip()))
    return redirect(url_for("order_status", token=token))

@app.route("/order/<token>")
def order_status(token):
    with db() as con:
        order = con.execute("SELECT * FROM orders WHERE token=?", (token,)).fetchone()
    if not order:
        abort(404)
    return render_template("order.html", order=order,
        opay_name=os.environ.get("OPAY_ACCOUNT_NAME", "AJEWOLE OLUWAPELUMI ODUSANYA"),
        opay_number=os.environ.get("OPAY_ACCOUNT_NUMBER", "6152582188"),
        opay_bank=os.environ.get("OPAY_BANK_NAME", "OPay"))

@app.route("/order/<token>/confirm", methods=["POST"])
def confirm_payment(token):
    reference = request.form.get("payment_reference", "").strip()
    if not reference:
        flash("Enter your payment reference or transaction ID.", "error")
        return redirect(url_for("order_status", token=token))
    with db() as con:
        order = con.execute("SELECT status FROM orders WHERE token=?", (token,)).fetchone()
        if not order:
            abort(404)
        if order["status"] != "Approved":
            flash("This order is not yet approved for payment.", "error")
        else:
            con.execute("UPDATE orders SET payment_reference=?, status='Payment Submitted' WHERE token=?", (reference, token))
            flash("Payment details submitted. The admin will verify your payment.", "success")
    return redirect(url_for("order_status", token=token))

@app.route("/request", methods=["GET", "POST"])
def customer_request():
    if request.method == "POST":
        data = request.form
        required = ["game", "account_description", "customer_name", "contact"]
        if not all(data.get(k, "").strip() for k in required):
            flash("Please complete the required fields.", "error")
            return redirect(url_for("customer_request"))
        with db() as con:
            con.execute("""INSERT INTO submissions
                (kind, game, account_description, customer_name, contact, customer_budget)
                VALUES ('Request', ?, ?, ?, ?, ?)""",
                (data["game"].strip(), data["account_description"].strip(),
                 data["customer_name"].strip(), data["contact"].strip(),
                 data.get("customer_budget", "").strip()))
        flash("Your account request has been sent. The team will contact you.", "success")
        return redirect(url_for("home"))
    return render_template("customer_form.html", kind="Request")

@app.route("/trade-in", methods=["GET", "POST"])
def trade_in():
    if request.method == "POST":
        data = request.form
        required = ["game", "account_description", "customer_name", "contact", "wanted_account"]
        if not all(data.get(k, "").strip() for k in required):
            flash("Please complete the required fields.", "error")
            return redirect(url_for("trade_in"))
        with db() as con:
            con.execute("""INSERT INTO submissions
                (kind, wanted_account, game, account_description, customer_name, contact)
                VALUES ('Trade-in', ?, ?, ?, ?, ?)""",
                (data["wanted_account"].strip(), data["game"].strip(),
                 data["account_description"].strip(), data["customer_name"].strip(),
                 data["contact"].strip()))
        flash("Your trade-in offer has been submitted for manual review.", "success")
        return redirect(url_for("home"))
    return render_template("customer_form.html", kind="Trade-in")

@app.route("/admin", methods=["GET"])
@admin_required
def admin_dashboard():
    with db() as con:
        accounts = con.execute("SELECT * FROM accounts ORDER BY id DESC").fetchall()
        submissions = con.execute("SELECT * FROM submissions ORDER BY id DESC").fetchall()
        orders = con.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    return render_template("admin.html", accounts=accounts, submissions=submissions, orders=orders)

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = os.environ.get("ADMIN_USERNAME", "admin")
        password_hash = os.environ.get("ADMIN_PASSWORD_HASH")
        password = os.environ.get("ADMIN_PASSWORD", "ChangeMe123!")
        supplied = request.form.get("password", "")
        valid = check_password_hash(password_hash, supplied) if password_hash else supplied == password
        if request.form.get("username", "") == username and valid:
            session["admin"] = True
            return redirect(url_for("admin_dashboard"))
        flash("Incorrect username or password.", "error")
    return render_template("login.html")

@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/admin/account/add", methods=["POST"])
@admin_required
def add_account():
    data = request.form
    required = ["game", "title", "price"]
    if not all(data.get(k, "").strip() for k in required):
        flash("Game, account title and price are required.", "error")
        return redirect(url_for("admin_dashboard"))
    image_name = None
    upload = request.files.get("image")
    if upload and upload.filename:
        if not allowed_file(upload.filename):
            flash("Use a JPG, PNG, WEBP or GIF image.", "error")
            return redirect(url_for("admin_dashboard"))
        ext = secure_filename(upload.filename).rsplit(".", 1)[1].lower()
        image_name = f"{uuid.uuid4().hex}.{ext}"
        upload.save(UPLOAD_DIR / image_name)
    with db() as con:
        con.execute("""INSERT INTO accounts (game,title,level,emotes,skins,details,price,image)
            VALUES (?,?,?,?,?,?,?,?)""",
            (data["game"].strip(), data["title"].strip(), data.get("level","").strip(),
             data.get("emotes","").strip(), data.get("skins","").strip(),
             data.get("details","").strip(), data["price"].strip(), image_name))
    flash("Account listing added.", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/account/<int:account_id>/status", methods=["POST"])
@admin_required
def account_status(account_id):
    status = request.form.get("status")
    if status not in {"Available", "Reserved", "Sold"}:
        abort(400)
    with db() as con:
        con.execute("UPDATE accounts SET status=? WHERE id=?", (status, account_id))
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/account/<int:account_id>/delete", methods=["POST"])
@admin_required
def delete_account(account_id):
    with db() as con:
        row = con.execute("SELECT image FROM accounts WHERE id=?", (account_id,)).fetchone()
        con.execute("DELETE FROM accounts WHERE id=?", (account_id,))
    if row and row["image"]:
        try: (UPLOAD_DIR / row["image"]).unlink(missing_ok=True)
        except OSError: pass
    flash("Listing deleted.", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/order/<int:order_id>/update", methods=["POST"])
@admin_required
def update_order(order_id):
    status = request.form.get("status", "Pending")
    if status not in {"Pending", "Approved", "Declined", "Payment Submitted", "Paid", "Completed"}:
        abort(400)
    amount = request.form.get("amount", "").strip()
    if status == "Approved" and not amount:
        flash("Enter the payment amount before approving this order.", "error")
        return redirect(url_for("admin_dashboard"))
    with db() as con:
        con.execute("UPDATE orders SET status=?, amount=? WHERE id=?", (status, amount, order_id))
    flash("Order updated.", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/submission/<int:submission_id>/update", methods=["POST"])
@admin_required
def update_submission(submission_id):
    data = request.form
    status = data.get("status", "Pending")
    if status not in {"Pending", "Reviewing", "Accepted", "Declined", "Completed"}:
        abort(400)
    with db() as con:
        con.execute("""UPDATE submissions SET status=?, admin_trade_value=?, final_balance=?, admin_note=?
            WHERE id=?""",
            (status, data.get("admin_trade_value","").strip(),
             data.get("final_balance","").strip(), data.get("admin_note","").strip(), submission_id))
    flash("Customer submission updated.", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    from flask import send_from_directory
    return send_from_directory(UPLOAD_DIR, filename)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
