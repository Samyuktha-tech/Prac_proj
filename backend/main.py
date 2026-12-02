
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Literal
from psycopg2.extras import RealDictCursor

from database import get_db_connection, initialize_database


app = FastAPI(title="TiffinDesk API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://prac-proj-sigma.vercel.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    initialize_database()


# REQUEST MODELS

class MenuCreate(BaseModel):
    name: str = Field(min_length=2)
    price: float = Field(gt=0)
    category: str


class OrderCreate(BaseModel):
    customer_name: str = Field(min_length=2)
    menu_item_id: int
    quantity: int = Field(gt=0)


class StatusUpdate(BaseModel):
    status: Literal["Pending", "Preparing", "Completed"]


# DASHBOARD API

@app.get("/dashboard/stats")
def get_dashboard_stats():
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT
                    (SELECT COUNT(*) FROM menu_items) AS total_menu_items,
                    (SELECT COUNT(*) FROM orders) AS total_orders,
                    (SELECT COUNT(*) FROM orders
                     WHERE status = 'Pending') AS pending_orders,
                    (SELECT COUNT(*) FROM orders
                     WHERE status = 'Completed') AS completed_orders
            """)
            return dict(cur.fetchone())
    finally:
        conn.close()


# MENU APIs

@app.get("/menu")
def get_menu():
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM menu_items ORDER BY id")
            return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


@app.get("/menu/{item_id}")
def get_menu_item(item_id: int):
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                "SELECT * FROM menu_items WHERE id = %s",
                (item_id,)
            )
            item = cur.fetchone()

            if not item:
                raise HTTPException(
                    status_code=404,
                    detail="Food item not found"
                )

            return dict(item)
    finally:
        conn.close()


@app.post("/menu")
def create_menu_item(item: MenuCreate):
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                INSERT INTO menu_items (name, price, category)
                VALUES (%s, %s, %s)
                RETURNING *
            """, (item.name, item.price, item.category))

            new_item = dict(cur.fetchone())
            conn.commit()

            return {
                "message": "Food item added successfully",
                "item": new_item
            }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@app.put("/menu/{item_id}")
def update_menu_item(item_id: int, updated_item: MenuCreate):
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                UPDATE menu_items
                SET name = %s, price = %s, category = %s
                WHERE id = %s
                RETURNING *
            """, (
                updated_item.name,
                updated_item.price,
                updated_item.category,
                item_id
            ))

            item = cur.fetchone()

            if not item:
                raise HTTPException(
                    status_code=404,
                    detail="Food item not found"
                )

            conn.commit()
            return {
                "message": "Food item updated successfully",
                "item": dict(item)
            }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@app.delete("/menu/{item_id}")
def delete_menu_item(item_id: int):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM menu_items WHERE id = %s",
                (item_id,)
            )

            if cur.rowcount == 0:
                raise HTTPException(
                    status_code=404,
                    detail="Food item not found"
                )

            conn.commit()
            return {"message": "Food item deleted successfully"}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ORDER APIs

@app.get("/orders")
def get_orders():
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM orders ORDER BY id")
            return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


@app.get("/orders/{order_id}")
def get_order(order_id: int):
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                "SELECT * FROM orders WHERE id = %s",
                (order_id,)
            )
            order = cur.fetchone()

            if not order:
                raise HTTPException(
                    status_code=404,
                    detail="Order not found"
                )

            return dict(order)
    finally:
        conn.close()


@app.post("/orders")
def create_order(order: OrderCreate):
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:

            cur.execute(
                "SELECT * FROM menu_items WHERE id = %s",
                (order.menu_item_id,)
            )
            food = cur.fetchone()

            if not food:
                raise HTTPException(
                    status_code=404,
                    detail="Food item not found"
                )

            total_amount = food["price"] * order.quantity

            cur.execute("""
                INSERT INTO orders (
                    customer_name, menu_item_id, food_name,
                    quantity, total_amount, status
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING *
            """, (
                order.customer_name,
                food["id"],
                food["name"],
                order.quantity,
                total_amount,
                "Pending"
            ))

            new_order = dict(cur.fetchone())
            conn.commit()

            return {
                "message": "Order created successfully",
                "order": new_order
            }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@app.patch("/orders/{order_id}/status")
def update_order_status(order_id: int, update: StatusUpdate):
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                UPDATE orders
                SET status = %s
                WHERE id = %s
                RETURNING *
            """, (update.status, order_id))

            order = cur.fetchone()

            if not order:
                raise HTTPException(
                    status_code=404,
                    detail="Order not found"
                )

            conn.commit()
            return {
                "message": "Order status updated successfully",
                "order": dict(order)
            }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@app.delete("/orders/{order_id}")
def delete_order(order_id: int):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM orders WHERE id = %s",
                (order_id,)
            )

            if cur.rowcount == 0:
                raise HTTPException(
                    status_code=404,
                    detail="Order not found"
                )

            conn.commit()
            return {"message": "Order deleted successfully"}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
