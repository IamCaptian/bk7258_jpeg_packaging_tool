"""BK7258JPRG打包工具 - 主界面（页面骨架）"""

import tkinter as tk
from tkinter import ttk

APP_TITLE = "BK7258JPRG打包工具"
APP_VERSION = "v0.1.0"


class JpegPackApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("900x600")
        self.minsize(760, 480)
        self._setup_style()
        self._build_page()

    def _setup_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        base_font = ("Microsoft YaHei UI", 10)
        self.option_add("*Font", base_font)

        style.configure("Header.TFrame", background="#1f2d3d")
        style.configure(
            "Title.TLabel",
            background="#1f2d3d",
            foreground="#ffffff",
            font=("Microsoft YaHei UI", 18, "bold"),
        )
        style.configure(
            "Version.TLabel",
            background="#1f2d3d",
            foreground="#9fb3c8",
            font=("Microsoft YaHei UI", 9),
        )
        style.configure("Body.TFrame", background="#f4f6f8")
        style.configure(
            "Placeholder.TLabel",
            background="#f4f6f8",
            foreground="#7b8794",
            font=("Microsoft YaHei UI", 11),
        )
        style.configure(
            "Status.TLabel", background="#e8edf2", foreground="#4a5568", padding=(10, 4)
        )

    def _build_page(self):
        # 顶部标题栏
        header = ttk.Frame(self, style="Header.TFrame", padding=(20, 14))
        header.pack(fill=tk.X, side=tk.TOP)

        ttk.Label(header, text=APP_TITLE, style="Title.TLabel").pack(side=tk.LEFT)
        ttk.Label(header, text=APP_VERSION, style="Version.TLabel").pack(
            side=tk.LEFT, padx=(12, 0), pady=(8, 0)
        )

        # 底部状态栏
        status = ttk.Label(self, text="就绪", style="Status.TLabel", anchor=tk.W)
        status.pack(fill=tk.X, side=tk.BOTTOM)
        self.status_bar = status

        # 内容区（后续功能面板在此扩展）
        body = ttk.Frame(self, style="Body.TFrame", padding=24)
        body.pack(fill=tk.BOTH, expand=True)
        ttk.Label(body, text="打包功能区域", style="Placeholder.TLabel").pack(
            expand=True
        )

    def set_status(self, text):
        self.status_bar.configure(text=text)


def main():
    app = JpegPackApp()
    app.mainloop()


if __name__ == "__main__":
    main()
