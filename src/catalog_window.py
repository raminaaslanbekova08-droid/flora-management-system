"""
Главное окно: каталог товаров с поиском, фильтрацией, сортировкой.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
import psycopg2
import os

from src.db_config import DB_CONFIG
from src.product_dialog import ProductDialog
from src.cart_window import CartWindow
from src.orders_window import OrdersWindow


class CatalogWindow:
    def __init__(self, root, user_id, full_name, role_name):
        self.root = root
        self.user_id = user_id
        self.full_name = full_name
        self.role_name = role_name
        self.cart = []  # Список dict: {variant_id, product_name, variant_name, quantity, unit_price}

        self.root.title(f"Флора: Менеджер заказов — {full_name} ({role_name})")
        self.root.geometry("1200x700")

        self._build_ui()
        self._load_catalog()

    def _build_ui(self):
        top_frame = ttk.Frame(self.root)
        top_frame.pack(fill="x", padx=10, pady=5)

        ttk.Label(top_frame, text=f"Пользователь: {self.full_name}", font=("Arial", 10, "bold")).pack(side="left")
        ttk.Label(top_frame, text=f"Роль: {self.role_name}").pack(side="left", padx=20)

        self.cart_btn = ttk.Button(top_frame, text="Корзина (0)", command=self._open_cart)
        self.cart_btn.pack(side="right", padx=5)

        if self.role_name in ("admin", "manager"):
            ttk.Button(top_frame, text="Управление заказами", command=self._open_orders).pack(side="right", padx=5)

        filter_frame = ttk.Frame(self.root)
        filter_frame.pack(fill="x", padx=10, pady=5)

        ttk.Label(filter_frame, text="Категория:").pack(side="left")
        self.category_var = tk.StringVar(value="Все категории")
        self.category_combo = ttk.Combobox(filter_frame, textvariable=self.category_var,
                                           values=["Все категории", "срезка", "монобукет", "авторский букет", "композиция", "горшечные"],
                                           state="readonly", width=20)
        self.category_combo.pack(side="left", padx=5)
        self.category_combo.bind("<<ComboboxSelected>>", lambda e: self._load_catalog())

        ttk.Label(filter_frame, text="Сортировка:").pack(side="left", padx=(20, 0))
        self.sort_var = tk.StringVar(value="По умолчанию")
        self.sort_combo = ttk.Combobox(filter_frame, textvariable=self.sort_var,
                                       values=["По умолчанию", "Цена ↑", "Цена ↓"],
                                       state="readonly", width=15)
        self.sort_combo.pack(side="left", padx=5)
        self.sort_combo.bind("<<ComboboxSelected>>", lambda e: self._load_catalog())

        ttk.Label(filter_frame, text="Поиск:").pack(side="left", padx=(20, 0))
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(filter_frame, textvariable=self.search_var, width=25)
        self.search_entry.pack(side="left", padx=5)
        self.search_entry.bind("<KeyRelease>", lambda e: self._load_catalog())

        columns = ("product_id", "image", "category", "name", "supplier", "composition", "price", "stock")
        self.tree = ttk.Treeview(self.root, columns=columns, show="headings", height=20)
        self.tree.heading("product_id", text="ID")
        self.tree.heading("image", text="Фото")
        self.tree.heading("category", text="Категория")
        self.tree.heading("name", text="Наименование")
        self.tree.heading("supplier", text="Поставщик")
        self.tree.heading("composition", text="Состав")
        self.tree.heading("price", text="Цена со скидкой")
        self.tree.heading("stock", text="Остаток")

        self.tree.column("product_id", width=50, anchor="center")
        self.tree.column("image", width=80, anchor="center")
        self.tree.column("category", width=100)
        self.tree.column("name", width=180)
        self.tree.column("supplier", width=150)
        self.tree.column("composition", width=200)
        self.tree.column("price", width=100, anchor="e")
        self.tree.column("stock", width=70, anchor="center")

        scrollbar = ttk.Scrollbar(self.root, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=5)
        scrollbar.pack(side="right", fill="y", pady=5)

        self.tree.bind("<Double-1>", self._on_product_click)

        self.tree.tag_configure("low_stock", background="#FFCCCC")

    def _load_catalog(self):
        """Загрузка каталога с учётом фильтров."""
        for row in self.tree.get_children():
            self.tree.delete(row)

        category = self.category_var.get()
        sort = self.sort_var.get()
        search = self.search_var.get().strip()

        try:
            conn = psycopg2.connect(**DB_CONFIG)
            cur = conn.cursor()

            sql = """
                SELECT 
                    p.product_id,
                    p.image_path,
                    p.category,
                    p.name,
                    p.supplier,
                    p.composition,
                    p.base_price * v.discount_multiplier AS discounted_price,
                    v.total_stock,
                    v.low_stock
                FROM v_product_catalog v
                JOIN products p ON v.product_id = p.product_id
                WHERE 1=1
            """
            params = []

            if category != "Все категории":
                sql += " AND p.category = %s"
                params.append(category)

            if search:
                sql += " AND (LOWER(p.name) LIKE LOWER(%s) OR LOWER(p.composition) LIKE LOWER(%s))"
                like_pattern = f"%{search}%"
                params.extend([like_pattern, like_pattern])

            if sort == "Цена ↑":
                sql += " ORDER BY discounted_price ASC"
            elif sort == "Цена ↓":
                sql += " ORDER BY discounted_price DESC"
            else:
                sql += " ORDER BY p.name"

            cur.execute(sql, params)
            rows = cur.fetchall()
            cur.close()
            conn.close()

        except psycopg2.OperationalError as e:
            messagebox.showerror("Ошибка БД", f"Не удалось подключиться к базе данных:\n{e}")
            return
        except Exception as e:
            messagebox.showerror("Ошибка", f"Ошибка при загрузке каталога:\n{e}")
            return

        for row in rows:
            product_id, image_path, category, name, supplier, composition, price, stock, low_stock = row
            price_str = f"{price:.2f} руб." if price else "0.00 руб."

            photo = self._load_image(image_path)

            tags = ("low_stock",) if low_stock else ()
            self.tree.insert("", "end", values=(product_id, "", category, name, supplier, composition, price_str, stock), tags=tags)

    def _load_image(self, image_path):
        """Загрузка изображения или заглушки."""
        placeholder = "resources/picture.png"
        path = image_path if image_path and os.path.exists(image_path) else placeholder

        if not os.path.exists(path):
            return None
        try:
            img = Image.open(path)
            img = img.resize((50, 50), Image.LANCZOS)
            return ImageTk.PhotoImage(img)
        except Exception:
            return None

    def _on_product_click(self, event):
        """Открытие карточки товара при двойном клике."""
        selection = self.tree.selection()
        if not selection:
            return

        item = self.tree.item(selection[0])
        product_id = item["values"][0]
        product_name = item["values"][3]

        dialog = ProductDialog(self.root, product_id, product_name, self._add_to_cart)
        self.root.wait_window(dialog)

    def _add_to_cart(self, item):
        """Добавление позиции в корзину."""
        self.cart.append(item)
        self.cart_btn.config(text=f"Корзина ({len(self.cart)})")

    def _open_cart(self):
        """Открытие окна корзины."""
        if not self.cart:
            messagebox.showinfo("Корзина", "Корзина пуста")
            return
        CartWindow(self.root, self.cart, self.user_id, self._clear_cart)

    def _clear_cart(self):
        """Очистка корзины после оформления заказа."""
        self.cart.clear()
        self.cart_btn.config(text="Корзина (0)")
        self._load_catalog()

    def _open_orders(self):
        """Открытие окна управления заказами (для manager/admin)."""
        OrdersWindow(self.root, self.user_id, self.role_name)