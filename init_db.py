"""
init_db.py — สร้างฐานข้อมูล SQLite และเพิ่มข้อมูลจำลอง (Mock Data)
Cafe Order System | IT234 Mini-Project

วิธีรัน:  python init_db.py
(รันซ้ำได้ จะลบฐานข้อมูลเก่าแล้วสร้างใหม่)
"""
import os
import random
import sqlite3
from datetime import date, timedelta

# ชื่อไฟล์ฐานข้อมูล — เอกสารอาจารย์ระบุทั้ง database.db และ Smart_Office.db
# ถ้าอาจารย์ให้ใช้ชื่ออื่น แก้ที่นี่ และที่ DB_NAME ใน app.py ให้ตรงกัน
DB_NAME = "database.db"
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), DB_NAME)

SCHEMA = """
PRAGMA foreign_keys = ON;

-- 1) หมวดหมู่เมนู
CREATE TABLE categories (
    category_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    category_name TEXT NOT NULL UNIQUE
);

-- 2) ลูกค้า
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name   TEXT NOT NULL,
    phone       TEXT NOT NULL UNIQUE,
    email       TEXT UNIQUE,                       -- ไม่บังคับ (อนุญาต NULL)
    joined_date TEXT NOT NULL DEFAULT (date('now'))
);

-- 3) เมนูอาหาร/เครื่องดื่ม  (Categories 1:N Menu_Items)
CREATE TABLE menu_items (
    item_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    item_name    TEXT NOT NULL UNIQUE,
    category_id  INTEGER NOT NULL,
    price        REAL NOT NULL CHECK (price > 0),
    is_available INTEGER NOT NULL DEFAULT 1 CHECK (is_available IN (0, 1)),
    FOREIGN KEY (category_id) REFERENCES categories(category_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

-- 4) ออเดอร์  (Customers 1:N Orders)
CREATE TABLE orders (
    order_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id    INTEGER NOT NULL,
    order_date     TEXT NOT NULL,
    status         TEXT NOT NULL DEFAULT 'Pending'
                   CHECK (status IN ('Pending', 'Preparing', 'Completed', 'Cancelled')),
    payment_method TEXT NOT NULL DEFAULT 'Cash'
                   CHECK (payment_method IN ('Cash', 'Card', 'QR')),
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

-- 5) รายการในออเดอร์  (ตารางเชื่อม Orders M:N Menu_Items)
CREATE TABLE order_items (
    order_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id      INTEGER NOT NULL,
    item_id       INTEGER NOT NULL,
    quantity      INTEGER NOT NULL CHECK (quantity > 0),
    unit_price    REAL NOT NULL CHECK (unit_price > 0),   -- เก็บราคา ณ วันที่สั่ง
    UNIQUE (order_id, item_id),
    FOREIGN KEY (order_id) REFERENCES orders(order_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    FOREIGN KEY (item_id) REFERENCES menu_items(item_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
);
"""

CATEGORIES = [
    "Coffee", "Tea", "Smoothie", "Soda", "Cocoa",
    "Bakery", "Cake", "Sandwich", "Snack", "Seasonal",
]

CUSTOMERS = [
    ("สมชาย ใจดี", "0811111111", "somchai@example.com"),
    ("สมหญิง รักเรียน", "0822222222", "somying@example.com"),
    ("วิชัย มั่นคง", "0833333333", "wichai@example.com"),
    ("มาลี สุขสันต์", "0844444444", None),
    ("ประเสริฐ ทองดี", "0855555555", "prasert@example.com"),
    ("กานดา แสนสุข", "0866666666", "kanda@example.com"),
    ("ธนากร เจริญผล", "0877777777", None),
    ("นภัสสร พึ่งบุญ", "0888888888", "napatsorn@example.com"),
    ("อนุชา คงเพชร", "0899999999", "anucha@example.com"),
    ("พิมพ์ชนก ศรีสวัสดิ์", "0810000001", None),
    ("ปกรณ์ วงศ์ไทย", "0810000002", "pakorn@example.com"),
    ("ชลธิชา บุญมี", "0810000003", "chonticha@example.com"),
]

# (ชื่อเมนู, ชื่อหมวด, ราคา, พร้อมขาย)
MENU = [
    ("Americano", "Coffee", 55, 1),
    ("Latte", "Coffee", 65, 1),
    ("Cappuccino", "Coffee", 65, 1),
    ("Espresso", "Coffee", 50, 1),
    ("Thai Milk Tea", "Tea", 50, 1),
    ("Green Tea Latte", "Tea", 65, 1),
    ("Lemon Tea", "Tea", 45, 1),
    ("Strawberry Smoothie", "Smoothie", 70, 1),
    ("Mango Smoothie", "Smoothie", 70, 1),
    ("Lemon Soda", "Soda", 45, 1),
    ("Blue Hawaii Soda", "Soda", 50, 1),
    ("Hot Cocoa", "Cocoa", 55, 1),
    ("Iced Cocoa", "Cocoa", 60, 1),
    ("Butter Croissant", "Bakery", 55, 1),
    ("Chocolate Muffin", "Bakery", 45, 1),
    ("Cheesecake", "Cake", 95, 1),
    ("Chocolate Lava Cake", "Cake", 110, 1),
    ("Ham & Cheese Sandwich", "Sandwich", 75, 1),
    ("French Fries", "Snack", 60, 1),
    ("Pumpkin Spice Latte", "Seasonal", 85, 0),
]

STATUSES = ["Completed"] * 10 + ["Preparing"] * 2 + ["Pending"] * 2 + ["Cancelled"]
PAYMENTS = ["Cash", "Card", "QR"]


def main():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    conn.execute("PRAGMA foreign_keys = ON")
    cur = conn.cursor()
    rnd = random.Random(234)  # seed คงที่ ให้ข้อมูลเหมือนเดิมทุกครั้ง

    cur.executemany("INSERT INTO categories (category_name) VALUES (?)",
                    [(c,) for c in CATEGORIES])
    cat_id = {name: i for i, name in enumerate(CATEGORIES, start=1)}

    today = date.today()
    cur.executemany(
        "INSERT INTO customers (full_name, phone, email, joined_date) VALUES (?, ?, ?, ?)",
        [(n, p, e, (today - timedelta(days=rnd.randint(30, 400))).isoformat())
         for n, p, e in CUSTOMERS])

    cur.executemany(
        "INSERT INTO menu_items (item_name, category_id, price, is_available) VALUES (?, ?, ?, ?)",
        [(n, cat_id[c], p, a) for n, c, p, a in MENU])

    # ออเดอร์ 15 รายการ
    prices = {i: p for i, (_, _, p, _) in enumerate(MENU, start=1)}
    available_ids = [i for i, (_, _, _, a) in enumerate(MENU, start=1) if a == 1]
    n_orders = 15
    for k in range(n_orders):
        customer_id = (k % len(CUSTOMERS)) + 1
        order_date = (today - timedelta(days=rnd.randint(0, 13))).isoformat()
        cur.execute(
            "INSERT INTO orders (customer_id, order_date, status, payment_method) VALUES (?, ?, ?, ?)",
            (customer_id, order_date, STATUSES[k], rnd.choice(PAYMENTS)))
        order_id = cur.lastrowid
        for item_id in rnd.sample(available_ids, rnd.randint(2, 3)):
            cur.execute(
                "INSERT INTO order_items (order_id, item_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
                (order_id, item_id, rnd.randint(1, 3), prices[item_id]))

    conn.commit()

    print(f"สร้างฐานข้อมูลสำเร็จ: {DB_PATH}")
    total = 0
    for t in ("categories", "customers", "menu_items", "orders", "order_items"):
        n = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        total += n
        print(f"  {t:<12} {n:>3} records")
    print(f"  {'รวม':<12} {total:>3} records")
    conn.close()


if __name__ == "__main__":
    main()
