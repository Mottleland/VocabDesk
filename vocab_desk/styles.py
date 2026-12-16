from tkinter import font, ttk

BG = "#F5F6F8"
WHITE = "#FFFFFF"
INK = "#20242C"
MUTED = "#667386"
LINE = "#E4E7EC"
BLUE = "#376DE0"
HOVER = "#2F5FC5"
TINT = "#EDF3FF"
RED = "#C44946"


def setup(root):
    base = font.nametofont("TkDefaultFont")
    if "Microsoft YaHei UI" in font.families():
        base.configure(family="Microsoft YaHei UI")
    family = base.actual("family")
    base.configure(size=10)
    small = (family, 9)
    root.option_add("*TCombobox*Listbox.font", base)
    root.configure(background=BG)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=base, foreground=INK, background=WHITE)
    style.configure("Page.TFrame", background=BG)
    style.configure("Card.TFrame", background=WHITE, bordercolor=LINE,
                    lightcolor=WHITE, darkcolor=WHITE, relief="solid", borderwidth=1)
    style.configure("Brand.TLabel", background=BG, font=(family, 12, "bold"))
    style.configure("Title.TLabel", font=(family, 10, "bold"))
    style.configure("Hint.TLabel", foreground=MUTED, font=small)
    style.configure("Status.TLabel", foreground=MUTED, font=small, background=BG)
    style.configure("Count.TLabel", foreground=BLUE, background=TINT, padding=(6, 1), font=small)
    style.configure("TEntry", padding=(7, 5), fieldbackground=WHITE,
                    bordercolor=LINE, lightcolor=WHITE, darkcolor=WHITE)
    style.map("TEntry", bordercolor=[("focus", BLUE)], fieldbackground=[("readonly", BG)])
    style.configure("TCombobox", padding=(5, 4), arrowsize=13, bordercolor=LINE,
                    lightcolor=WHITE, darkcolor=WHITE, arrowcolor=MUTED)
    style.map("TCombobox", fieldbackground=[("readonly", WHITE)],
              selectbackground=[("readonly", WHITE)], selectforeground=[("readonly", INK)])
    for name, bg, fg, hover in [
        ("TButton", BG, INK, LINE), ("Primary.TButton", BLUE, WHITE, HOVER),
        ("Accent.TButton", TINT, HOVER, "#DCE8FF"),
        ("Delete.TButton", WHITE, RED, "#FFF1F0"),
        ("Quiet.TButton", WHITE, MUTED, BG)
    ]:
        style.configure(name, background=bg, foreground=fg, relief="flat",
                        borderwidth=0, padding=(10, 6), width=0, focuscolor=bg)
        style.map(name, background=[("disabled", BG), ("active", hover)],
                  foreground=[("disabled", "#9AA4B4")], relief=[("pressed", "flat")])
    for name in ("Quiet.TButton", "Delete.TButton"):
        style.configure(name, padding=(6, 2), font=small)
    style.configure("Treeview", background=WHITE, fieldbackground=WHITE, foreground=INK,
                    borderwidth=0, rowheight=base.metrics("linespace") + 15)
    style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    style.map("Treeview", background=[("selected", TINT)], foreground=[("selected", HOVER)])
    style.configure("Vertical.TScrollbar", arrowsize=11, gripcount=0,
                    background=LINE, troughcolor=WHITE, bordercolor=WHITE,
                    arrowcolor=MUTED, lightcolor=LINE, darkcolor=LINE)
