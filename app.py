import hmac
import math
import os
import secrets
import sqlite3

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database import change_stock, connect_db, create_tables


app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or os.urandom(32)
create_tables()


def product_form_values():
    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()
    if not name or len(name) > 160:
        raise ValueError("Product name is required and must be at most 160 characters.")
    if len(category) > 100:
        raise ValueError("Category must be at most 100 characters.")
    try:
        price = float(request.form.get("price", ""))
        quantity = int(request.form.get("quantity", "0"))
        min_stock = int(request.form.get("min_stock", "5"))
    except ValueError:
        raise ValueError("Price must be a number; stock quantities must be whole numbers.")
    if not math.isfinite(price) or price < 0 or quantity < 0 or min_stock < 0:
        raise ValueError("Price must be finite and stock values cannot be negative.")
    if quantity > 2_147_483_647 or min_stock > 2_147_483_647:
        raise ValueError("Stock values are too large.")
    return name, category, price, quantity, min_stock


@app.before_request
def protect_state_changes():
    if request.method == "POST" and (
        session.get("user_id") or request.endpoint == "login"
    ):
        submitted = request.form.get("csrf_token", "")
        expected = session.get("csrf_token", "")
        if not expected or not hmac.compare_digest(submitted, expected):
            abort(400)


@app.before_request
def require_login():
    if request.endpoint not in {"login", "static"} and not session.get("user_id"):
        flash("Sign in to access the inventory system.", "warning")
        return redirect(url_for("login", next=request.full_path))


@app.context_processor
def csrf_context():
    token = session.setdefault("csrf_token", secrets.token_urlsafe(32))
    return {"csrf_token": token}


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("index"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        connection = connect_db()
        try:
            user = connection.execute(
                "SELECT id, username, password_hash FROM users WHERE username = ?",
                (username,),
            ).fetchone()
        finally:
            connection.close()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("The username or password is incorrect.", "danger")
        else:
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            destination = request.args.get("next", "")
            if (
                not destination.startswith("/")
                or destination.startswith("//")
                or "\\" in destination
            ):
                destination = url_for("index")
            return redirect(destination)
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("login"))


@app.route("/", methods=["GET"])
def index():
    search = request.args.get("q", "").strip()
    show_low = request.args.get("low") == "1"
    conditions = []
    values = []
    if search:
        conditions.append("name LIKE ?")
        values.append(f"%{search}%")
    if show_low:
        conditions.append("quantity <= min_stock")
    sql = "SELECT * FROM products"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY id DESC"

    connection = connect_db()
    try:
        products = connection.execute(sql, values).fetchall()
        stats = connection.execute(
            """
            SELECT COUNT(*) AS product_count,
                   COALESCE(SUM(quantity), 0) AS total_stock,
                   COALESCE(SUM(quantity <= min_stock), 0) AS low_stock_count
            FROM products
            """
        ).fetchone()
        transactions = connection.execute(
            """
            SELECT t.*, p.name AS product_name
            FROM transactions t JOIN products p ON p.id = t.product_id
            ORDER BY t.id DESC LIMIT 8
            """
        ).fetchall()
    finally:
        connection.close()
    return render_template(
        "index.html",
        products=products,
        stats=stats,
        transactions=transactions,
        search=search,
        show_low=show_low,
    )


@app.route("/products/add", methods=["POST"])
def add_product():
    try:
        name, category, price, quantity, min_stock = product_form_values()
        connection = connect_db()
        try:
            cursor = connection.execute(
                """
                INSERT INTO products (name, category, price, quantity, min_stock)
                VALUES (?, ?, ?, ?, ?)
                """,
                (name, category, price, quantity, min_stock),
            )
            if quantity:
                connection.execute(
                    """
                    INSERT INTO transactions (product_id, type, quantity)
                    VALUES (?, 'stock_in', ?)
                    """,
                    (cursor.lastrowid, quantity),
                )
            connection.commit()
        finally:
            connection.close()
        flash("Product added.", "success")
    except ValueError as error:
        flash(str(error), "danger")
    return redirect(url_for("index"))


@app.route("/products/<int:product_id>/edit", methods=["POST"])
def edit_product(product_id):
    try:
        name, category, price, _quantity, min_stock = product_form_values()
        connection = connect_db()
        try:
            connection.execute(
                """
                UPDATE products SET name = ?, category = ?, price = ?, min_stock = ?
                WHERE id = ?
                """,
                (name, category, price, min_stock, product_id),
            )
            connection.commit()
        finally:
            connection.close()
        flash("Product updated.", "success")
    except ValueError as error:
        flash(str(error), "danger")
    return redirect(url_for("index"))


@app.route("/products/<int:product_id>/delete", methods=["POST"])
def delete_product(product_id):
    connection = connect_db()
    try:
        connection.execute("DELETE FROM products WHERE id = ?", (product_id,))
        connection.commit()
        flash("Product deleted.", "success")
    except sqlite3.IntegrityError:
        connection.rollback()
        flash("This product has stock history and cannot be deleted.", "danger")
    finally:
        connection.close()
    return redirect(url_for("index"))


@app.route("/stock/<transaction_type>", methods=["POST"])
def stock_movement(transaction_type):
    try:
        product_id = int(request.form.get("product_id", ""))
        quantity = int(request.form.get("quantity", ""))
        if quantity > 2_147_483_647:
            raise ValueError("Quantity is too large.")
        change_stock(product_id, transaction_type, quantity)
        flash("Stock movement recorded.", "success")
    except ValueError as error:
        flash(str(error) or "Enter a valid product and quantity.", "danger")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=int(os.environ.get("PORT", "5050")),
        debug=os.environ.get("FLASK_DEBUG", "").lower() == "true",
    )
