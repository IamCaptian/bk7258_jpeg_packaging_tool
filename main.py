"""BK7258JPRG打包工具 - 主界面"""

import io
import os
import re
import struct
import tkinter as tk
import zlib
from tkinter import filedialog, messagebox, ttk

from PIL import Image

APP_TITLE = "BK7258JPRG打包工具"
APP_VERSION = "v0.1.0"

JPEG_EXTS = {".jpg", ".jpeg"}
MAX_JPEG_BYTES = 96 * 1024

BIN_MAGIC = 0x4E49424A  # 'JBIN' (小端字节 4A 42 49 4E)
BIN_VERSION = 1
BIN_FPS = 25
BIN_FLAGS = 0x0003  # bit0=YUV422, bit1=baseline
BIN_HEADER_SIZE = 32
BIN_FRAME_ALIGN = 4

SIZE_STEP = 32
SIZE_MAX = 1024
SIZE_PRESETS = tuple(str(v) for v in range(SIZE_STEP, SIZE_MAX + 1, SIZE_STEP))
DEFAULT_SIZE = (256, 256)
DEFAULT_QUALITY = 90


def natural_sort_key(name):
    """按文件名中的数字大小排序，如 2.jpg < 10.jpg。"""
    return [
        (0, int(part)) if part.isdigit() else (1, part.lower())
        for part in re.split(r"(\d+)", name)
    ]


def build_bin_file(jpegs, width, height, out_path, fps=BIN_FPS):
    """按帧资源格式将 JPEG 字节序列写入 bin 文件，返回文件总长度。"""
    frame_count = len(jpegs)
    data_start = BIN_HEADER_SIZE + frame_count * 8
    offsets = []
    payload = bytearray()

    for data in jpegs:
        offsets.append((data_start + len(payload), len(data)))
        payload += data
        payload += b"\x00" * (-len(data) % BIN_FRAME_ALIGN)

    total_size = data_start + len(payload)
    header = struct.pack(
        "<IHHHHHHHHIII",
        BIN_MAGIC,
        BIN_VERSION,
        data_start,
        width,
        height,
        frame_count,
        fps,
        BIN_FLAGS,
        0,  # reserved
        total_size,
        zlib.crc32(payload) & 0xFFFFFFFF,
        0,  # reserved2
    )
    table = b"".join(struct.pack("<II", offset, size) for offset, size in offsets)

    with open(out_path, "wb") as fp:
        fp.write(header)
        fp.write(table)
        fp.write(payload)

    return total_size


def to_c_identifier(text):
    """将名字转成合法的 C 标识符片段。"""
    ident = re.sub(r"[^0-9A-Za-z]+", "_", text).strip("_").lower()
    if not ident:
        ident = "anim"
    if ident[0].isdigit():
        ident = "_" + ident
    return ident


def format_c_array(data):
    """按每行 8 字节格式化为 C 数组初始化内容。"""
    lines = []
    for start in range(0, len(data), 8):
        chunk = data[start:start + 8]
        lines.append("    " + ", ".join(f"0x{byte:02X}" for byte in chunk) + ",")
    return lines


def build_c_files(bin_path, out_dir):
    """读取 bin 并生成 anim_bin_<name>.c / .h，返回 (c 文件名, h 文件名)。"""
    ident = to_c_identifier(os.path.splitext(os.path.basename(bin_path))[0])
    symbol = f"g_anim_bin_{ident}"
    c_name = f"anim_bin_{ident}.c"
    h_name = f"anim_bin_{ident}.h"
    guard = f"__ANIM_BIN_{ident.upper()}_H__"

    with open(bin_path, "rb") as fp:
        data = fp.read()

    c_lines = [
        f"/* {c_name} —— 自动生成，请勿手改 */",
        f'#include "{h_name}"',
        "",
        "/* 完整 bin：32B header + 帧表 + JPEG 帧数据，必须 4 字节对齐 */",
        f"const uint8_t {symbol}[] __attribute__((aligned(4))) = {{",
        "    /* 前 32 字节就是 bin 头 */",
    ]
    c_lines += format_c_array(data[:BIN_HEADER_SIZE])
    c_lines.append("    /* 后面是帧表和 JPEG 字节，原样照抄 bin 文件 */")
    c_lines += format_c_array(data[BIN_HEADER_SIZE:])
    c_lines += [
        "};",
        "",
        f"const uint32_t {symbol}_size = sizeof({symbol});",
        "",
    ]

    h_lines = [
        f"/* {h_name} —— 自动生成，请勿手改 */",
        f"#ifndef {guard}",
        f"#define {guard}",
        "",
        "#include <stdint.h>",
        "",
        f"extern const uint8_t {symbol}[];",
        f"extern const uint32_t {symbol}_size;",
        "",
        "#endif",
        "",
    ]

    with open(os.path.join(out_dir, c_name), "w", encoding="utf-8", newline="\n") as fp:
        fp.write("\n".join(c_lines))
    with open(os.path.join(out_dir, h_name), "w", encoding="utf-8", newline="\n") as fp:
        fp.write("\n".join(h_lines))

    return c_name, h_name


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
            "Field.TLabel",
            background="#f4f6f8",
            foreground="#2d3748",
            font=("Microsoft YaHei UI", 10, "bold"),
        )
        style.configure(
            "Status.TLabel", background="#e8edf2", foreground="#4a5568", padding=(10, 4)
        )
        style.configure(
            "Action.TButton",
            font=("Microsoft YaHei UI", 10, "bold"),
            padding=(20, 8),
            background="#2f6fed",
            foreground="#ffffff",
        )
        style.map(
            "Action.TButton",
            background=[("active", "#245bc4"), ("disabled", "#9aa9bd")],
            foreground=[("disabled", "#eef2f7")],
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

        # 内容区
        body = ttk.Frame(self, style="Body.TFrame", padding=20)
        body.pack(fill=tk.BOTH, expand=True)

        ttk.Label(body, text="图片目录", style="Field.TLabel").grid(
            row=0, column=0, sticky=tk.W, pady=4
        )
        self.dir_var = tk.StringVar()
        ttk.Entry(body, textvariable=self.dir_var, state="readonly").grid(
            row=0, column=1, sticky="ew", padx=10, pady=4
        )
        ttk.Button(body, text="浏览...", command=self._choose_dir).grid(
            row=0, column=2, pady=4
        )

        ttk.Label(body, text="输出目录", style="Field.TLabel").grid(
            row=1, column=0, sticky=tk.W, pady=4
        )
        self.out_dir_var = tk.StringVar()
        ttk.Entry(body, textvariable=self.out_dir_var, state="readonly").grid(
            row=1, column=1, sticky="ew", padx=10, pady=4
        )
        ttk.Button(body, text="浏览...", command=self._choose_out_dir).grid(
            row=1, column=2, pady=4
        )

        ttk.Label(body, text="输出尺寸", style="Field.TLabel").grid(
            row=2, column=0, sticky=tk.W, pady=4
        )
        size_row = ttk.Frame(body, style="Body.TFrame")
        size_row.grid(row=2, column=1, columnspan=2, sticky=tk.W, pady=4)
        self.width_var = tk.StringVar(value=str(DEFAULT_SIZE[0]))
        self.height_var = tk.StringVar(value=str(DEFAULT_SIZE[1]))
        self._last_size = DEFAULT_SIZE
        ttk.Label(
            size_row, text="宽", background="#f4f6f8", foreground="#2d3748"
        ).pack(side=tk.LEFT, padx=(0, 6))
        self.width_box = ttk.Combobox(
            size_row, textvariable=self.width_var, values=SIZE_PRESETS, width=8
        )
        self.width_box.pack(side=tk.LEFT)
        ttk.Label(
            size_row, text="×", background="#f4f6f8", foreground="#2d3748"
        ).pack(side=tk.LEFT, padx=6)
        ttk.Label(
            size_row, text="高", background="#f4f6f8", foreground="#2d3748"
        ).pack(side=tk.LEFT, padx=(0, 6))
        self.height_box = ttk.Combobox(
            size_row, textvariable=self.height_var, values=SIZE_PRESETS, width=8
        )
        self.height_box.pack(side=tk.LEFT)
        for box in (self.width_box, self.height_box):
            box.bind("<<ComboboxSelected>>", self._on_size_change)
            box.bind("<FocusOut>", self._on_size_change)
        ttk.Label(
            size_row,
            text="32–1024，且为 32 的倍数",
            background="#f4f6f8",
            foreground="#7b8794",
        ).pack(side=tk.LEFT, padx=(10, 0))

        ttk.Label(body, text="图片质量", style="Field.TLabel").grid(
            row=3, column=0, sticky=tk.W, pady=4
        )
        quality_row = ttk.Frame(body, style="Body.TFrame")
        quality_row.grid(row=3, column=1, columnspan=2, sticky="ew", pady=4)
        self.quality_var = tk.IntVar(value=DEFAULT_QUALITY)
        ttk.Scale(
            quality_row,
            from_=10,
            to=100,
            orient=tk.HORIZONTAL,
            variable=self.quality_var,
            command=self._on_quality_change,
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.quality_label = ttk.Label(
            quality_row,
            text=f"{DEFAULT_QUALITY}%",
            background="#f4f6f8",
            foreground="#2d3748",
            width=5,
        )
        self.quality_label.pack(side=tk.LEFT, padx=(10, 0))

        body.columnconfigure(1, weight=1)

        self.hint_var = tk.StringVar(value="请选择存放 JPG 图片的目录")
        ttk.Label(
            body,
            textvariable=self.hint_var,
            background="#f4f6f8",
            foreground="#7b8794",
        ).grid(row=4, column=0, columnspan=3, sticky=tk.W, pady=(8, 0))

        ttk.Button(
            body, text="开始输出", command=self._start_output, style="Action.TButton"
        ).grid(row=5, column=0, columnspan=3, sticky=tk.W, pady=(16, 0))

    def _on_quality_change(self, value):
        self.quality_label.configure(text=f"{round(float(value))}%")

    def _on_size_change(self, event=None):
        width = self._parse_size_value(self.width_var.get())
        height = self._parse_size_value(self.height_var.get())
        if width is None or height is None:
            messagebox.showwarning(
                "尺寸无效",
                "宽和高必须是 32 的倍数，且范围 32–1024。",
                parent=self,
            )
            self.width_var.set(str(self._last_size[0]))
            self.height_var.set(str(self._last_size[1]))
            return
        self._last_size = (width, height)
        self.width_var.set(str(width))
        self.height_var.set(str(height))

    @staticmethod
    def _parse_size_value(text):
        text = text.strip()
        if not text.isdigit():
            return None
        value = int(text)
        if value < SIZE_STEP or value > SIZE_MAX or value % SIZE_STEP:
            return None
        return value

    def _choose_out_dir(self):
        path = filedialog.askdirectory(title="选择输出目录")
        if not path:
            return
        self.out_dir_var.set(path)
        self.set_status(f"输出目录：{path}")

    def _start_output(self):
        src = self.dir_var.get().strip()
        out = self.out_dir_var.get().strip()
        if not src:
            messagebox.showwarning("提示", "请先选择图片目录。", parent=self)
            return
        if not out:
            messagebox.showwarning("提示", "请先选择输出目录。", parent=self)
            return
        if os.path.normcase(os.path.abspath(src)) == os.path.normcase(
            os.path.abspath(out)
        ):
            messagebox.showwarning(
                "提示", "输出目录不能与图片目录相同。", parent=self
            )
            return

        width = self._parse_size_value(self.width_var.get())
        height = self._parse_size_value(self.height_var.get())
        if width is None or height is None:
            messagebox.showwarning(
                "尺寸无效", "宽和高必须是 32 的倍数，且范围 32–1024。", parent=self
            )
            return
        quality = int(round(float(self.quality_var.get())))

        names = sorted(
            (n for n in os.listdir(src) if os.path.splitext(n)[1].lower() in JPEG_EXTS),
            key=natural_sort_key,
        )
        if not names:
            messagebox.showwarning(
                "提示", "图片目录中没有可输出的 JPG 图片。", parent=self
            )
            return

        total = len(names)
        jpegs = []
        for index, name in enumerate(names, 1):
            self.set_status(f"正在输出 {index}/{total}：{name}")
            self.update_idletasks()
            src_path = os.path.join(src, name)
            out_path = os.path.join(out, os.path.splitext(name)[0] + ".jpg")
            try:
                with Image.open(src_path) as image:
                    # 原图无论大小一律直接拉伸到目标尺寸
                    output = image.convert("RGB").resize(
                        (width, height), Image.Resampling.LANCZOS
                    )
                buf = io.BytesIO()
                output.save(
                    buf,
                    "JPEG",
                    quality=quality,
                    subsampling=1,  # 4:2:2
                    optimize=False,  # 标准 Huffman 表
                    progressive=False,  # SOF0 baseline
                )
            except (OSError, ValueError) as exc:
                messagebox.showerror(
                    "输出失败", f"处理图片失败：{name}\n{exc}", parent=self
                )
                self.set_status("输出失败")
                return

            data = buf.getvalue()
            if len(data) > MAX_JPEG_BYTES:
                messagebox.showerror(
                    "输出图片过大",
                    f"{name} 输出大小为 {len(data) / 1024:.1f} KB，超过 96 KB 限制。\n"
                    "请降低图片质量或者分辨率。",
                    parent=self,
                )
                self.set_status("输出失败：输出图片超过 96 KB")
                return

            with open(out_path, "wb") as fp:
                fp.write(data)
            jpegs.append(data)

        self.set_status("正在生成 bin 文件...")
        self.update_idletasks()
        bin_name = os.path.basename(os.path.normpath(out)) + ".bin"
        bin_path = os.path.join(out, bin_name)
        try:
            build_bin_file(jpegs, width, height, bin_path)
            c_name, h_name = build_c_files(bin_path, out)
        except OSError as exc:
            messagebox.showerror(
                "输出失败", f"生成 bin/C 文件失败：\n{exc}", parent=self
            )
            self.set_status("输出失败：无法写入 bin/C 文件")
            return

        bin_size = os.path.getsize(bin_path) / 1024
        messagebox.showinfo(
            "输出完成",
            f"共输出 {total} 张 JPG 图片，并生成：\n"
            f"{bin_name}（{bin_size:.1f} KB）\n{c_name}\n{h_name}\n\n"
            f"输出目录：{out}",
            parent=self,
        )
        self.set_status(f"输出完成：{total} 张，{bin_name} {bin_size:.1f} KB")

    def _choose_dir(self):
        path = filedialog.askdirectory(title="选择 JPG 图片目录")
        if not path:
            return

        ok, jpg_count, bad_files = self._scan_jpeg_dir(path)
        if not ok:
            messagebox.showwarning(
                "目录不可用",
                self._build_invalid_reason(path, jpg_count, bad_files),
                parent=self,
            )
            self.dir_var.set("")
            self.hint_var.set("请选择存放 JPG 图片的目录")
            self.set_status("目录不可用")
            return

        self.dir_var.set(path)
        self.hint_var.set(f"共 {jpg_count} 张 JPG 图片")
        self.set_status(f"已选择目录：{path}")

    @staticmethod
    def _scan_jpeg_dir(path):
        """扫描目录，返回 (是否全部为 JPG, JPG 数量, 非 JPG 文件名列表)。"""
        try:
            names = os.listdir(path)
        except OSError:
            return False, 0, []

        jpg_count = 0
        bad_files = []
        for name in names:
            if os.path.isdir(os.path.join(path, name)):
                continue
            if os.path.splitext(name)[1].lower() in JPEG_EXTS:
                jpg_count += 1
            else:
                bad_files.append(name)

        return jpg_count > 0 and not bad_files, jpg_count, bad_files

    @staticmethod
    def _build_invalid_reason(path, jpg_count, bad_files):
        if jpg_count == 0 and not bad_files:
            return f"目录不可用：该目录中没有 JPG 图片。\n\n{path}"
        shown = "\n".join(bad_files[:10])
        if len(bad_files) > 10:
            shown += f"\n... 等共 {len(bad_files)} 个文件"
        return f"目录不可用：该目录中存在非 JPG 文件。\n\n{shown}\n\n{path}"

    def set_status(self, text):
        self.status_bar.configure(text=text)


def main():
    app = JpegPackApp()
    app.mainloop()


if __name__ == "__main__":
    main()
