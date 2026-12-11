import os
import re
import tempfile
import unittest
from pathlib import Path


TEMP_DIRECTORY = tempfile.TemporaryDirectory()
os.environ["IMS_DATABASE"] = str(Path(TEMP_DIRECTORY.name) / "auth-test.db")

from app import app
from database import connect_db
from werkzeug.security import check_password_hash


class AuthenticationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config.update(TESTING=True, SECRET_KEY="authentication-tests")

    def setUp(self):
        self.client = app.test_client()

    def csrf_token(self):
        page = self.client.get("/login")
        self.assertEqual(page.status_code, 200)
        match = re.search(rb'name="csrf_token" value="([^"]+)"', page.data)
        self.assertIsNotNone(match)
        return match.group(1).decode()

    def test_seeded_password_is_hashed(self):
        connection = connect_db()
        try:
            user = connection.execute(
                "SELECT username, password_hash FROM users WHERE username = ?",
                ("Claudine",),
            ).fetchone()
        finally:
            connection.close()

        self.assertEqual(user["username"], "Claudine")
        self.assertNotEqual(user["password_hash"], "password")
        self.assertTrue(check_password_hash(user["password_hash"], "password"))

    def test_dashboard_requires_login_and_valid_credentials_sign_in(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

        response = self.client.post(
            "/login",
            data={
                "csrf_token": self.csrf_token(),
                "username": "Claudine",
                "password": "password",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_invalid_password_does_not_authenticate(self):
        self.client.post(
            "/login",
            data={
                "csrf_token": self.csrf_token(),
                "username": "Claudine",
                "password": "wrong-password",
            },
        )
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_logout_clears_session(self):
        self.client.post(
            "/login",
            data={
                "csrf_token": self.csrf_token(),
                "username": "Claudine",
                "password": "password",
            },
        )
        dashboard = self.client.get("/")
        token = re.search(rb'name="csrf_token" value="([^"]+)"', dashboard.data)
        self.assertIsNotNone(token)

        response = self.client.post(
            "/logout", data={"csrf_token": token.group(1).decode()}
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])
        self.assertIn("/login", self.client.get("/").headers["Location"])


if __name__ == "__main__":
    unittest.main()
