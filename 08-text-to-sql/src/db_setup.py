"""Create sample Chinook-like database for testing."""
import sqlite3
from pathlib import Path

DB = Path(__file__).parent.parent / "sample.db"

conn = sqlite3.connect(DB)
conn.executescript("""
CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY, name TEXT, email TEXT, country TEXT, total_purchases REAL);
CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT, category TEXT, price REAL, stock INT);
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, customer_id INT, product_id INT, quantity INT, order_date TEXT, status TEXT);

INSERT OR IGNORE INTO customers VALUES
  (1,'Alice Johnson','alice@example.com','USA',2500.00),
  (2,'Bob Smith','bob@example.com','UK',1200.00),
  (3,'Carol White','carol@example.com','Canada',3100.00),
  (4,'Dan Brown','dan@example.com','USA',800.00),
  (5,'Eva Green','eva@example.com','France',4200.00);

INSERT OR IGNORE INTO products VALUES
  (1,'Laptop Pro','Electronics',1299.99,45),
  (2,'Wireless Mouse','Electronics',29.99,200),
  (3,'Desk Chair','Furniture',399.99,30),
  (4,'Monitor 4K','Electronics',699.99,60),
  (5,'Standing Desk','Furniture',899.99,15);

INSERT OR IGNORE INTO orders VALUES
  (1,1,1,1,'2024-01-10','completed'),
  (2,1,2,2,'2024-01-15','completed'),
  (3,2,3,1,'2024-01-20','pending'),
  (4,3,4,1,'2024-02-01','completed'),
  (5,5,1,2,'2024-02-10','completed'),
  (6,5,5,1,'2024-02-15','shipped'),
  (7,4,2,3,'2024-03-01','completed');
""")
conn.commit(); conn.close()
print(f"✅ Sample database created at {DB}")
