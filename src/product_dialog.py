"""
Диалог карточки товара: выбор варианта и количества.
"""
import tkinter as tk
from tkinter import ttk, messagebox
import psycopg2

from src.db_config import DB_CONFIG


class ProductDialog(tk.Toplevel):
    def __init__(self, parent, product_id, product_name, callback):
        super().__init__(parent)
        self.product_id = product_id
        self.callback = callback
        self.selected_variant_id = None
        self.selected_price = 0.0
        self.selected_stock = 0

        self.title(f"Товар: {product_name}")
        self.geometry("500x420")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self._build_ui()
        self._load_variants()

    def _build_ui(self):
        frame = ttk.Frame(self, padding=20)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="Выберите вариант:", font=("Arial", 12)).pack(anchor="w")

        self.variant_tree = ttk.Treeview(
            frame,
            columns=("variant_id", "variant_name", "price", "stock"),
            show="headings",
            height=8
        )
        self.variant_tree.heading("variant_id", text="ID")
        self.variant_tree.heading("variant_name", text="Вариант")
        self.variant_tree.heading("price", text="Цена")
        self.variant_tree.heading("stock", text="Остаток")

        self.variant_tree.column("variant_id", width=50, anchor="center")
        self.variant_tree.column("variant_name", width=100, anchor="center")
        self.variant_tree.column("price", width=120, anchor="e")
        self.variant_tree.column("stock", width=80, anchor="center")

        self.variant_tree.pack(fill="x", pady=10)
        self.variant_tree.bind("<<TreeviewSelect>>", self._on_variant_select)

        qty_frame = ttk.Frame(frame)
        qty_frame.pack(fill="x", pady=10)

        ttk.Label(qty_frame, text="Количество:").pack(side="left")
        self.qty_var = tk.StringVar(value="1")
        self.qty_spinbox = ttk.Spinbox(
            qty_frame, from_=1, to=1, textvariable=self.qty_var, width=10
        )
        self.qty_spinbox.pack(side="left", padx=10)

        self.stock_label = ttk.Label(qty_frame, text="")
        self.stock_label.pack(side="left")

        ttk.Button(
            frame, text="Добавить в корзину", command=self._add_to_cart
        ).pack(pady=15)

    def _load_variants(self):
        """Загрузка вариантов товара из БД с учётом скидки."""
        try:
            conn = psycopg2.connect(**DB_CONFIG)
            cur = conn.cursor()
            cur.execute(
                """
                SELECT
                    v.variant_id,
                    v.variant_name,
                    p.base_price * v.price_multiplier * c.discount_multiplier AS price,
                    s.quantity
                FROM variants v
                JOIN products p ON v.product_id = p.product_id
                JOIN v_product_catalog c ON p.product_id = c.product_id
                JOIN stock_items s ON v.variant_id = s.variant_id
                WHERE v.product_id = %s
                ORDER BY v.variant_id
                """,
                (self.product_id,),
            )
            rows = cur.fetchall()
            cur.close()
            conn.close()
        except psycopg2.OperationalError as e:
            messagebox.showerror(
                "Ошибка БД", f"Не удалось подключиться к базе данных:\n{e}"
            )
            return
        except Exception as e:
            messagebox.showerror("Ошибка", f"Ошибка при загрузке вариантов:\n{e}")
            return

        if not rows:
            messagebox.showinfo("Нет данных", "Для данного товара нет вариантов")
            return

        for variant_id, variant_name, price, stock in rows:
            price_str = f"{price:.2f} руб."
            self.variant_tree.insert(
                "", "end", values=(variant_id, variant_name, price_str, stock)
            )

    def _on_variant_select(self, event):
        """Обработка выбора варианта в списке."""
        selection = self.variant_tree.selection()
        if not selection:
            return

        item = self.variant_tree.item(selection[0])
        values = item["values"]
        if len(values) < 4:
            return

        self.selected_variant_id = int(values[0])
        self.selected_stock = int(values[3])

        price_text = str(values[2]).replace(" руб.", "").strip()
        try:
            self.selected_price = float(price_text)
        except ValueError:
            self.selected_price = 0.0

        self.qty_spinbox.config(from_=1, to=max(1, self.selected_stock))
        self.qty_var.set("1")
        self.stock_label.config(
            text=f"Доступно на складе: {self.selected_stock} шт."
        )

    def _add_to_cart(self):
        """Добавление выбранного варианта в корзину."""
        if self.selected_variant_id is None:
            messagebox.showwarning("Внимание", "Выберите вариант товара")
            return

        if self.selected_stock <= 0:
            messagebox.showwarning("Внимание", "Товар отсутствует на складе")
            return

        try:
            qty = int(self.qty_var.get())
        except ValueError:
            messagebox.showwarning(
                "Ошибка ввода", "Количество должно быть целым числом"
            )
            return

        if qty <= 0:
            messagebox.showwarning(
                "Ошибка ввода", "Количество должно быть больше нуля"
            )
            return

        if qty > self.selected_stock:
            messagebox.showwarning(
                "Ошибка ввода",
                f"Количество превышает остаток на складе ({self.selected_stock} шт.)",
            )
            return

        item = {
            "variant_id": self.selected_variant_id,
            "quantity": qty,
            "unit_price": self.selected_price,
        }
        self.callback(item)
        messagebox.showinfo("Корзина", "Товар добавлен в корзину")
        self.destroy()