import pyautogui
import time
import tkinter as tk
from tkinter import filedialog
import json
from pathlib import Path

# 保存先をエクスプローラーのフォルダ選択画面で指定
folder_root = tk.Tk()
folder_root.withdraw()
folder_root.attributes("-topmost", True)
try:
    selected_folder = filedialog.askdirectory(
        parent=folder_root,
        title="スクリーンショットの保存先を選択してください",
        initialdir=str(Path.home()),
        mustexist=True,
    )
finally:
    folder_root.destroy()

if not selected_folder:
    print("保存先が選択されなかったため、終了します")
    raise SystemExit

save_folder = Path(selected_folder)
print(f"保存先：{save_folder}")

# 座標の保存ファイル
config_file = Path(__file__).resolve().with_name("screenshot_config.json")

# 撮影ページ数を入力
while True:
    try:
        pages = int(input("撮影するページ数を入力してください："))

        if pages > 0:
            break
        else:
            print("1以上の数字を入力してください")

    except ValueError:
        print("整数を入力してください")


# 前回の座標を読み込む
positions = []
use_previous = False

if config_file.exists():

    try:
        with open(config_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        previous_positions = data["positions"]
        if not isinstance(previous_positions, list):
            raise ValueError("座標データが不正です")

        if (
            len(previous_positions) != 2
            or any(
                not isinstance(p, (list, tuple))
                or len(p) != 2
                or any(type(v) is not int for v in p)
                for p in previous_positions
            )
        ):
            raise ValueError("座標データが不正です")

        print("\n前回の座標")
        print(f"左上：{tuple(previous_positions[0])}")
        print(f"右下：{tuple(previous_positions[1])}")

        while True:
            answer = input(
                "\n前回の座標を使いますか？(y/n)："
            ).strip().lower()

            if answer == "y":
                positions = previous_positions
                use_previous = True
                break

            elif answer == "n":
                break

            else:
                print("y または n を入力してください")

    except (OSError, ValueError, KeyError, TypeError):
        print("前回の座標を読み込めませんでした")
        print("新しく座標を指定してください")


# 新しく座標を指定する場合
if not use_previous:

    # 座標指定用ウィンドウ
    root = tk.Tk()
    root.bind("<Escape>", lambda event: root.destroy())
    root.attributes("-fullscreen", True)
    root.attributes("-alpha", 0.25)
    root.attributes("-topmost", True)

    root.configure(bg="gray")
    root.config(cursor="crosshair")

    def get_position(event):
        x = event.x_root
        y = event.y_root

        positions.append((x, y))

        print(f"座標取得：({x}, {y})")

        if len(positions) == 1:
            print("次にスライドの右下をクリックしてください")

        elif len(positions) == 2:
            root.destroy()

    root.bind("<Button-1>", get_position)

    print("\nスライドの左上をクリックしてください")
    root.mainloop()

    if len(positions) != 2:
        print("座標指定が完了しませんでした")
        raise SystemExit


# 座標取得
x1, y1 = positions[0]
x2, y2 = positions[1]

# 撮影範囲
x = min(x1, x2)
y = min(y1, y2)

width = abs(x2 - x1)
height = abs(y2 - y1)

if width == 0 or height == 0:
    print("撮影範囲が正しくありません")
    raise SystemExit

print("\n撮影範囲")
print(f"左上：({x}, {y})")
print(f"幅：{width}")
print(f"高さ：{height}")


# 新しく指定した座標を保存
if not use_previous:

    data = {
        "positions": [
            [x, y],
            [x + width, y + height]
        ]
    }

    try:
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
        print("新しい座標を保存しました")
    except OSError as e:
        print(f"座標を保存できませんでした：{e}")

else:
    print("前回の座標を使用します")


# 1枚目の撮影前に10秒待機
print("\n10秒後に撮影を開始します")
time.sleep(10)


# 自動スクショ開始
try:
    for i in range(pages):

        # スクショ撮影
        img = pyautogui.screenshot(
            region=(x, y, width, height)
        )

        # 指定フォルダに保存
        img.save(save_folder / f"slide_{i+1:03}.png")

        print(f"{i+1}/{pages} ページ保存完了")

        # ↓キーで次のページへ
        if i < pages - 1:
            pyautogui.press("down")

            # 次のページが表示されるまで3秒待機
            time.sleep(3)

except KeyboardInterrupt:
    print("\n撮影を中断しました")
except (OSError, pyautogui.FailSafeException) as e:
    print(f"\n撮影中にエラーが発生しました：{e}")
else:
    print("\nすべての撮影が完了しました")
