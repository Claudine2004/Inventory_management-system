import pytest

from app import app
from database import connect_db


@pytest.fixture
def client():
    app.config["TESTING"] = True
    app.config["SECRET_KEY"] = "test-secret-key"

    connection = connect_db()
    connection.execute("DELETE FROM transactions")
    connection.execute("DELETE FROM products")
    connection.commit()
    connection.close()

    return app.test_client()


def authenticate(client, csrf=True):
    connection = connect_db()
    user = connection.execute(
        "SELECT id, username FROM users WHERE username = ?",
        ("Claudine",)
    ).fetchone()
    connection.close()

    with client.session_transaction() as session:
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        if csrf:
            session["csrf_token"] = "test-csrf-token"


def test_login_page_loads(client):
    response = client.get("/login")
    assert response.status_code == 200


def test_dashboard_redirects_without_login(client):
    response = client.get("/")
    assert response.status_code == 302
    assert "/login" in response.location


def test_successful_login(client):
    with client.session_transaction() as session:
        session["csrf_token"] = "test-csrf-token"

    response = client.post(
        "/login",
        data={
            "username": "Claudine",
            "password": "password",
            "csrf_token": "test-csrf-token"
        }
    )

    assert response.status_code == 302

    with client.session_transaction() as session:
        assert session["username"] == "Claudine"


def test_invalid_login(client):
    with client.session_transaction() as session:
        session["csrf_token"] = "test-csrf-token"

    response = client.post(
        "/login",
        data={
            "username": "wrong-user",
            "password": "wrong-password",
            "csrf_token": "test-csrf-token"
        }
    )

    assert response.status_code == 200
    assert b"username or password is incorrect" in response.data


def test_add_product(client):
    authenticate(client)

    response = client.post(
        "/products/add",
        data={
            "name": "Test Laptop",
            "category": "Electronics",
            "price": "750.00",
            "quantity": "10",
            "min_stock": "2",
            "csrf_token": "test-csrf-token"
        }
    )

    assert response.status_code == 302

    connection = connect_db()
    product = connection.execute(
        "SELECT * FROM products WHERE name = ?",
        ("Test Laptop",)
    ).fetchone()
    connection.close()

    assert product is not None
    assert product["quantity"] == 10


def test_stock_movement(client):
    authenticate(client)

    connection = connect_db()
    cursor = connection.execute(
        "INSERT INTO products (name, category, price, quantity, min_stock) VALUES (?, ?, ?, ?, ?)",
        ("Test Phone", "Electronics", 300, 10, 2)
    )
    product_id = cursor.lastrowid
    connection.commit()
    connection.close()

    response = client.post(
        "/stock/stock_out",
        data={
            "product_id": str(product_id),
            "quantity": "3",
            "csrf_token": "test-csrf-token"
        }
    )

    assert response.status_code == 302

    connection = connect_db()
    product = connection.execute(
        "SELECT quantity FROM products WHERE id = ?",
        (product_id,)
    ).fetchone()
    connection.close()

    assert product["quantity"] == 7


def test_csrf_protection(client):
    authenticate(client, csrf=False)

    response = client.post(
        "/products/add",
        data={
            "name": "Unauthorized Product",
            "category": "Test",
            "price": "10",
            "quantity": "1",
            "min_stock": "1"
        }
    )

    assert response.status_code == 400
