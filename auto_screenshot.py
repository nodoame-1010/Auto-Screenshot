import json
import math
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import pyautogui

APP_NAME = "AutoScreenshot"
CONFIG = Path.home() / ".autoscreenshot_gui.json"
pyautogui.FAILSAFE = True


class App:
    def __init__(self, root):
        self.root = root
        self.root.title("AutoScreenshot | スライド自動撮影")
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        window_w = min(720, max(440, screen_w - 80))
        window_h = min(660, max(420, screen_h - 120))
        self.root.geometry(f"{window_w}x{window_h}")
        self.root.minsize(min(560, window_w), min(500, window_h))
        self.stop_event = threading.Event()
        self.running = False
        self.positions = None
        self.config_data = self.load_config()
        self.pages = tk.StringVar(value="3")
        self.page_delay = tk.StringVar(value="1")
        self.page_key = tk.StringVar(value="down")
        self.folder = tk.StringVar(value=self.config_data.get("folder", str(Path.home() / "Pictures")))
        self.reuse = tk.BooleanVar(value=bool(self.config_data.get("positions")))
        self.status = tk.StringVar(value="準備完了")
        self.progress = tk.StringVar(value="0 / 0 枚")
        self.build()
        self.update_coordinates()
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def load_config(self):
        try:
            data = json.loads(CONFIG.read_text(encoding="utf-8"))
            p = data.get("positions")
            if not (isinstance(p, list) and len(p) == 2 and all(isinstance(a, list) and len(a) == 2 and all(type(v) is int for v in a) for a in p)):
                data.pop("positions", None)
            return data
        except (OSError, ValueError, TypeError):
            return {}

    def save_config(self):
        try:
            CONFIG.write_text(json.dumps(self.config_data, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as exc:
            self.status.set(f"設定保存に失敗: {exc}")

    def build(self):
        frame = ttk.Frame(self.root, padding=22)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="スライド自動スクリーンショット", font=("Yu Gothic UI", 16, "bold")).pack(anchor="w", pady=(0, 16))
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="撮影ページ数", width=15).pack(side="left")
        ttk.Entry(row, textvariable=self.pages, width=10).pack(side="left")
        ttk.Label(row, text="枚（1～9999）").pack(side="left", padx=8)
        delay_row = ttk.Frame(frame)
        delay_row.pack(fill="x", pady=5)
        ttk.Label(delay_row, text="2枚目以降の待機", width=15).pack(side="left")
        ttk.Entry(delay_row, textvariable=self.page_delay, width=10).pack(side="left")
        ttk.Label(delay_row, text="秒（0.1～60）").pack(side="left", padx=8)
        key_row = ttk.Frame(frame)
        key_row.pack(fill="x", pady=5)
        ttk.Label(key_row, text="ページ送りキー", width=15).pack(side="left")
        ttk.Radiobutton(key_row, text="↓ 下矢印", variable=self.page_key, value="down").pack(side="left", padx=(0, 16))
        ttk.Radiobutton(key_row, text="→ 右矢印", variable=self.page_key, value="right").pack(side="left")
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=10)
        ttk.Label(row, text="保存先", width=9).pack(side="left")
        ttk.Entry(row, textvariable=self.folder).pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.browse_btn = ttk.Button(row, text="参照", command=self.browse)
        self.browse_btn.pack(side="left")
        ttk.Separator(frame).pack(fill="x", pady=12)
        ttk.Label(frame, text="撮影範囲", font=("Yu Gothic UI", 11, "bold")).pack(anchor="w")
        self.coord_label = ttk.Label(frame, text="未設定")
        self.coord_label.pack(anchor="w", pady=7)
        self.reuse_check = ttk.Checkbutton(frame, text="保存済みの座標を使用する", variable=self.reuse, command=self.update_coordinates)
        self.reuse_check.pack(anchor="w", pady=3)
        self.select_btn = ttk.Button(frame, text="画面上の2点をクリックして指定", command=self.select_coordinates)
        self.select_btn.pack(anchor="w", pady=6)
        ttk.Label(frame, text="1枚目: 10秒待機  /  ページ送り後: 指定秒数待機  /  選択した矢印キーで移動", foreground="#555555", wraplength=570).pack(anchor="w", pady=10)
        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=9)
        self.start_btn = ttk.Button(actions, text="▶ 撮影開始", command=self.start)
        self.start_btn.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.stop_btn = ttk.Button(actions, text="■ 停止", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", fill="x", expand=True)
        ttk.Label(frame, textvariable=self.status, wraplength=470).pack(anchor="w", pady=(10, 4))
        ttk.Label(frame, textvariable=self.progress).pack(anchor="w")
        ttk.Label(frame, text="撮影開始後、EdgeのPDF画面をクリックして操作対象にしてください。\n緊急停止: マウスを画面左上へ移動。", foreground="#555555", justify="left").pack(anchor="w", pady=(12, 0))

    def browse(self):
        chosen = filedialog.askdirectory(parent=self.root, title="保存先フォルダを選択", initialdir=self.folder.get() if Path(self.folder.get()).is_dir() else str(Path.home()))
        if chosen:
            self.folder.set(chosen)

    def update_coordinates(self):
        p = self.config_data.get("positions")
        if p:
            self.coord_label.config(text=f"保存済み: {tuple(p[0])} → {tuple(p[1])}" + ("（使用）" if self.reuse.get() else "（未使用）"))
        elif self.positions:
            self.coord_label.config(text=f"今回指定: {self.positions[0]} → {self.positions[1]}")
        else:
            self.coord_label.config(text="未設定：2点をクリックして指定してください")

    def select_coordinates(self):
        if self.running:
            return
        self.root.withdraw()
        overlay = tk.Toplevel(self.root)
        overlay.attributes("-fullscreen", True)
        overlay.attributes("-topmost", True)
        overlay.attributes("-alpha", 0.25)
        overlay.configure(bg="gray")

        canvas = tk.Canvas(
            overlay, bg="gray", highlightthickness=0,
            cursor="crosshair"
        )
        canvas.pack(fill="both", expand=True)
        points = []
        rectangle = None

        def click(event):
            nonlocal rectangle
            point = (event.x_root, event.y_root)
            points.append(point)
            if len(points) == 1:
                # Canvas coordinates are relative to the overlay, not the screen.
                rectangle = canvas.create_rectangle(
                    event.x, event.y, event.x, event.y,
                    outline="red", width=3, dash=(8, 5)
                )
            elif len(points) == 2:
                overlay.destroy()

        def move(event):
            if len(points) == 1 and rectangle is not None:
                x1, y1 = points[0]
                canvas.coords(
                    rectangle,
                    x1 - canvas.winfo_rootx(),
                    y1 - canvas.winfo_rooty(),
                    event.x, event.y
                )

        canvas.bind("<Button-1>", click)
        canvas.bind("<Motion>", move)
        overlay.bind("<Escape>", lambda event: overlay.destroy())
        overlay.focus_force()
        self.root.wait_window(overlay)
        self.root.deiconify()
        self.root.lift()
        if len(points) == 2:
            x1, y1 = points[0]
            x2, y2 = points[1]
            if x1 == x2 or y1 == y2:
                messagebox.showerror("座標エラー", "幅と高さが0にならない2点を選択してください。")
                return
            self.positions = [[min(x1, x2), min(y1, y2)], [max(x1, x2), max(y1, y2)]]
            self.config_data["positions"] = self.positions
            self.reuse.set(True)
            self.save_config()
            self.update_coordinates()
            self.status.set("撮影範囲を保存しました")
        else:
            self.status.set("座標指定をキャンセルしました")

    def start(self):
        if self.running:
            return
        try:
            count = int(self.pages.get().strip())
            if not 1 <= count <= 9999:
                raise ValueError
        except ValueError:
            messagebox.showerror("入力エラー", "ページ数は1～9999の整数で入力してください。")
            return
        try:
            delay = float(self.page_delay.get().strip())
            if not math.isfinite(delay) or not 0.1 <= delay <= 60:
                raise ValueError
        except ValueError:
            messagebox.showerror("入力エラー", "2枚目以降の待機時間は0.1～60秒で入力してください。")
            return
        folder = Path(self.folder.get().strip())
        if not folder.is_dir():
            messagebox.showerror("保存先エラー", "存在する保存先フォルダを指定してください。")
            return
        points = self.config_data.get("positions") if self.reuse.get() else self.positions
        if not points:
            messagebox.showerror("座標エラー", "撮影範囲を指定するか、保存済みの座標を使用してください。")
            return
        x, y = points[0]
        width, height = points[1][0] - x, points[1][1] - y
        sw, sh = pyautogui.size()
        if width <= 0 or height <= 0 or x < 0 or y < 0 or x + width > sw or y + height > sh:
            messagebox.showerror("座標エラー", "撮影範囲が現在のメイン画面からはみ出しています。再指定してください。")
            return
        if any((folder / f"slide_{i:03}.png").exists() for i in range(1, count + 1)):
            if not messagebox.askyesno("上書き確認", "同名の画像があります。上書きして続行しますか？"):
                return
        self.config_data["folder"] = str(folder)
        self.save_config()
        self.running = True
        self.stop_event.clear()
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.select_btn.config(state="disabled")
        self.browse_btn.config(state="disabled")
        self.progress.set(f"0 / {count} 枚")
        threading.Thread(target=self.capture, args=(count, folder, (x, y, width, height), self.page_key.get(), delay), daemon=True).start()

    def ui(self, function):
        try:
            self.root.after(0, function)
        except RuntimeError:
            pass

    def wait(self, seconds, label):
        remaining = seconds
        while remaining > 0:
            if self.stop_event.is_set():
                return False
            self.ui(lambda r=remaining: self.status.set(f"{label}: あと{r:.1f}秒"))
            step = min(0.1, remaining)
            if self.stop_event.wait(step):
                return False
            remaining -= step
        return not self.stop_event.is_set()

    def capture(self, count, folder, region, page_key, delay):
        completed = 0
        result = "撮影を停止しました"
        try:
            if not self.wait(10, "最初の撮影まで"):
                return
            for i in range(count):
                if self.stop_event.is_set():
                    break
                image = pyautogui.screenshot(region=region)
                image.save(folder / f"slide_{i+1:03}.png")
                completed += 1
                self.ui(lambda n=completed: self.progress.set(f"{n} / {count} 枚"))
                if i < count - 1:
                    pyautogui.press(page_key)
                    if not self.wait(delay, "次の撮影まで"):
                        break
            if completed == count:
                result = f"撮影完了: {completed}枚を保存しました"
        except (OSError, pyautogui.FailSafeException, Exception) as exc:
            result = f"エラー: {exc}"
        finally:
            self.ui(lambda message=result, success=(completed == count and result.startswith("撮影完了")): self.finish(message, success))

    def finish(self, result, success=False):
        self.running = False
        self.status.set(result)
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.select_btn.config(state="normal")
        self.browse_btn.config(state="normal")
        if success:
            # 撮影完了時だけアプリを前面に戻す
            self.root.deiconify()
            self.root.lift()
            self.root.attributes("-topmost", True)
            self.root.after(500, lambda: self.root.attributes("-topmost", False))
            self.root.focus_force()

    def stop(self):
        self.stop_event.set()
        self.status.set("停止処理中...")

    def close(self):
        if self.running:
            self.stop_event.set()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
