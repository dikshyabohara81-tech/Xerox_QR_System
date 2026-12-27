import hmac
import os
import secrets
import sqlite3
import uuid
import base64
import io
from contextlib import closing
from functools import wraps
from urllib.parse import quote, urlencode

import qrcode
from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
QR_FOLDER = os.path.join(BASE_DIR, "static", "qr")
INSTANCE_FOLDER = os.path.join(BASE_DIR, "instance")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(QR_FOLDER, exist_ok=True)
os.makedirs(INSTANCE_FOLDER, exist_ok=True)

app = Flask(
    __name__,
    template_folder="static/templates",
    static_folder="static",
)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["DATABASE"] = os.path.join(INSTANCE_FOLDER, "orders.sqlite3")
app.config["MAX_CONTENT_LENGTH"] = 15 * 1024 * 1024

UPI_ID = "dikshyabohara81@oksbi"
UPI_NAME = os.environ.get("XEROX_UPI_NAME", "Xerox Shop").strip()
SHOPKEEPER_USERNAME = os.environ.get("SHOPKEEPER_USERNAME", "")
SHOPKEEPER_PASSWORD = os.environ.get("SHOPKEEPER_PASSWORD", "")
BW_PRICE = 2
COLOR_PRICE = 5
PUBLIC_BASE_URL = "https://xerox-qr-system.onrender.com"


def initialize_database():
    with closing(sqlite3.connect(app.config["DATABASE"])) as database:
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                filename TEXT NOT NULL UNIQUE,
                original_name TEXT NOT NULL,
                pages INTEGER NOT NULL,
                uploaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                print_type TEXT,
                copies INTEGER,
                total REAL,
                payment_status TEXT NOT NULL DEFAULT 'Not started'
            )
            """
        )
        database.commit()


def save_order(order):
    with closing(sqlite3.connect(app.config["DATABASE"])) as database:
        database.execute(
            """
            INSERT INTO orders (order_id, filename, original_name, pages)
            VALUES (?, ?, ?, ?)
            """,
            (
                order["order_id"],
                order["filename"],
                order["original_name"],
                order["pages"],
            ),
        )
        database.commit()


def update_order_payment(order):
    with closing(sqlite3.connect(app.config["DATABASE"])) as database:
        database.execute(
            """
            INSERT INTO orders (
                order_id, filename, original_name, pages, print_type, copies,
                total, payment_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(order_id) DO UPDATE SET
                print_type = excluded.print_type,
                copies = excluded.copies,
                total = excluded.total,
                payment_status = excluded.payment_status
            """,
            (
                order["order_id"],
                order["filename"],
                order["original_name"],
                order["pages"],
                order["print_type"],
                order["copies"],
                order["total"],
                order["payment_status"],
            ),
        )
        database.commit()


def get_orders():
    with closing(sqlite3.connect(app.config["DATABASE"])) as database:
        database.row_factory = sqlite3.Row
        rows = database.execute(
            "SELECT * FROM orders ORDER BY uploaded_at DESC, order_id DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def get_order_by_filename(filename):
    with closing(sqlite3.connect(app.config["DATABASE"])) as database:
        database.row_factory = sqlite3.Row
        row = database.execute(
            "SELECT * FROM orders WHERE filename = ?",
            (filename,),
        ).fetchone()
    return dict(row) if row else None


def shopkeeper_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if not session.get("shopkeeper_logged_in"):
            return redirect(url_for("shopkeeper_login"))
        return view(*args, **kwargs)

    return wrapped_view


initialize_database()


def get_upi_apps(upi_url):
    apps = (
        ("Google Pay", "G", "com.google.android.apps.nbu.paisa.user"),
        ("PhonePe", "P", "com.phonepe.app"),
        ("Paytm", "₹", "net.one97.paytm"),
        ("BHIM", "B", "in.org.npci.upiapp"),
        ("Amazon Pay", "A", "com.amazon.mShop.android.shopping"),
    )
    upi_query = upi_url.split("?", 1)[1]
    fallback_url = quote(upi_url, safe="")
    return [
        {
            "name": name,
            "mark": mark,
            "upi_url": upi_url,
            "intent_url": (
                "intent://pay?" + upi_query
                + "#Intent;scheme=upi;package=" + package
                + ";S.browser_fallback_url=" + fallback_url + ";end"
            ),
        }
        for name, mark, package in apps
    ]


@app.route("/")
def home():
    website_url = PUBLIC_BASE_URL.rstrip("/") + "/"

    qr = qrcode.make(website_url)
    buffer = io.BytesIO()
    qr.save(buffer, format="PNG")
    qr_code = base64.b64encode(buffer.getvalue()).decode("utf-8")

    return render_template("index.html", qr_code=qr_code)


@app.route("/upload", methods=["POST"])
def upload():
    file = request.files.get("document")

    if not file or file.filename == "":
        flash("Please select a PDF document.")
        return redirect(url_for("home"))

    original_name = secure_filename(file.filename)
    if not original_name:
        flash("Please select a valid PDF filename.")
        return redirect(url_for("home"))

    if not original_name.lower().endswith(".pdf"):
        flash("Only PDF files are allowed.")
        return redirect(url_for("home"))

    order_id = str(uuid.uuid4())[:8].upper()
    filename = order_id + ".pdf"
    filepath = os.path.join(UPLOAD_FOLDER, filename)

    try:
        file.save(filepath)
        with open(filepath, "rb") as pdf_file:
            reader = PdfReader(pdf_file)

            if reader.is_encrypted:
                raise ValueError("Password-protected PDFs are not supported.")

            pages = len(reader.pages)
            if pages < 1:
                raise ValueError("The PDF has no pages.")
    except (OSError, PdfReadError, ValueError) as error:
        if os.path.exists(filepath):
            os.remove(filepath)

        flash("Unable to read PDF: {}".format(error))
        return redirect(url_for("home"))

    order = {
        "order_id": order_id,
        "filename": filename,
        "original_name": original_name,
        "pages": pages,
    }
    try:
        save_order(order)
    except sqlite3.Error:
        app.logger.exception("Unable to save uploaded order %s", order_id)
        os.remove(filepath)
        flash("Unable to save the order. Please try again.")
        return redirect(url_for("home"))

    session["order"] = order
    return redirect(url_for("preview"))


@app.route("/preview")
def preview():
    order = session.get("order")
    if not order:
        return redirect(url_for("home"))

    return render_template("preview.html", order=order)


@app.route("/document/<filename>")
def document(filename):
    order = session.get("order")
    if not order or filename != order["filename"]:
        abort(404)

    return send_from_directory(
        UPLOAD_FOLDER,
        filename,
        mimetype="application/pdf",
        as_attachment=False,
    )


@app.route("/payment", methods=["POST"])
def payment():
    order = session.get("order")
    if not order:
        return redirect(url_for("home"))

    print_type = request.form.get("print_type", "bw")
    if print_type not in ("bw", "color"):
        flash("Invalid print type.")
        return redirect(url_for("preview"))

    try:
        copies = int(request.form.get("copies", "1"))
        if not 1 <= copies <= 100:
            raise ValueError
    except ValueError:
        flash("Copies must be between 1 and 100.")
        return redirect(url_for("preview"))

    if not UPI_ID or not UPI_NAME:
        flash("Configure an active XEROX_UPI_ID and XEROX_UPI_NAME to accept payments.")
        return redirect(url_for("preview"))

    rate = BW_PRICE if print_type == "bw" else COLOR_PRICE
    total = order["pages"] * copies * rate
    order.update(
        print_type=print_type,
        copies=copies,
        total=total,
        payment_status="Pending",
    )

    upi_data = {
        "pa": UPI_ID,
        "pn": UPI_NAME,
        "am": "{:.2f}".format(total),
        "cu": "INR",
        "tn": "QuickPrint-{}".format(order["order_id"]),
    }
    upi_url = "upi://pay?" + urlencode(upi_data, safe="@")
    qr = qrcode.make(upi_url)

    qr_filename = order["order_id"] + ".png"
    qr.save(os.path.join(QR_FOLDER, qr_filename))
    update_order_payment(order)
    order["qr_filename"] = qr_filename
    order["upi_url"] = upi_url
    order["upi_apps"] = get_upi_apps(upi_url)
    session["order"] = order

    return render_template("payment.html", order=order)


@app.route("/uploads/qr/<filename>")
def qr_image(filename):
    order = session.get("order")
    if not order or filename != order.get("qr_filename"):
        abort(404)

    return send_from_directory(QR_FOLDER, filename)


@app.route("/payment-status")
def payment_status():
    order = session.get("order")
    if not order:
        return redirect(url_for("home"))

    if order.get("upi_url") and not order.get("upi_apps"):
        order["upi_apps"] = get_upi_apps(order["upi_url"])
        session["order"] = order

    return render_template("payment.html", order=order)


@app.route("/shopkeeper/login", methods=["GET", "POST"])
def shopkeeper_login():
    configured = bool(SHOPKEEPER_USERNAME and SHOPKEEPER_PASSWORD)
    if request.method == "POST":
        if not configured:
            flash("Shopkeeper login is not configured on the server.")
            return render_template("login.html", configured=False), 503

        username_matches = hmac.compare_digest(
            request.form.get("username", "").encode("utf-8"),
            SHOPKEEPER_USERNAME.encode("utf-8"),
        )
        password_matches = hmac.compare_digest(
            request.form.get("password", "").encode("utf-8"),
            SHOPKEEPER_PASSWORD.encode("utf-8"),
        )
        if username_matches and password_matches:
            session.clear()
            session["shopkeeper_logged_in"] = True
            return redirect(url_for("shopkeeper_dashboard"))

        flash("Incorrect username or password.")

    return render_template("login.html", configured=configured)


@app.route("/shopkeeper/logout", methods=["POST"])
@shopkeeper_required
def shopkeeper_logout():
    session.clear()
    return redirect(url_for("shopkeeper_login"))


@app.route("/shopkeeper/dashboard")
@shopkeeper_required
def shopkeeper_dashboard():
    return render_template("dashboard.html", orders=get_orders())


@app.route("/shopkeeper/document/<filename>")
@shopkeeper_required
def shopkeeper_document(filename):
    order = get_order_by_filename(filename)
    if not order:
        abort(404)

    return send_from_directory(
        UPLOAD_FOLDER,
        order["filename"],
        as_attachment=True,
        download_name=order["original_name"],
    )


@app.errorhandler(413)
def file_too_large(error):
    flash("File is too large. Maximum size is 15 MB.")
    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
        debug=False,
    )