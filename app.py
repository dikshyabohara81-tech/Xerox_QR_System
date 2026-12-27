import os
import uuid
import base64
import io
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

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(QR_FOLDER, exist_ok=True)

app = Flask(
    __name__,
    template_folder="static/templates",
    static_folder="static",
)
app.secret_key = os.environ.get("SECRET_KEY", "local-quickprint-dev-key")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 15 * 1024 * 1024

UPI_ID = "dikshyabohara81@oksbi"
UPI_NAME = os.environ.get("XEROX_UPI_NAME", "Xerox Shop").strip()
BW_PRICE = 2
COLOR_PRICE = 5
PUBLIC_BASE_URL = "https://xerox-qr-system.onrender.com"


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
        reader = PdfReader(filepath)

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

    session["order"] = {
        "order_id": order_id,
        "filename": filename,
        "original_name": original_name,
        "pages": pages,
    }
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