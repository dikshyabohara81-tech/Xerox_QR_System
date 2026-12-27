import io
import os
import tempfile
import unittest

from pypdf import PdfWriter

import app as quickprint


class ShopkeeperDashboardTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_database = quickprint.app.config["DATABASE"]
        self.original_testing = quickprint.app.config.get("TESTING", False)
        self.original_upload_folder = quickprint.UPLOAD_FOLDER
        self.original_qr_folder = quickprint.QR_FOLDER
        quickprint.UPLOAD_FOLDER = os.path.join(self.temp_dir.name, "uploads")
        quickprint.QR_FOLDER = os.path.join(self.temp_dir.name, "qr")
        os.makedirs(quickprint.UPLOAD_FOLDER)
        os.makedirs(quickprint.QR_FOLDER)
        quickprint.app.config.update(
            DATABASE=os.path.join(self.temp_dir.name, "orders.sqlite3"),
            TESTING=True,
        )
        self.original_username = quickprint.SHOPKEEPER_USERNAME
        self.original_password = quickprint.SHOPKEEPER_PASSWORD
        quickprint.SHOPKEEPER_USERNAME = "shopkeeper"
        quickprint.SHOPKEEPER_PASSWORD = "test-password"
        quickprint.initialize_database()

    def tearDown(self):
        quickprint.app.config["DATABASE"] = self.original_database
        quickprint.app.config["TESTING"] = self.original_testing
        quickprint.SHOPKEEPER_USERNAME = self.original_username
        quickprint.SHOPKEEPER_PASSWORD = self.original_password
        quickprint.UPLOAD_FOLDER = self.original_upload_folder
        quickprint.QR_FOLDER = self.original_qr_folder
        self.temp_dir.cleanup()

    def test_dashboard_requires_login_and_rejects_bad_credentials(self):
        client = quickprint.app.test_client()

        response = client.get("/shopkeeper/dashboard")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/shopkeeper/login", response.headers["Location"])

        response = client.post(
            "/shopkeeper/login",
            data={"username": "shopkeeper", "password": "wrong"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Incorrect username or password.", response.data)

        response = client.post(
            "/shopkeeper/login",
            data={"username": "shopkeeper", "password": "test-password"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            client.get("/shopkeeper/dashboard").status_code,
            200,
        )

    def test_login_is_disabled_when_credentials_are_not_configured(self):
        quickprint.SHOPKEEPER_USERNAME = ""
        quickprint.SHOPKEEPER_PASSWORD = ""

        response = quickprint.app.test_client().post(
            "/shopkeeper/login",
            data={"username": "shopkeeper", "password": "test-password"},
        )

        self.assertEqual(response.status_code, 503)
        self.assertIn(b"not configured", response.data)

    def test_homepage_links_to_shopkeeper_login(self):
        response = quickprint.app.test_client().get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'href="/shopkeeper/login"', response.data)
        self.assertIn(b"Shopkeeper login", response.data)

    def test_uploaded_order_and_pending_payment_appear_in_dashboard(self):
        customer = quickprint.app.test_client()
        writer = PdfWriter()
        writer.add_blank_page(width=72, height=72)
        pdf = io.BytesIO()
        writer.write(pdf)

        response = customer.post(
            "/upload",
            data={"document": (io.BytesIO(pdf.getvalue()), "receipt.pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 302)

        response = customer.post(
            "/payment",
            data={"print_type": "bw", "copies": "2"},
        )
        self.assertEqual(response.status_code, 200)

        with customer.session_transaction() as customer_session:
            filename = customer_session["order"]["filename"]
        shopkeeper = quickprint.app.test_client()
        document_url = "/shopkeeper/document/{}".format(filename)
        self.assertEqual(shopkeeper.get(document_url).status_code, 302)
        shopkeeper.post(
            "/shopkeeper/login",
            data={"username": "shopkeeper", "password": "test-password"},
        )
        response = shopkeeper.get("/shopkeeper/dashboard")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"receipt.pdf", response.data)
        self.assertIn(b"Pending", response.data)
        self.assertIn(b"4.00", response.data)
        document = shopkeeper.get(document_url)
        self.assertEqual(document.status_code, 200)
        self.assertIn(
            "attachment; filename=receipt.pdf",
            document.headers["Content-Disposition"],
        )
        document.close()


if __name__ == "__main__":
    unittest.main()
