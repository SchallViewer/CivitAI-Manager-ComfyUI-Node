import tkinter as tk
from tkinter import ttk


class LoraPathWindow:
    def __init__(self, root):
        self.root = root
        self.root.title("LoRA Path")

        frame = ttk.Frame(root, padding=16)
        frame.grid(sticky="nsew")
        root.columnconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        ttk.Label(frame, text="LoRA path").grid(row=0, column=0, sticky="w")
        self.path_entry = ttk.Entry(frame, width=60)
        self.path_entry.grid(row=1, column=0, sticky="ew", pady=(4, 12))
        self.path_entry.focus_set()

        ttk.Button(frame, text="Send", command=self.send_path).grid(
            row=2, column=0, sticky="e"
        )

    def send_path(self):
        print(self.path_entry.get(), flush=True)


if __name__ == "__main__":
    root = tk.Tk()
    LoraPathWindow(root)
    root.mainloop()
