"""
Точка входа приложения «Флора: Менеджер заказов».
"""
import tkinter as tk
from tkinter import messagebox

from src.login_window import LoginWindow


def main():
    """Запуск приложения с окном авторизации."""
    root = tk.Tk()
    root.withdraw()

    try:
        LoginWindow(root)
        root.deiconify()
        root.lift()
        root.mainloop()
    except Exception as exc:
        messagebox.showerror(
            "Критическая ошибка",
            f"Не удалось запустить приложение:\n{exc}",
        )


if __name__ == "__main__":
    main()