"""Two presentations of one Tk session. Keep live and answer widgets mounted."""
import tkinter as tk


class TopLayout:
    def __init__(self, app, footer):
        self.app = app
        self.footer = footer
        self.active = self.folded = False
        self.toggle = app._btn(app._bar1, "Top", self.switch, font_size=9, padx=6)
        self.toggle.pack(side="left", before=app.btn_rec)
        self.header = tk.Frame(app._overlay, bg=app.panel_bg)
        self.actions = tk.Frame(app._overlay, bg=app.panel_bg)
        cyan = "#72dcf7"
        tk.Label(self.header, text="●  Kiyra", fg=cyan, bg=app.panel_bg,
                 font=(app.font_family, 10, "bold")).pack(side="left")

        def button(row, title, action, side="right", **style):
            b = app._btn(row, title, action, font_size=9, padx=6, pady=3, **style)
            b.pack(side=side, padx=2)
            return b

        button(self.header, "×", app._on_close)
        self.restore = button(self.header, "Classic", self.switch, fg=cyan)
        self.hide = button(self.header, "Hide", app.toggle_mini)
        button(self.header, "Screenshot", app.btn_screenshot.invoke)
        self.send = button(self.actions, "Send", app.btn_send.invoke, bg=cyan, fg="#082233")
        self.fold = button(self.actions, "Collapse", self.collapse)
        self.copy = button(self.actions, "Copy", self.copy_answer, "left")
        button(self.actions, "Clear", app.clear_inputs, "left")

    def copy_answer(self):
        parts = [w.get("1.0", "end-1c").strip()
                 for frame in self.app._answer_widgets if frame.winfo_exists()
                 for w in frame.winfo_children() if isinstance(w, tk.Text)]
        text = "\n\n".join(filter(None, parts))
        if text:
            self.app.root.clipboard_clear()
            self.app.root.clipboard_append(text)
            self.copy.configure(text="Copied")
            self.copy.after(1200, lambda: self.copy.configure(text="Copy"))

    def size(self):
        root = self.app.root
        root.update_idletasks()
        w = min(480, root.winfo_screenwidth())
        h = (self.header.winfo_reqheight() + self.app._bar2.winfo_reqheight()
             + self.actions.winfo_reqheight() + 42)
        if not self.folded:
            h += round(140 * self.app._ui_scale)
        root.geometry(f"{w}x{h}+{(root.winfo_screenwidth()-w)//2}+12")

    def collapse(self):
        self.folded = not self.folded
        self.fold.configure(text="Expand" if self.folded else "Collapse")
        if self.folded:
            self.app._panel.pack_forget()
        else:
            self.app._panel.pack(**self.panel_options)
        self.size()

    def switch(self):
        a = self.app
        root = a.root
        root.update_idletasks()
        if not self.active:
            self.original = root.geometry(), root.minsize(), a.txt_live.cget("height")
            self.panel_options = a._panel.pack_info()
            self.options = [(w, w.pack_info()) for w in
                            (a._bar1, a._manual_frame, self.footer, a.btn_screenshot,
                             a.btn_clear_mode, a.btn_send, a._features_panel) if w.winfo_manager() == "pack"]
            for w, _ in self.options:
                w.pack_forget()
            self.header.pack(before=a._bar2, fill="x", padx=10, pady=(8, 0))
            self.actions.pack(side="bottom", before=a._panel, fill="x", padx=10, pady=(0, 8))
            a.txt_live.configure(height=2)
            self.send.configure(state=a.btn_send.cget("state"))
            root.minsize(1, 1)
            self.active = True
            self.size()
        else:
            self.header.pack_forget()
            self.actions.pack_forget()
            if self.folded:
                a._panel.pack(**self.panel_options)
                self.folded = False
                self.fold.configure(text="Collapse")
            for w, opts in self.options:
                if w is a._bar1:
                    opts["before"] = a._bar2
                elif w is a._manual_frame:
                    opts["before"] = a._listening_slot
                elif w is self.footer:
                    opts["before"] = a._panel
                elif w.master is a._bar2:
                    opts["before"] = a.txt_live.master
                w.pack(**opts)
            geometry, minimum, height = self.original
            a.txt_live.configure(height=height)
            root.minsize(*minimum)
            root.geometry(geometry)
            self.active = False
        root.update_idletasks()
