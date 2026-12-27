"""
Окно авторизации: вход по логину (демо-режим, без пароля).
"""
import tkinter as tk
from tkinter import ttk, messagebox
import psycopg2

from src.db_config import DB_CONFIG
from src.catalog_window import CatalogWindow


class LoginWindow:
    def __init__(self, root):
        self.root = root
        self.root.deiconify() 
        self.root.title("Флора: Менеджер заказов — Вход")
        self.root.geometry("400x250")
        self.root.resizable(False, False)

        self._build_ui()

    def _build_ui(self):
        frame = ttk.Frame(self.root, padding=20)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="Вход в систему", font=("Arial", 16, "bold")).pack(pady=(0, 20))

        ttk.Label(frame, text="Логин:").pack(anchor="w")
        self.login_entry = ttk.Entry(frame, width=40)
        self.login_entry.pack(pady=(0, 10))
        self.login_entry.insert(0, "admin") 

        ttk.Label(frame, text="(Демо-режим: пароль не требуется)").pack(anchor="w")
        ttk.Label(frame, text="Доступные логины: admin, manager, client1, client2").pack(anchor="w", pady=(0, 15))

        self.login_btn = ttk.Button(frame, text="Войти", command=self._login)
        self.login_btn.pack(pady=10)
        self.login_btn.bind("<Return>", lambda e: self._login())

    def _login(self):
        login = self.login_entry.get().strip()
        if not login:
            messagebox.showwarning("Внимание", "Введите логин")
            return

        try:
            conn = psycopg2.connect(**DB_CONFIG)
            cur = conn.cursor()
            cur.execute(
                """
                SELECT u.user_id, u.full_name, r.role_name
                FROM users u
                JOIN roles r ON u.role_id = r.role_id
                WHERE u.login = %s
                """,
                (login,),
            )
            user = cur.fetchone()
            cur.close()
            conn.close()
        except psycopg2.OperationalError as e:
            messagebox.showerror("Ошибка подключения", f"Не удалось подключиться к БД:\n{e}")
            return
        except Exception as e:
            messagebox.showerror("Ошибка", f"Ошибка при запросе:\n{e}")
            return

        if not user:
            messagebox.showerror("Ошибка входа", f"Пользователь с логином «{login}» не найден")
            return

        user_id, full_name, role_name = user
        self.root.destroy()

        new_root = tk.Tk()
        CatalogWindow(new_root, user_id, full_name, role_name)
        new_root.mainloop()