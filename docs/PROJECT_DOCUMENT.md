# QuickPrint - Xerox and QR Management System

**Project document**

- Document date: 27 December 2026
- Project name: QuickPrint
- Technology: Python, Flask, SQLite, HTML, CSS, JavaScript
- Deployment target: Render or another Gunicorn-compatible host

## 1. Introduction

QuickPrint is a web-based document printing workflow for customers and shopkeepers. A customer uploads a PDF, reviews the document, chooses black-and-white or colour printing, selects a copy quantity, and receives a UPI payment QR code. A shopkeeper signs in to view uploaded orders, document details, print selections, amounts, and payment status.

The application does not automatically verify UPI payments. It creates a UPI payment request and marks the order as pending for external verification.

## 2. Objectives

- Accept PDF documents through a simple browser interface.
- Count PDF pages before creating an order.
- Calculate printing charges automatically.
- Generate UPI QR codes and app-specific UPI links.
- Store order and payment details in SQLite.
- Provide a protected shopkeeper dashboard.
- Restrict uploaded document downloads to authenticated shopkeepers.

## 3. Users

### Customer

- Opens the QuickPrint homepage.
- Uploads a PDF file no larger than 15 MB.
- Reviews the PDF and order details.
- Selects print type and copies.
- Opens a UPI app or scans the generated QR code.

### Shopkeeper

- Signs in with configured username and password.
- Views all orders in the dashboard.
- Checks page count, print settings, amount, and payment status.
- Downloads the original uploaded PDF.
- Signs out of the session.

## 4. Functional Requirements

### 4.1 Document Upload

- Only PDF files are accepted.
- The maximum upload size is 15 MB.
- The PDF filename is sanitized.
- An eight-character uppercase order ID is generated.
- The stored filename is `<order-id>.pdf`.
- Page count is read using `pypdf`.
- Password-protected or unreadable PDFs are rejected.
- Empty PDFs are rejected.
- Failed uploads do not leave orphan database or filesystem records.

### 4.2 Document Preview

- The customer previews the PDF in an iframe.
- The preview page shows original filename, page count, and order ID.
- The customer selects one of the following print types:
  - Black and white: INR 2 per page.
  - Colour: INR 5 per page.
- Copies must be an integer from 1 to 100.

### 4.3 Payment

- Total amount equals pages x copies x selected page rate.
- The application generates a UPI URI and QR image.
- The UPI transaction note uses the format `QuickPrint-<order-id>`.
- Android users may open a supported UPI app through an app-specific intent link.
- iPhone users are directed to their installed UPI app or QR scanner.
- Desktop users are shown the QR and generic UPI options.
- The order payment status is set to `Pending`.
- QR scanning or opening a UPI app does not confirm payment automatically.

### 4.4 Shopkeeper Dashboard

- Dashboard access requires `session["shopkeeper_logged_in"]`.
- Incorrect credentials show an error message.
- Missing shopkeeper credentials disable login with HTTP 503.
- The dashboard lists orders in descending upload-time order.
- Document downloads use the original filename as the attachment name.

## 5. System Architecture

```text
Browser
  |
  | HTTP / multipart form / sessions
  v
Flask application (app.py)
  |-- Jinja templates
  |-- PDF validation and page counting
  |-- UPI URI and QR generation
  |-- Session-based customer and shopkeeper state
  |-- SQLite order access
  |
  +--> uploads/       Original PDF files
  +--> static/qr/     Generated UPI QR images
  +--> instance/orders.sqlite3
```

The application follows a small server-rendered MVC-style structure:

- **Routes and application logic:** `app.py`
- **Views:** `static/templates/`
- **Styles:** `static/css/style.css`
- **Client behavior:** `static/js/script.js`
- **Persistence:** `instance/orders.sqlite3`
- **Uploaded files:** `uploads/`
- **Generated QR files:** `static/qr/`

## 6. Major Components

### 6.1 Flask Application

`app.py` initializes the Flask application, upload and QR directories, SQLite database, routes, session handling, flash messages, and the 15 MB upload limit.

### 6.2 PDF Processing

`pypdf.PdfReader` reads the uploaded PDF and determines the number of pages. It also detects encrypted documents.

### 6.3 QR Generation

The `qrcode` package generates both the public QuickPrint homepage QR and order-specific UPI payment QR codes.

### 6.4 Session Management

The customer order is stored in the Flask session. The shopkeeper login state is stored separately in the session. The secret key comes from `SECRET_KEY` or is randomly generated at process startup.

### 6.5 Database Access

Database operations use Python's `sqlite3` module and parameterized SQL statements. Connections are closed using `contextlib.closing`.

## 7. Data Model

### Orders Table

| Column | Type | Requirements |
|---|---|---|
| `order_id` | TEXT | Primary key |
| `filename` | TEXT | Unique stored PDF filename |
| `original_name` | TEXT | Sanitized original filename |
| `pages` | INTEGER | Number of pages, at least 1 |
| `uploaded_at` | TEXT | SQLite timestamp |
| `print_type` | TEXT | `bw` or `color`, nullable |
| `copies` | INTEGER | 1 to 100 after payment form validation |
| `total` | REAL | Calculated payment amount |
| `payment_status` | TEXT | Defaults to `Not started`; payment selection sets `Pending` |

The schema is created automatically by `initialize_database()`.

## 8. Routes

| Method | Route | Authentication | Purpose |
|---|---|---|---|
| GET | `/` | Public | Homepage and QuickPrint QR |
| POST | `/upload` | Public | Validate and save PDF |
| GET | `/preview` | Customer session | Display document preview and print settings |
| GET | `/document/<filename>` | Customer session | Preview the selected PDF |
| POST | `/payment` | Customer session | Calculate amount and generate UPI payment |
| GET | `/uploads/qr/<filename>` | Customer session | Serve the order QR image |
| GET | `/payment-status` | Customer session | Render payment details again |
| GET, POST | `/shopkeeper/login` | Public | Shopkeeper authentication |
| POST | `/shopkeeper/logout` | Shopkeeper | Clear the shopkeeper session |
| GET | `/shopkeeper/dashboard` | Shopkeeper | List orders |
| GET | `/shopkeeper/document/<filename>` | Shopkeeper | Download an original uploaded PDF |

## 9. Printing and Payment Rules

| Print type | Form value | Rate |
|---|---|---|
| Black and white | `bw` | INR 2 per page |
| Colour | `color` | INR 5 per page |

Amount calculation:

```text
total = number of pages x number of copies x selected page rate
```

The UPI payment URI contains the payee address, payee name, amount, currency, and transaction note.

## 10. Configuration

### Environment Variables

| Variable | Required | Purpose |
|---|---|---|
| `SECRET_KEY` | Recommended | Signs Flask session cookies |
| `SHOPKEEPER_USERNAME` | Yes for shopkeeper login | Shopkeeper username |
| `SHOPKEEPER_PASSWORD` | Yes for shopkeeper login | Shopkeeper password |
| `XEROX_UPI_NAME` | Recommended | Name displayed in UPI payment details |
| `PORT` | Deployment | HTTP server port |

The UPI payee ID is currently defined as `dikshyabohara81@oksbi` in `app.py`. Set `XEROX_UPI_NAME` to the intended merchant name before production use.

Example PowerShell setup:

```powershell
$env:SECRET_KEY = "replace-with-a-long-random-secret"
$env:SHOPKEEPER_USERNAME = "shopkeeper"
$env:SHOPKEEPER_PASSWORD = "replace-with-a-strong-password"
$env:XEROX_UPI_NAME = "Xerox Shop"
```

## 11. Local Setup

### Prerequisites

- Python 3.11 or a compatible Python 3 runtime
- Windows PowerShell or another Python-enabled terminal
- Optional virtual environment

### Installation

```powershell
python -m venv .venv
& .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### Run

```powershell
python app.py
```

The development server listens on `0.0.0.0:5000` by default.

### Production

```powershell
gunicorn app:app
```

## 12. Test Coverage

The existing `test_app.py` suite uses Flask's test client and temporary SQLite and upload folders. It covers:

- Dashboard login requirement.
- Rejection of incorrect credentials.
- Login 503 response when credentials are not configured.
- Homepage shopkeeper login link.
- Uploaded order and pending payment appearance in the dashboard.
- Protected document downloads for authenticated shopkeepers.

Run the tests:

```powershell
& .\.venv\Scripts\python.exe -m unittest test_app.py
```

## 13. Security and Privacy Considerations

- Upload size is limited by Flask configuration.
- PDF filenames are sanitized.
- Only PDF extensions are accepted.
- Shopkeeper credentials are checked using `hmac.compare_digest`.
- Session login is required for dashboard and document download routes.
- Customer session state prevents preview/download access to a mismatched filename.
- Error cleanup removes invalid uploaded files.
- Use HTTPS in production.
- Set a persistent `SECRET_KEY`; a process-generated secret invalidates sessions after restart.
- Store strong shopkeeper credentials in deployment environment variables, not source code.
- PDF and QR directories should use persistent storage in deployed environments.
- Add a database-backed payment verification workflow before publishing payment-confirmed orders.

## 14. Limitations

- Payment status is not verified through a UPI API or payment gateway.
- There is no explicit mechanism in the dashboard to mark a pending payment as paid.
- There is no customer account or order lookup by order ID.
- The UPI payee ID is hard-coded in application code.
- Upload and QR files use local filesystem storage.
- SQLite is suitable for a small deployment but may require migration for high concurrency.
- Shopkeeper credentials are environment-based rather than stored in a user database.
- Browser PDF preview support depends on the client browser.

## 15. Recommended Enhancements

- Add payment gateway or UPI transaction verification.
- Add shopkeeper controls to approve or reject payments.
- Add order cancellation and document cleanup.
- Move files and the database to managed or persistent storage.
- Add password hashing and role-based accounts.
- Add logging and audit history for payment verification.
- Add CSRF protection and stronger HTTP security headers.
- Add automated tests for upload failures, copy limits, print totals, QR routes, and file access.
- Add pagination and filtering to the dashboard.
- Add background cleanup for abandoned orders and generated QR images.

## 16. Project Directory

```text
Xerox_QR_System/
|-- app.py
|-- test_app.py
|-- requirements.txt
|-- docs/
|   `-- PROJECT_DOCUMENT.md
|-- instance/
|   `-- orders.sqlite3
|-- uploads/
|-- static/
|   |-- css/
|   |   `-- style.css
|   |-- js/
|   |   `-- script.js
|   |-- qr/
|   `-- templates/
|       |-- index.html
|       |-- preview.html
|       |-- payment.html
|       |-- login.html
|       `-- dashboard.html
`-- .venv/
```

## 17. Deployment Checklist

- Configure `SECRET_KEY`, `SHOPKEEPER_USERNAME`, `SHOPKEEPER_PASSWORD`, and `XEROX_UPI_NAME`.
- Replace the default UPI payee ID with the shop's active UPI ID.
- Ensure `uploads/`, `static/qr/`, and `instance/` use persistent storage.
- Serve the application through Gunicorn or a production WSGI configuration.
- Enable HTTPS.
- Run the test suite before deployment.
- Verify PDF preview and QR generation on mobile and desktop browsers.
