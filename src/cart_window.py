"""
Корзина: оформление заказа с транзакцией и SELECT ... FOR UPDATE (ПП.11).
"""
import tkinter as tk
from tkinter import ttk, messagebox
import psycopg2

from src.db_config import DB_CONFIG


class CartWindow(tk.Toplevel):
    def __init__(self, parent, cart, user_id, on_success):
        super().__init__(parent)
        self.cart = cart
        self.user_id = user_id
        self.on_success = on_success

        self.title("Корзина — Флора: Менеджер заказов")
        self.geometry("700x500")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self._build_ui()
        self._refresh_table()

    def _build_ui(self):
        frame = ttk.Frame(self, padding=15)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="Состав корзины", font=("Arial", 14, "bold")).pack(anchor="w")

        cols = ("variant_id", "quantity", "unit_price", "subtotal")
        self.tree = ttk.Treeview(frame, columns=cols, show="headings", height=12)
        self.tree.heading("variant_id", text="ID варианта")
        self.tree.heading("quantity", text="Количество")
        self.tree.heading("unit_price", text="Цена за ед.")
        self.tree.heading("subtotal", text="Сумма")

        self.tree.column("variant_id", width=100, anchor="center")
        self.tree.column("quantity", width=100, anchor="center")
        self.tree.column("unit_price", width=120, anchor="e")
        self.tree.column("subtotal", width=120, anchor="e")
        self.tree.pack(fill="x", pady=10)

        self.total_label = ttk.Label(frame, text="Итого: 0.00 руб.", font=("Arial", 12, "bold"))
        self.total_label.pack(anchor="e", pady=5)

        btns = ttk.Frame(frame)
        btns.pack(fill="x", pady=10)
        ttk.Button(btns, text="Удалить выбранное", command=self._remove_selected).pack(side="left")
        ttk.Button(btns, text="Оформить заказ", command=self._checkout).pack(side="right")
        ttk.Button(btns, text="Закрыть", command=self.destroy).pack(side="right", padx=10)

    def _refresh_table(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

        total = 0.0
        for item in self.cart:
            subtotal = item["quantity"] * item["unit_price"]
            total += subtotal
            self.tree.insert(
                "", "end",
                values=(
                    item["variant_id"],
                    item["quantity"],
                    f"{item['unit_price']:.2f}",
                    f"{subtotal:.2f}",
                ),
            )
        self.total_label.config(text=f"Итого: {total:.2f} руб.")

    def _remove_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        idx = self.tree.index(sel[0])
        del self.cart[idx]
        self._refresh_table()

    def _checkout(self):
        if not self.cart:
            messagebox.showwarning("Корзина", "Корзина пуста")
            return

        conn = None
        try:
            conn = psycopg2.connect(**DB_CONFIG)
            conn.autocommit = False
            cur = conn.cursor()

            cur.execute(
                "INSERT INTO orders (user_id, status) VALUES (%s, %s) RETURNING order_id",
                (self.user_id, "новый"),
            )
            order_id = cur.fetchone()[0]

            total_amount = 0.0

            for item in self.cart:
                cur.execute(
                    "SELECT quantity FROM stock_items WHERE variant_id = %s FOR UPDATE",
                    (item["variant_id"],),
                )
                row = cur.fetchone()
                if row is None:
                    raise ValueError(f"Вариант {item['variant_id']} не найден на складе")
                available = row[0]
                if item["quantity"] > available:
                    raise ValueError(
                        f"Недостаточно товара (вариант {item['variant_id']}): "
                        f"запрошено {item['quantity']}, доступно {available}"
                    )

                cur.execute(
                    "UPDATE stock_items SET quantity = quantity - %s WHERE variant_id = %s",
                    (item["quantity"], item["variant_id"]),
                )

                subtotal = item["quantity"] * item["unit_price"]
                total_amount += subtotal
                cur.execute(
                    """
                    INSERT INTO order_items (order_id, variant_id, quantity, unit_price, subtotal)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        order_id,
                        item["variant_id"],
                        item["quantity"],
                        item["unit_price"],
                        subtotal,
                    ),
                )

            cur.execute(
                "UPDATE orders SET total_amount = %s WHERE order_id = %s",
                (total_amount, order_id),
            )

            conn.commit()
            cur.close()
            conn.close()
            conn = None

            messagebox.showinfo("Успех", f"Заказ №{order_id} успешно оформлен на сумму {total_amount:.2f} руб.")
            self.on_success()
            self.destroy()

        except ValueError as exc:
            if conn:
                conn.rollback()
                conn.close()
            messagebox.showwarning("Недостаточно товара", str(exc))
        except psycopg2.Error as exc:
            if conn:
                conn.rollback()
                conn.close()
            messagebox.showerror("Ошибка БД", f"Ошибка при оформлении заказа:\n{exc}")
        except Exception as exc:
            if conn:
                conn.rollback()
                conn.close()
            messagebox.showerror("Ошибка", f"Неожиданная ошибка:\n{exc}")