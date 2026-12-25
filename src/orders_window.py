"""
Окно управления заказами (для manager и admin).
"""
import tkinter as tk
from tkinter import ttk, messagebox
import psycopg2

from src.db_config import DB_CONFIG


class OrdersWindow(tk.Toplevel):
    def __init__(self, parent, user_id, role_name):
        super().__init__(parent)
        self.user_id = user_id
        self.role_name = role_name

        self.title("Управление заказами — Флора")
        self.geometry("900x600")
        self.transient(parent)
        self.grab_set()

        self._build_ui()
        self._load_orders()

    def _build_ui(self):
        frame = ttk.Frame(self, padding=10)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="Список заказов", font=("Arial", 14, "bold")).pack(anchor="w")

        cols = ("order_id", "user_name", "order_date", "total_amount", "status")
        self.tree = ttk.Treeview(frame, columns=cols, show="headings", height=15)
        self.tree.heading("order_id", text="№")
        self.tree.heading("user_name", text="Клиент")
        self.tree.heading("order_date", text="Дата")
        self.tree.heading("total_amount", text="Сумма")
        self.tree.heading("status", text="Статус")

        self.tree.column("order_id", width=50, anchor="center")
        self.tree.column("user_name", width=250)
        self.tree.column("order_date", width=160)
        self.tree.column("total_amount", width=120, anchor="e")
        self.tree.column("status", width=100, anchor="center")

        self.tree.pack(fill="both", expand=True, pady=10)
        self.tree.bind("<Double-1>", self._open_order_details)

        btns = ttk.Frame(frame)
        btns.pack(fill="x", pady=5)

        ttk.Button(btns, text="Просмотр состава", command=self._open_order_details).pack(side="left")
        ttk.Button(btns, text="Удалить заказ", command=self._delete_order).pack(side="left", padx=10)
        ttk.Button(btns, text="Обновить", command=self._load_orders).pack(side="left")

        if self.role_name == "admin":
            ttk.Button(btns, text="Изменить дату", command=self._edit_date).pack(side="left", padx=10)

        ttk.Button(btns, text="Закрыть", command=self.destroy).pack(side="right")

    def _load_orders(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

        try:
            conn = psycopg2.connect(**DB_CONFIG)
            cur = conn.cursor()
            cur.execute(
                """
                SELECT o.order_id, u.full_name, o.order_date, o.total_amount, o.status
                FROM orders o
                JOIN users u ON o.user_id = u.user_id
                ORDER BY o.order_id DESC
                """
            )
            rows = cur.fetchall()
            cur.close()
            conn.close()
        except Exception as exc:
            messagebox.showerror("Ошибка", f"Не удалось загрузить заказы:\n{exc}")
            return

        for oid, name, date, total, status in rows:
            self.tree.insert(
                "", "end",
                values=(oid, name, str(date)[:19], f"{total:.2f}", status),
            )

    def _open_order_details(self, event=None):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Внимание", "Выберите заказ")
            return

        order_id = int(self.tree.item(sel[0])["values"][0])

        try:
            conn = psycopg2.connect(**DB_CONFIG)
            cur = conn.cursor()
            cur.execute(
                """
                SELECT oi.item_id, p.name, v.variant_name, oi.quantity, oi.unit_price, oi.subtotal
                FROM order_items oi
                JOIN variants v ON oi.variant_id = v.variant_id
                JOIN products p ON v.product_id = p.product_id
                WHERE oi.order_id = %s
                """,
                (order_id,),
            )
            rows = cur.fetchall()
            cur.close()
            conn.close()
        except Exception as exc:
            messagebox.showerror("Ошибка", f"Не удалось получить состав заказа:\n{exc}")
            return

        detail = tk.Toplevel(self)
        detail.title(f"Состав заказа №{order_id}")
        detail.geometry("700x400")

        cols = ("item_id", "product", "variant", "qty", "price", "subtotal")
        t = ttk.Treeview(detail, columns=cols, show="headings")
        t.heading("item_id", text="ID")
        t.heading("product", text="Товар")
        t.heading("variant", text="Вариант")
        t.heading("qty", text="Кол-во")
        t.heading("price", text="Цена")
        t.heading("subtotal", text="Сумма")
        t.pack(fill="both", expand=True, padx=10, pady=10)

        for item_id, product, variant, qty, price, subtotal in rows:
            t.insert("", "end", values=(item_id, product, variant, qty, f"{price:.2f}", f"{subtotal:.2f}"))

        if self.role_name == "admin":
            def delete_item():
                s = t.selection()
                if not s:
                    return
                item_id = int(t.item(s[0])["values"][0])
                try:
                    conn = psycopg2.connect(**DB_CONFIG)
                    cur = conn.cursor()
                    cur.execute("DELETE FROM order_items WHERE item_id = %s", (item_id,))
                    conn.commit()
                    cur.close()
                    conn.close()
                    t.delete(s[0])
                    messagebox.showinfo("Готово", "Позиция удалена")
                except Exception as exc:
                    messagebox.showerror("Ошибка", str(exc))

            ttk.Button(detail, text="Удалить позицию", command=delete_item).pack(pady=5)

    def _delete_order(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Внимание", "Выберите заказ для удаления")
            return

        order_id = int(self.tree.item(sel[0])["values"][0])
        if not messagebox.askyesno("Подтверждение", f"Удалить заказ №{order_id}?"):
            return

        try:
            conn = psycopg2.connect(**DB_CONFIG)
            cur = conn.cursor()
            cur.execute("DELETE FROM orders WHERE order_id = %s", (order_id,))
            conn.commit()
            cur.close()
            conn.close()
            messagebox.showinfo("Готово", f"Заказ №{order_id} удалён")
            self._load_orders()
        except Exception as exc:
            messagebox.showerror("Ошибка", f"Не удалось удалить заказ:\n{exc}")

    def _edit_date(self):
        if self.role_name != "admin":
            messagebox.showwarning("Доступ запрещён", "Только администратор может изменять дату заказа")
            return

        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Внимание", "Выберите заказ")
            return

        order_id = int(self.tree.item(sel[0])["values"][0])
        current_date = self.tree.item(sel[0])["values"][2]

        dialog = tk.Toplevel(self)
        dialog.title(f"Изменить дату заказа №{order_id}")
        dialog.geometry("400x150")

        ttk.Label(dialog, text="Новая дата (YYYY-MM-DD HH:MM:SS):").pack(pady=10)
        entry = ttk.Entry(dialog, width=30)
        entry.insert(0, current_date)
        entry.pack(pady=5)

        def save():
            new_date = entry.get().strip()
            try:
                conn = psycopg2.connect(**DB_CONFIG)
                cur = conn.cursor()
                cur.execute(
                    "UPDATE orders SET order_date = %s WHERE order_id = %s",
                    (new_date, order_id),
                )
                conn.commit()
                cur.close()
                conn.close()
                messagebox.showinfo("Готово", "Дата заказа обновлена")
                dialog.destroy()
                self._load_orders()
            except Exception as exc:
                messagebox.showerror("Ошибка", f"Не удалось обновить дату:\n{exc}")

        ttk.Button(dialog, text="Сохранить", command=save).pack(pady=10)