"""
app.py — Cafe Order System (Flask + SQLite)
IT234 Introduction to Database | Mini-Project

วิธีรัน:
    python init_db.py     # สร้างฐานข้อมูล + ข้อมูลจำลอง (ครั้งแรก)
    python app.py         # เปิด http://127.0.0.1:5000
"""
import os
import sqlite3
from datetime import date

from flask import Flask, flash, g, redirect, render_template, request, url_for

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = "database.db"  # ต้องตรงกับ DB_NAME ใน init_db.py
DB_PATH = os.path.join(BASE_DIR, DB_NAME)

app = Flask(__name__)
app.secret_key = "it234-cafe-order-secret"  # ใช้กับ flash message

STATUSES = ["Pending", "Preparing", "Completed", "Cancelled"]
PAYMENTS = ["Cash", "Card", "QR"]


# ---------------------------------------------------------------- DB helpers
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")  # เปิดใช้ FK ทุก connection
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rows = cur.fetchall()
    return (rows[0] if rows else None) if one else rows


def execute(sql, args=()):
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur


# ----------------------------------------------------------------- Dashboard
@app.route("/")
def index():
    stats = {
        "customers": query("SELECT COUNT(*) AS n FROM customers", one=True)["n"],
        "menu": query("SELECT COUNT(*) AS n FROM menu_items", one=True)["n"],
        "orders": query("SELECT COUNT(*) AS n FROM orders", one=True)["n"],
        "revenue": query(
            """SELECT COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS s
               FROM orders o JOIN order_items oi ON o.order_id = oi.order_id
               WHERE o.status != 'Cancelled'""", one=True)["s"],
    }

    # JOIN 3 ตาราง: เมนูขายดี (order_items + menu_items + categories)
    top_items = query(
        """SELECT m.item_name, c.category_name,
                  SUM(oi.quantity) AS total_qty,
                  SUM(oi.quantity * oi.unit_price) AS total_sales
           FROM order_items oi
           JOIN menu_items m ON oi.item_id = m.item_id
           JOIN categories c ON m.category_id = c.category_id
           JOIN orders o ON oi.order_id = o.order_id
           WHERE o.status != 'Cancelled'
           GROUP BY m.item_id
           ORDER BY total_qty DESC, total_sales DESC
           LIMIT 5""")

    # ยอดขายแยกตามหมวด
    by_category = query(
        """SELECT c.category_name,
                  SUM(oi.quantity * oi.unit_price) AS total_sales
           FROM order_items oi
           JOIN menu_items m ON oi.item_id = m.item_id
           JOIN categories c ON m.category_id = c.category_id
           JOIN orders o ON oi.order_id = o.order_id
           WHERE o.status != 'Cancelled'
           GROUP BY c.category_id
           ORDER BY total_sales DESC""")

    # JOIN: ออเดอร์ล่าสุดพร้อมชื่อลูกค้าและยอดรวม
    recent_orders = query(
        """SELECT o.order_id, o.order_date, o.status, cu.full_name,
                  SUM(oi.quantity * oi.unit_price) AS total
           FROM orders o
           JOIN customers cu ON o.customer_id = cu.customer_id
           JOIN order_items oi ON o.order_id = oi.order_id
           GROUP BY o.order_id
           ORDER BY o.order_date DESC, o.order_id DESC
           LIMIT 5""")

    max_sales = max([r["total_sales"] for r in by_category], default=1)
    return render_template("index.html", stats=stats, top_items=top_items,
                           by_category=by_category, recent_orders=recent_orders,
                           max_sales=max_sales)


# ---------------------------------------------------------------- Categories
@app.route("/categories")
def categories():
    rows = query(
        """SELECT c.category_id, c.category_name, COUNT(m.item_id) AS item_count
           FROM categories c
           LEFT JOIN menu_items m ON c.category_id = m.category_id
           GROUP BY c.category_id ORDER BY c.category_id""")
    return render_template("categories.html", rows=rows)


@app.route("/categories/add", methods=["GET", "POST"])
def category_add():
    if request.method == "POST":
        name = request.form["category_name"].strip()
        if not name:
            flash("กรุณากรอกชื่อหมวดหมู่", "error")
        else:
            try:
                execute("INSERT INTO categories (category_name) VALUES (?)", (name,))
                flash("เพิ่มหมวดหมู่สำเร็จ", "success")
                return redirect(url_for("categories"))
            except sqlite3.IntegrityError:
                flash("ชื่อหมวดหมู่นี้มีอยู่แล้ว (UNIQUE)", "error")
    return render_template("category_form.html", cat=None)


@app.route("/categories/<int:cid>/edit", methods=["GET", "POST"])
def category_edit(cid):
    cat = query("SELECT * FROM categories WHERE category_id = ?", (cid,), one=True)
    if cat is None:
        flash("ไม่พบหมวดหมู่", "error")
        return redirect(url_for("categories"))
    if request.method == "POST":
        name = request.form["category_name"].strip()
        if not name:
            flash("กรุณากรอกชื่อหมวดหมู่", "error")
        else:
            try:
                execute("UPDATE categories SET category_name = ? WHERE category_id = ?",
                        (name, cid))
                flash("แก้ไขหมวดหมู่สำเร็จ", "success")
                return redirect(url_for("categories"))
            except sqlite3.IntegrityError:
                flash("ชื่อหมวดหมู่นี้มีอยู่แล้ว (UNIQUE)", "error")
    return render_template("category_form.html", cat=cat)


@app.route("/categories/<int:cid>/delete", methods=["POST"])
def category_delete(cid):
    try:
        execute("DELETE FROM categories WHERE category_id = ?", (cid,))
        flash("ลบหมวดหมู่สำเร็จ", "success")
    except sqlite3.IntegrityError:
        flash("ลบไม่ได้: ยังมีเมนูอยู่ในหมวดนี้ (Foreign Key RESTRICT)", "error")
    return redirect(url_for("categories"))


# ---------------------------------------------------------------- Menu items
def _menu_form_data():
    f = request.form
    name = f.get("item_name", "").strip()
    try:
        price = float(f.get("price", ""))
    except ValueError:
        price = 0
    return {
        "item_name": name,
        "category_id": f.get("category_id", type=int),
        "price": price,
        "is_available": 1 if f.get("is_available") else 0,
    }


@app.route("/menu")
def menu():
    rows = query(
        """SELECT m.item_id, m.item_name, c.category_name, m.price, m.is_available
           FROM menu_items m
           JOIN categories c ON m.category_id = c.category_id
           ORDER BY c.category_name, m.item_name""")
    return render_template("menu.html", rows=rows)


@app.route("/menu/add", methods=["GET", "POST"])
def menu_add():
    cats = query("SELECT * FROM categories ORDER BY category_name")
    item = None
    if request.method == "POST":
        d = _menu_form_data()
        item = d
        if not d["item_name"] or d["price"] <= 0 or not d["category_id"]:
            flash("กรุณากรอกชื่อเมนู เลือกหมวดหมู่ และใส่ราคามากกว่า 0", "error")
        else:
            try:
                execute(
                    """INSERT INTO menu_items (item_name, category_id, price, is_available)
                       VALUES (?, ?, ?, ?)""",
                    (d["item_name"], d["category_id"], d["price"], d["is_available"]))
                flash("เพิ่มเมนูสำเร็จ", "success")
                return redirect(url_for("menu"))
            except sqlite3.IntegrityError:
                flash("ชื่อเมนูนี้มีอยู่แล้ว (UNIQUE)", "error")
    return render_template("menu_form.html", item=item, cats=cats, editing=False)


@app.route("/menu/<int:iid>/edit", methods=["GET", "POST"])
def menu_edit(iid):
    item = query("SELECT * FROM menu_items WHERE item_id = ?", (iid,), one=True)
    if item is None:
        flash("ไม่พบเมนู", "error")
        return redirect(url_for("menu"))
    cats = query("SELECT * FROM categories ORDER BY category_name")
    if request.method == "POST":
        d = _menu_form_data()
        item = {**d, "item_id": iid}
        if not d["item_name"] or d["price"] <= 0 or not d["category_id"]:
            flash("กรุณากรอกข้อมูลให้ครบ และราคาต้องมากกว่า 0", "error")
        else:
            try:
                execute(
                    """UPDATE menu_items
                       SET item_name = ?, category_id = ?, price = ?, is_available = ?
                       WHERE item_id = ?""",
                    (d["item_name"], d["category_id"], d["price"], d["is_available"], iid))
                flash("แก้ไขเมนูสำเร็จ", "success")
                return redirect(url_for("menu"))
            except sqlite3.IntegrityError:
                flash("ชื่อเมนูนี้มีอยู่แล้ว (UNIQUE)", "error")
    return render_template("menu_form.html", item=item, cats=cats, editing=True)


@app.route("/menu/<int:iid>/delete", methods=["POST"])
def menu_delete(iid):
    try:
        execute("DELETE FROM menu_items WHERE item_id = ?", (iid,))
        flash("ลบเมนูสำเร็จ", "success")
    except sqlite3.IntegrityError:
        flash("ลบไม่ได้: เมนูนี้เคยถูกสั่งในออเดอร์แล้ว (ลองปิดสถานะ 'พร้อมขาย' แทน)", "error")
    return redirect(url_for("menu"))


# ----------------------------------------------------------------- Customers
@app.route("/customers")
def customers():
    rows = query(
        """SELECT cu.customer_id, cu.full_name, cu.phone, cu.email, cu.joined_date,
                  COUNT(o.order_id) AS order_count
           FROM customers cu
           LEFT JOIN orders o ON cu.customer_id = o.customer_id
           GROUP BY cu.customer_id ORDER BY cu.customer_id""")
    return render_template("customers.html", rows=rows)


@app.route("/customers/add", methods=["GET", "POST"])
def customer_add():
    cust = None
    if request.method == "POST":
        name = request.form["full_name"].strip()
        phone = request.form["phone"].strip()
        email = request.form.get("email", "").strip() or None  # ว่าง = NULL
        cust = {"full_name": name, "phone": phone, "email": email or ""}
        if not name or not phone:
            flash("กรุณากรอกชื่อและเบอร์โทร", "error")
        else:
            try:
                execute(
                    """INSERT INTO customers (full_name, phone, email, joined_date)
                       VALUES (?, ?, ?, ?)""",
                    (name, phone, email, date.today().isoformat()))
                flash("เพิ่มลูกค้าสำเร็จ", "success")
                return redirect(url_for("customers"))
            except sqlite3.IntegrityError:
                flash("เบอร์โทรหรืออีเมลนี้มีอยู่แล้ว (UNIQUE)", "error")
    return render_template("customer_form.html", cust=cust, editing=False)


@app.route("/customers/<int:cid>/edit", methods=["GET", "POST"])
def customer_edit(cid):
    cust = query("SELECT * FROM customers WHERE customer_id = ?", (cid,), one=True)
    if cust is None:
        flash("ไม่พบลูกค้า", "error")
        return redirect(url_for("customers"))
    if request.method == "POST":
        name = request.form["full_name"].strip()
        phone = request.form["phone"].strip()
        email = request.form.get("email", "").strip() or None
        cust = {"customer_id": cid, "full_name": name, "phone": phone, "email": email or ""}
        if not name or not phone:
            flash("กรุณากรอกชื่อและเบอร์โทร", "error")
        else:
            try:
                execute(
                    """UPDATE customers SET full_name = ?, phone = ?, email = ?
                       WHERE customer_id = ?""",
                    (name, phone, email, cid))
                flash("แก้ไขข้อมูลลูกค้าสำเร็จ", "success")
                return redirect(url_for("customers"))
            except sqlite3.IntegrityError:
                flash("เบอร์โทรหรืออีเมลนี้มีอยู่แล้ว (UNIQUE)", "error")
    return render_template("customer_form.html", cust=cust, editing=True)


@app.route("/customers/<int:cid>/delete", methods=["POST"])
def customer_delete(cid):
    try:
        execute("DELETE FROM customers WHERE customer_id = ?", (cid,))
        flash("ลบลูกค้าสำเร็จ", "success")
    except sqlite3.IntegrityError:
        flash("ลบไม่ได้: ลูกค้าคนนี้มีประวัติออเดอร์อยู่ (Foreign Key RESTRICT)", "error")
    return redirect(url_for("customers"))


# -------------------------------------------------------------------- Orders
@app.route("/orders")
def orders():
    rows = query(
        """SELECT o.order_id, o.order_date, o.status, o.payment_method,
                  cu.full_name,
                  COALESCE(SUM(oi.quantity), 0) AS total_qty,
                  COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS total
           FROM orders o
           JOIN customers cu ON o.customer_id = cu.customer_id
           LEFT JOIN order_items oi ON o.order_id = oi.order_id
           GROUP BY o.order_id
           ORDER BY o.order_date DESC, o.order_id DESC""")
    return render_template("orders.html", rows=rows)


@app.route("/orders/<int:oid>")
def order_detail(oid):
    order = query(
        """SELECT o.*, cu.full_name, cu.phone
           FROM orders o JOIN customers cu ON o.customer_id = cu.customer_id
           WHERE o.order_id = ?""", (oid,), one=True)
    if order is None:
        flash("ไม่พบออเดอร์", "error")
        return redirect(url_for("orders"))
    # JOIN 3 ตาราง: order_items + menu_items + categories
    lines = query(
        """SELECT m.item_name, c.category_name, oi.quantity, oi.unit_price,
                  oi.quantity * oi.unit_price AS line_total
           FROM order_items oi
           JOIN menu_items m ON oi.item_id = m.item_id
           JOIN categories c ON m.category_id = c.category_id
           WHERE oi.order_id = ?""", (oid,))
    total = sum(l["line_total"] for l in lines)
    return render_template("order_detail.html", order=order, lines=lines, total=total)


def _parse_quantities():
    """อ่านจำนวนจากฟอร์ม (ช่อง qty_<item_id>) คืนค่า {item_id: qty} เฉพาะ qty > 0"""
    result = {}
    for key, val in request.form.items():
        if key.startswith("qty_"):
            try:
                qty = int(val)
            except ValueError:
                qty = 0
            if qty > 0:
                result[int(key[4:])] = qty
    return result


def _order_form_context(order, existing_qty):
    return {
        "order": order,
        "customers": query("SELECT customer_id, full_name FROM customers ORDER BY full_name"),
        "items": query(
            """SELECT m.item_id, m.item_name, m.price, m.is_available, c.category_name
               FROM menu_items m JOIN categories c ON m.category_id = c.category_id
               ORDER BY c.category_name, m.item_name"""),
        "existing_qty": existing_qty,
        "statuses": STATUSES,
        "payments": PAYMENTS,
    }


@app.route("/orders/add", methods=["GET", "POST"])
def order_add():
    if request.method == "POST":
        customer_id = request.form.get("customer_id", type=int)
        qtys = _parse_quantities()
        order = {"customer_id": customer_id,
                 "order_date": request.form.get("order_date") or date.today().isoformat(),
                 "status": request.form.get("status", "Pending"),
                 "payment_method": request.form.get("payment_method", "Cash")}
        if not customer_id or not qtys:
            flash("กรุณาเลือกลูกค้า และใส่จำนวนอย่างน้อย 1 เมนู", "error")
        else:
            db = get_db()
            try:
                cur = db.execute(
                    """INSERT INTO orders (customer_id, order_date, status, payment_method)
                       VALUES (?, ?, ?, ?)""",
                    (customer_id, order["order_date"], order["status"], order["payment_method"]))
                new_id = cur.lastrowid
                for item_id, qty in qtys.items():
                    price = db.execute("SELECT price FROM menu_items WHERE item_id = ?",
                                       (item_id,)).fetchone()["price"]
                    db.execute(
                        """INSERT INTO order_items (order_id, item_id, quantity, unit_price)
                           VALUES (?, ?, ?, ?)""", (new_id, item_id, qty, price))
                db.commit()
                flash(f"สร้างออเดอร์ #{new_id} สำเร็จ", "success")
                return redirect(url_for("order_detail", oid=new_id))
            except sqlite3.IntegrityError as e:
                db.rollback()
                flash(f"บันทึกไม่สำเร็จ: {e}", "error")
        return render_template("order_form.html", editing=False,
                               **_order_form_context(order, qtys))
    order = {"customer_id": None, "order_date": date.today().isoformat(),
             "status": "Pending", "payment_method": "Cash"}
    return render_template("order_form.html", editing=False,
                           **_order_form_context(order, {}))


@app.route("/orders/<int:oid>/edit", methods=["GET", "POST"])
def order_edit(oid):
    order = query("SELECT * FROM orders WHERE order_id = ?", (oid,), one=True)
    if order is None:
        flash("ไม่พบออเดอร์", "error")
        return redirect(url_for("orders"))
    old_lines = {r["item_id"]: r for r in query(
        "SELECT item_id, quantity, unit_price FROM order_items WHERE order_id = ?", (oid,))}

    if request.method == "POST":
        customer_id = request.form.get("customer_id", type=int)
        qtys = _parse_quantities()
        new_order = {"order_id": oid, "customer_id": customer_id,
                     "order_date": request.form.get("order_date") or order["order_date"],
                     "status": request.form.get("status", order["status"]),
                     "payment_method": request.form.get("payment_method", order["payment_method"])}
        if not customer_id or not qtys:
            flash("กรุณาเลือกลูกค้า และใส่จำนวนอย่างน้อย 1 เมนู", "error")
            return render_template("order_form.html", editing=True,
                                   **_order_form_context(new_order, qtys))
        db = get_db()
        try:
            db.execute(
                """UPDATE orders SET customer_id = ?, order_date = ?, status = ?,
                          payment_method = ? WHERE order_id = ?""",
                (customer_id, new_order["order_date"], new_order["status"],
                 new_order["payment_method"], oid))
            db.execute("DELETE FROM order_items WHERE order_id = ?", (oid,))
            for item_id, qty in qtys.items():
                if item_id in old_lines:        # เมนูเดิม คงราคา ณ วันที่สั่งไว้
                    price = old_lines[item_id]["unit_price"]
                else:                            # เมนูใหม่ ใช้ราคาปัจจุบัน
                    price = db.execute("SELECT price FROM menu_items WHERE item_id = ?",
                                       (item_id,)).fetchone()["price"]
                db.execute(
                    """INSERT INTO order_items (order_id, item_id, quantity, unit_price)
                       VALUES (?, ?, ?, ?)""", (oid, item_id, qty, price))
            db.commit()
            flash("แก้ไขออเดอร์สำเร็จ", "success")
            return redirect(url_for("order_detail", oid=oid))
        except sqlite3.IntegrityError as e:
            db.rollback()
            flash(f"บันทึกไม่สำเร็จ: {e}", "error")
            return render_template("order_form.html", editing=True,
                                   **_order_form_context(new_order, qtys))

    existing_qty = {iid: r["quantity"] for iid, r in old_lines.items()}
    return render_template("order_form.html", editing=True,
                           **_order_form_context(order, existing_qty))


@app.route("/orders/<int:oid>/delete", methods=["POST"])
def order_delete(oid):
    # order_items ถูกลบอัตโนมัติด้วย ON DELETE CASCADE
    execute("DELETE FROM orders WHERE order_id = ?", (oid,))
    flash(f"ลบออเดอร์ #{oid} สำเร็จ", "success")
    return redirect(url_for("orders"))


if __name__ == "__main__":
    if not os.path.exists(DB_PATH):
        raise SystemExit("ไม่พบไฟล์ฐานข้อมูล กรุณารัน: python init_db.py ก่อน")
    app.run(debug=True)
