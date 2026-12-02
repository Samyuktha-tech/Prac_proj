import os
from pathlib import Path

import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))

DATABASE_URL = os.getenv("DATABASE_URL")


def get_db_connection():
    if not DATABASE_URL:
        raise ValueError("DATABASE_URL is missing.")

    return psycopg2.connect(DATABASE_URL)


def initialize_database():
    from data import menu_items, orders

    conn = get_db_connection()

    try:
        with conn.cursor() as cur:

            # Create menu table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS menu_items (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    price NUMERIC(10, 2) NOT NULL,
                    category VARCHAR(50) NOT NULL
                )
            """)

            # Create orders table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS orders (
                    id SERIAL PRIMARY KEY,
                    customer_name VARCHAR(100) NOT NULL,
                    menu_item_id INTEGER NOT NULL,
                    food_name VARCHAR(100) NOT NULL,
                    quantity INTEGER NOT NULL,
                    total_amount NUMERIC(10, 2) NOT NULL,
                    status VARCHAR(20) NOT NULL
                )
            """)

            # Insert sample menu data only when table is empty
            cur.execute("SELECT COUNT(*) FROM menu_items")
            if cur.fetchone()[0] == 0:
                for item in menu_items:
                    cur.execute("""
                        INSERT INTO menu_items (id, name, price, category)
                        VALUES (%s, %s, %s, %s)
                    """, (
                        item["id"], item["name"],
                        item["price"], item["category"]
                    ))

                cur.execute("""
                    SELECT setval(
                        pg_get_serial_sequence('menu_items', 'id'),
                        COALESCE((SELECT MAX(id) FROM menu_items), 1)
                    )
                """)

            # Insert sample orders only when table is empty
            cur.execute("SELECT COUNT(*) FROM orders")
            if cur.fetchone()[0] == 0:
                for order in orders:
                    cur.execute("""
                        INSERT INTO orders (
                            id, customer_name, menu_item_id,
                            food_name, quantity, total_amount, status
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """, (
                        order["id"], order["customer_name"],
                        order["menu_item_id"], order["food_name"],
                        order["quantity"], order["total_amount"],
                        order["status"]
                    ))

                cur.execute("""
                    SELECT setval(
                        pg_get_serial_sequence('orders', 'id'),
                        COALESCE((SELECT MAX(id) FROM orders), 1)
                    )
                """)

        conn.commit()
        print("Neon tables initialized successfully!")

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()