"""Static skin preview. Run with python preview_skins_v1.py."""
import json
import re
import tkinter as tk
from pathlib import Path
from PIL import Image, ImageTk

ASSETS = Path(__file__).resolve().parent / "assets"


def scan(folder=ASSETS):
    """Use data-only packs. Ignore incomplete copies until the next scan."""
    packs = {}
    for file in folder.glob("*/manifest.json"):
        try:
            data = json.loads(file.read_text(encoding="utf-8-sig"))
            key = file.parent.name
            if not isinstance(data, dict) or data.get("id") != key:
                continue
            if data.get("schema") != 1 or data.get("kind") != "static":
                continue
            if data["anchor"] != [0.5, 1] or not isinstance(data["order"], int):
                continue
            if not all(isinstance(data[field], str) for field in ("image", "name", "title", "accent")):
                continue
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", data["accent"]):
                continue
            if not re.fullmatch(r"[a-zA-Z0-9_-]+\.png", data["image"]):
                continue
            path = file.with_name(data["image"])
            stat = path.stat()
            packs[key] = dict(data, path=path, stamp=(stat.st_mtime_ns, stat.st_size))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return dict(sorted(packs.items(), key=lambda pair: (pair[1]["order"], pair[0])))


class Preview:
    def __init__(self, root, folder=ASSETS):
        self.root, self.folder = root, folder
        self.packs, self.active, self.photo = None, None, None
        root.title("ds-KM-pet  /  角色试衣间")
        root.configure(bg="#F2F4FA")
        root.resizable(False, False)
        self.heading = tk.Label(root, font=("Microsoft YaHei UI", 17, "bold"), bg="#F2F4FA")
        self.heading.pack(pady=(18, 4))
        self.canvas = tk.Canvas(root, width=460, height=350, highlightthickness=0, bg="#F2F4FA")
        self.canvas.pack()
        self.actor = self.canvas.create_image(230, 342, anchor="s")
        self.bar = tk.Frame(root, bg="#F2F4FA")
        self.bar.pack(padx=12, pady=8)
        self.status = tk.Label(root, bg="#F2F4FA", fg="#526078", font=("Microsoft YaHei UI", 10))
        self.status.pack(pady=(3, 14))
        root.bind("<Left>", lambda _: self.step(-1))
        root.bind("<Right>", lambda _: self.step(1))
        root.bind("<Escape>", lambda _: root.destroy())
        self.poll()

    def poll(self):
        self.refresh()
        self.root.after(1000, self.poll)

    def refresh(self):
        packs = scan(self.folder)
        if self.packs == packs:
            return
        old = self.packs or {}
        self.packs = packs
        for button in self.bar.winfo_children():
            button.destroy()
        self.buttons = {}
        for i, (key, pack) in enumerate(packs.items()):
            button = tk.Button(self.bar, text=pack["name"], command=lambda k=key: self.show(k),
                               font=("Microsoft YaHei UI", 10), relief="flat", padx=12, pady=6,
                               bg="white", fg="#223249", cursor="hand2")
            button.grid(row=i // 5, column=i % 5, padx=3, pady=3)
            self.buttons[key] = button
        if self.active in packs:
            if old.get(self.active) != packs[self.active]:
                self.show(self.active)
            else:
                self.highlight()
            return
        for key in packs:
            if self.show(key):
                return
        self.active = self.photo = None
        self.canvas.itemconfigure(self.actor, image="")
        self.heading.configure(text="等待角色素材")
        self.status.configure(text="请将有效的皮肤包放入 assets 目录")

    def step(self, direction):
        keys = list(self.packs)
        if keys:
            pos = keys.index(self.active) if self.active in keys else -1
            self.show(keys[(pos + direction) % len(keys)])

    def highlight(self):
        for key, button in self.buttons.items():
            active = key == self.active
            button.configure(bg=self.packs[key]["accent"] if active else "white",
                             fg="white" if active else "#223249")

    def show(self, key):
        pack = self.packs[key]
        try:
            with Image.open(pack["path"], formats=["PNG"]) as img:
                if max(img.size) > 4096 or "A" not in img.getbands():
                    raise ValueError("Expect an RGBA PNG up to 4096 pixels")
                img.thumbnail((435, 338), Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(img, master=self.root)
        except (OSError, ValueError, SyntaxError, tk.TclError, Image.DecompressionBombError):
            self.status.configure(text=f"{pack['name']} 图片暂不可用，等待文件更新")
            return False
        self.canvas.itemconfigure(self.actor, image=photo)
        self.photo, self.active = photo, key
        self.heading.configure(text=f"{pack['name']}  ·  {pack['title']}", fg=pack["accent"])
        self.status.configure(text="←  → 切换角色     /     自动检测素材变化     /     Esc 退出")
        self.highlight()
        return True


if __name__ == "__main__":
    window = tk.Tk()
    Preview(window)
    window.mainloop()
