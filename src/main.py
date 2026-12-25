"""
Точка входа приложения «Флора: Менеджер заказов».
"""
import sys
import tkinter as tk
from tkinter import messagebox

from src.login_window import LoginWindow


def main():
    """Запуск приложения с окном авторизации."""
    root = tk.Tk()
    root.withdraw()  # Скрыть главное окно до авторизации

    try:
        app = LoginWindow(root)
        root.mainloop()
    except Exception as e:
        messagebox.showerror("Критическая ошибка", f"Не удалось запустить приложение:\n{e}")
        sys.exit(1)


if __name__ == "__main__":
    main()