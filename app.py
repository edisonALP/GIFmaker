import os
import shutil
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk
from tkinterdnd2 import DND_FILES, TkinterDnD

import converter
from preview import AnimatedGifLabel

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

ACCENT = "#89b4fa"
BG_CARD = "#313244"
BG_DEEP = "#181825"
BG_BASE = "#1e1e2e"
TEXT_DIM = "#a6adc8"
TEXT_MUTED = "#585b70"
GREEN = "#a6e3a1"
RED = "#f38ba8"

QUALITY_MAP = {"Klein": 64, "Mittel": 128, "Hoch": 192, "Max": 256}
LOOP_MAP = {"∞": 0, "1×": -1, "2×": 1, "3×": 2}

VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v", ".flv", ".wmv"}


class App(TkinterDnD.Tk):
    def __init__(self):
        super().__init__()
        self.title("Video → GIF Converter")
        self.resizable(False, False)
        self.configure(bg=BG_BASE)

        self._video_path = None
        self._orig_w = 1
        self._orig_h = 1
        self._tmp_gif = None
        self._stop_event = None
        self._converting = False

        # aspect ratio lock state
        self._ar_locked = True
        self._updating_size = False

        self._build_ui()
        self._set_converting(False)

    # ------------------------------------------------------------------ build

    def _build_ui(self):
        root = ctk.CTkFrame(self, fg_color=BG_BASE)
        root.pack(fill="both", expand=True, padx=20, pady=20)

        self._build_dropzone(root)
        self._build_file_info(root)
        self._build_settings(root)
        self._build_bottom_row(root)
        self._build_convert_btn(root)
        self._build_progress(root)
        self._build_preview(root)

    def _build_dropzone(self, parent):
        frame = ctk.CTkFrame(parent, fg_color=BG_DEEP, corner_radius=8,
                             border_width=2, border_color=TEXT_MUTED)
        frame.pack(fill="x", pady=(0, 12))

        inner = ctk.CTkFrame(frame, fg_color="transparent")
        inner.pack(pady=20, padx=20)

        ctk.CTkLabel(inner, text="🎬", font=("Segoe UI Emoji", 28),
                     text_color=TEXT_DIM).pack()
        ctk.CTkLabel(inner, text="Video hierher ziehen oder klicken zum Auswählen",
                     font=("Segoe UI", 13, "bold"), text_color=TEXT_DIM).pack(pady=(4, 2))
        ctk.CTkLabel(inner, text="MP4  ·  MOV  ·  AVI  ·  MKV  ·  WebM",
                     font=("Segoe UI", 10), text_color=TEXT_MUTED).pack()

        frame.bind("<Button-1>", lambda _: self._browse())
        inner.bind("<Button-1>", lambda _: self._browse())
        for w in inner.winfo_children():
            w.bind("<Button-1>", lambda _: self._browse())

        frame.drop_target_register(DND_FILES)
        frame.dnd_bind("<<Drop>>", self._on_drop)
        self._dropzone = frame

    def _build_file_info(self, parent):
        self._info_frame = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=6)
        # hidden until file selected

        inner = ctk.CTkFrame(self._info_frame, fg_color="transparent")
        inner.pack(fill="x", padx=12, pady=8)

        ctk.CTkLabel(inner, text="📄", font=("Segoe UI Emoji", 16),
                     text_color=TEXT_DIM).pack(side="left", padx=(0, 8))

        txt = ctk.CTkFrame(inner, fg_color="transparent")
        txt.pack(side="left", fill="x", expand=True)
        self._lbl_filename = ctk.CTkLabel(txt, text="", font=("Segoe UI", 12, "bold"),
                                          anchor="w", text_color="#cdd6f4")
        self._lbl_filename.pack(anchor="w")
        self._lbl_meta = ctk.CTkLabel(txt, text="", font=("Segoe UI", 10),
                                      anchor="w", text_color=TEXT_DIM)
        self._lbl_meta.pack(anchor="w")

        ctk.CTkButton(inner, text="✕", width=28, height=28, corner_radius=4,
                      fg_color=TEXT_MUTED, hover_color=RED, text_color="#1e1e2e",
                      command=self._clear_file).pack(side="right")

    def _build_settings(self, parent):
        grid = ctk.CTkFrame(parent, fg_color="transparent")
        grid.pack(fill="x", pady=(0, 12))
        grid.columnconfigure((0, 1), weight=1)

        self._build_fps(grid, 0, 0)
        self._build_quality(grid, 0, 1)
        self._build_loop(grid, 1, 0)
        self._build_size(grid, 1, 1)

    def _card(self, parent, row, col, label):
        f = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=6)
        f.grid(row=row, column=col, padx=4, pady=4, sticky="nsew")
        ctk.CTkLabel(f, text=label, font=("Segoe UI", 10, "bold"),
                     text_color=TEXT_DIM).pack(anchor="w", padx=12, pady=(10, 4))
        return f

    def _build_fps(self, parent, row, col):
        card = self._card(parent, row, col, "🎞  FPS")
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=12, pady=(0, 10))

        self._fps_var = tk.IntVar(value=15)
        self._fps_lbl = ctk.CTkLabel(inner, text="15", width=36,
                                     fg_color="#45475a", corner_radius=4,
                                     font=("Segoe UI", 12), text_color="#cdd6f4")
        self._fps_lbl.pack(side="right")

        slider = ctk.CTkSlider(inner, from_=5, to=30, number_of_steps=25,
                               variable=self._fps_var, command=self._on_fps,
                               button_color=ACCENT, progress_color=ACCENT)
        slider.pack(side="left", fill="x", expand=True, padx=(0, 8))

        hints = ctk.CTkFrame(card, fg_color="transparent")
        hints.pack(fill="x", padx=12, pady=(0, 8))
        ctk.CTkLabel(hints, text="5", font=("Segoe UI", 9), text_color=TEXT_MUTED).pack(side="left")
        ctk.CTkLabel(hints, text="30", font=("Segoe UI", 9), text_color=TEXT_MUTED).pack(side="right")

    def _on_fps(self, v):
        self._fps_lbl.configure(text=str(int(v)))

    def _build_quality(self, parent, row, col):
        card = self._card(parent, row, col, "🎨  Qualität")
        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=12, pady=(0, 10))

        self._quality_var = tk.StringVar(value="Mittel")
        self._quality_btns = {}
        for q in ("Klein", "Mittel", "Hoch", "Max"):
            b = ctk.CTkButton(btn_row, text=q, width=0, height=28, corner_radius=4,
                              font=("Segoe UI", 10),
                              command=lambda v=q: self._set_quality(v))
            b.pack(side="left", fill="x", expand=True, padx=2)
            self._quality_btns[q] = b
        self._set_quality("Mittel")

    def _set_quality(self, v):
        self._quality_var.set(v)
        for k, b in self._quality_btns.items():
            if k == v:
                b.configure(fg_color=ACCENT, text_color="#1e1e2e", font=("Segoe UI", 10, "bold"))
            else:
                b.configure(fg_color="#45475a", text_color=TEXT_DIM, font=("Segoe UI", 10))

    def _build_loop(self, parent, row, col):
        card = self._card(parent, row, col, "🔁  Loop")
        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=12, pady=(0, 10))

        self._loop_var = tk.StringVar(value="∞")
        self._loop_btns = {}
        for lbl in ("∞", "1×", "2×", "3×"):
            b = ctk.CTkButton(btn_row, text=lbl, width=0, height=28, corner_radius=4,
                              font=("Segoe UI", 10),
                              command=lambda v=lbl: self._set_loop(v))
            b.pack(side="left", fill="x", expand=True, padx=2)
            self._loop_btns[lbl] = b
        self._set_loop("∞")

    def _set_loop(self, v):
        self._loop_var.set(v)
        for k, b in self._loop_btns.items():
            if k == v:
                b.configure(fg_color=ACCENT, text_color="#1e1e2e", font=("Segoe UI", 10, "bold"))
            else:
                b.configure(fg_color="#45475a", text_color=TEXT_DIM, font=("Segoe UI", 10))

    def _build_size(self, parent, row, col):
        card = self._card(parent, row, col, "📐  Größe")

        header = ctk.CTkFrame(card, fg_color="transparent")
        header.pack(fill="x", padx=12)

        self._lock_btn = ctk.CTkButton(
            header, text="🔒  Proportional", width=130, height=24,
            corner_radius=4, font=("Segoe UI", 10),
            fg_color="#45475a", text_color=GREEN,
            command=self._toggle_ar_lock,
        )
        self._lock_btn.pack(side="right")

        fields = ctk.CTkFrame(card, fg_color="transparent")
        fields.pack(fill="x", padx=12, pady=(6, 4))

        # Breite
        wf = ctk.CTkFrame(fields, fg_color="transparent")
        wf.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(wf, text="Breite", font=("Segoe UI", 9), text_color=TEXT_MUTED).pack(anchor="w")
        self._w_var = tk.StringVar(value="640")
        self._w_entry = ctk.CTkEntry(wf, textvariable=self._w_var, width=70,
                                     font=("Segoe UI", 12), justify="center")
        self._w_entry.pack(side="left")
        ctk.CTkLabel(wf, text="px", font=("Segoe UI", 9), text_color=TEXT_MUTED).pack(side="left", padx=(3, 0))
        self._w_var.trace_add("write", self._on_width_changed)

        ctk.CTkLabel(fields, text="🔗", font=("Segoe UI Emoji", 14),
                     text_color=ACCENT).pack(side="left", padx=8)

        # Höhe
        hf = ctk.CTkFrame(fields, fg_color="transparent")
        hf.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(hf, text="Höhe", font=("Segoe UI", 9), text_color=TEXT_MUTED).pack(anchor="w")
        self._h_var = tk.StringVar(value="360")
        self._h_entry = ctk.CTkEntry(hf, textvariable=self._h_var, width=70,
                                     font=("Segoe UI", 12), justify="center",
                                     text_color=TEXT_DIM)
        self._h_entry.pack(side="left")
        ctk.CTkLabel(hf, text="px", font=("Segoe UI", 9), text_color=TEXT_MUTED).pack(side="left", padx=(3, 0))
        self._h_var.trace_add("write", self._on_height_changed)

        self._ar_hint = ctk.CTkLabel(card, text="🔒 Höhe wird automatisch berechnet",
                                     font=("Segoe UI", 9), text_color=TEXT_DIM,
                                     fg_color=BG_DEEP, corner_radius=4)
        self._ar_hint.pack(fill="x", padx=12, pady=(0, 10), ipady=3)

        self._update_ar_ui()

    def _toggle_ar_lock(self):
        self._ar_locked = not self._ar_locked
        self._update_ar_ui()

    def _update_ar_ui(self):
        if self._ar_locked:
            self._lock_btn.configure(text="🔒  Proportional", text_color=GREEN)
            self._h_entry.configure(state="disabled", text_color=TEXT_MUTED)
            self._ar_hint.configure(text="🔒 Höhe wird automatisch berechnet")
        else:
            self._lock_btn.configure(text="🔓  Frei", text_color=TEXT_DIM)
            self._h_entry.configure(state="normal", text_color="#cdd6f4")
            self._ar_hint.configure(text="🔓 Breite & Höhe unabhängig einstellen")

    def _on_width_changed(self, *_):
        if self._updating_size or not self._ar_locked:
            return
        try:
            w = int(self._w_var.get())
            if w > 0 and self._orig_w > 0:
                self._updating_size = True
                h = round(w * self._orig_h / self._orig_w)
                self._h_var.set(str(h))
        except ValueError:
            pass
        finally:
            self._updating_size = False

    def _on_height_changed(self, *_):
        if self._updating_size or not self._ar_locked:
            return
        try:
            h = int(self._h_var.get())
            if h > 0 and self._orig_h > 0:
                self._updating_size = True
                w = round(h * self._orig_w / self._orig_h)
                self._w_var.set(str(w))
        except ValueError:
            pass
        finally:
            self._updating_size = False

    def _build_bottom_row(self, parent):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=(0, 12))
        row.columnconfigure((0, 1), weight=1)

        # Metadata toggle
        meta = ctk.CTkFrame(row, fg_color=BG_CARD, corner_radius=6)
        meta.grid(row=0, column=0, padx=(0, 4), sticky="nsew")

        meta_inner = ctk.CTkFrame(meta, fg_color="transparent")
        meta_inner.pack(fill="x", padx=12, pady=10)

        self._meta_var = tk.BooleanVar(value=True)
        ctk.CTkSwitch(meta_inner, text="", variable=self._meta_var,
                      onvalue=True, offvalue=False,
                      button_color=GREEN, progress_color=GREEN).pack(side="left", padx=(0, 8))

        txt = ctk.CTkFrame(meta_inner, fg_color="transparent")
        txt.pack(side="left")
        ctk.CTkLabel(txt, text="🧹 Metadaten entfernen",
                     font=("Segoe UI", 12, "bold"), text_color="#cdd6f4").pack(anchor="w")
        ctk.CTkLabel(txt, text="EXIF & App-Daten aus GIF löschen",
                     font=("Segoe UI", 9), text_color=TEXT_DIM).pack(anchor="w")

        # Output folder
        out = ctk.CTkFrame(row, fg_color=BG_CARD, corner_radius=6)
        out.grid(row=0, column=1, padx=(4, 0), sticky="nsew")

        out_inner = ctk.CTkFrame(out, fg_color="transparent")
        out_inner.pack(fill="both", padx=12, pady=10, expand=True)

        ctk.CTkLabel(out_inner, text="💾  Zielordner",
                     font=("Segoe UI", 10, "bold"), text_color=TEXT_DIM).pack(anchor="w")

        btn_row = ctk.CTkFrame(out_inner, fg_color="transparent")
        btn_row.pack(fill="x", pady=(4, 0))

        self._outdir_var = tk.StringVar(value="")
        self._outdir_lbl = ctk.CTkLabel(btn_row, textvariable=self._outdir_var,
                                        font=("Segoe UI", 10), text_color=TEXT_DIM,
                                        fg_color="#45475a", corner_radius=4,
                                        anchor="w")
        self._outdir_lbl.pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 6))

        ctk.CTkButton(btn_row, text="Ändern", width=70, height=28, corner_radius=4,
                      font=("Segoe UI", 10), fg_color=TEXT_MUTED,
                      command=self._pick_outdir).pack(side="right")

        self._outdir = None
        self._outdir_var.set("Gleicher Ordner wie Video")

    def _pick_outdir(self):
        d = filedialog.askdirectory(title="Zielordner wählen")
        if d:
            self._outdir = d
            self._outdir_var.set(os.path.basename(d) or d)

    def _build_convert_btn(self, parent):
        self._convert_btn = ctk.CTkButton(
            parent, text="▶  In GIF umwandeln",
            font=("Segoe UI", 14, "bold"), height=44, corner_radius=6,
            fg_color=ACCENT, text_color="#1e1e2e",
            hover_color="#74c7ec",
            command=self._on_convert,
        )
        self._convert_btn.pack(fill="x", pady=(0, 8))

        self._cancel_btn = ctk.CTkButton(
            parent, text="✕  Abbrechen",
            font=("Segoe UI", 12), height=36, corner_radius=6,
            fg_color=RED, text_color="#1e1e2e",
            command=self._on_cancel,
        )

        self._status_lbl = ctk.CTkLabel(parent, text="", font=("Segoe UI", 10),
                                         text_color=RED)
        self._status_lbl.pack(fill="x")

    def _build_progress(self, parent):
        self._progress = ctk.CTkProgressBar(parent, height=6, corner_radius=3,
                                             progress_color=ACCENT, fg_color="#313244")
        self._progress.pack(fill="x", pady=(4, 8))
        self._progress.set(0)

    def _build_preview(self, parent):
        self._preview_frame = ctk.CTkFrame(parent, fg_color=BG_DEEP, corner_radius=6,
                                            border_width=1, border_color=BG_CARD)
        self._preview_frame.pack(fill="x")

        ctk.CTkLabel(self._preview_frame, text="Vorschau",
                     font=("Segoe UI", 10), text_color=TEXT_MUTED).pack(pady=(12, 4))

        self._preview_placeholder = ctk.CTkLabel(
            self._preview_frame, text="🖼",
            font=("Segoe UI Emoji", 24), text_color="#45475a",
        )
        self._preview_placeholder.pack(pady=4)

        self._preview_hint = ctk.CTkLabel(
            self._preview_frame, text="Vorschau erscheint nach der Konvertierung",
            font=("Segoe UI", 10), text_color=TEXT_MUTED,
        )
        self._preview_hint.pack(pady=(0, 8))

        self._gif_label = AnimatedGifLabel(self._preview_frame, width=400, height=200)

        btn_row = ctk.CTkFrame(self._preview_frame, fg_color="transparent")
        btn_row.pack(pady=(4, 12))

        self._save_btn = ctk.CTkButton(
            btn_row, text="💾  Speichern", width=120, height=32, corner_radius=4,
            font=("Segoe UI", 12, "bold"), fg_color=GREEN, text_color="#1e1e2e",
            command=self._on_save,
        )
        self._save_btn.pack(side="left", padx=6)

        self._discard_btn = ctk.CTkButton(
            btn_row, text="✕  Verwerfen", width=120, height=32, corner_radius=4,
            font=("Segoe UI", 12), fg_color=RED, text_color="#1e1e2e",
            command=self._on_discard,
        )
        self._discard_btn.pack(side="left", padx=6)

        self._save_btn.pack_forget()
        self._discard_btn.pack_forget()
        btn_row.pack_forget()
        self._btn_row = btn_row

    # ---------------------------------------------------------------- file handling

    def _browse(self):
        if self._converting:
            return
        path = filedialog.askopenfilename(
            title="Video auswählen",
            filetypes=[("Videodateien", "*.mp4 *.mov *.avi *.mkv *.webm *.m4v *.flv *.wmv"),
                       ("Alle Dateien", "*.*")],
        )
        if path:
            self._load_file(path)

    def _on_drop(self, event):
        if self._converting:
            return
        path = event.data.strip().strip("{}")
        ext = os.path.splitext(path)[1].lower()
        if ext not in VIDEO_EXTS:
            messagebox.showerror("Fehler", f"Dateiformat nicht unterstützt: {ext}")
            return
        self._load_file(path)

    def _load_file(self, path):
        try:
            info = converter.probe(path)
        except RuntimeError as e:
            messagebox.showerror("Fehler", str(e))
            return

        self._video_path = path
        self._orig_w = info["width"]
        self._orig_h = info["height"]

        self._lbl_filename.configure(text=os.path.basename(path))
        size_mb = os.path.getsize(path) / 1_048_576
        dur = info["duration"]
        m, s = int(dur // 60), int(dur % 60)
        self._lbl_meta.configure(
            text=f"{info['width']}×{info['height']}  ·  {m:02d}:{s:02d}  ·  {size_mb:.1f} MB"
        )
        self._info_frame.pack(fill="x", pady=(0, 12), before=self._info_frame.master.winfo_children()[2])

        # Set default width = min(orig_w, 640), compute height proportionally
        default_w = min(info["width"], 640)
        default_h = round(default_w * info["height"] / info["width"])
        self._updating_size = True
        self._w_var.set(str(default_w))
        self._h_var.set(str(default_h))
        self._updating_size = False

        self._convert_btn.configure(state="normal")
        self._clear_preview()

    def _clear_file(self):
        if self._converting:
            return
        self._video_path = None
        self._info_frame.pack_forget()
        self._convert_btn.configure(state="disabled")
        self._clear_preview()

    # ---------------------------------------------------------------- conversion

    def _on_convert(self):
        if not self._video_path:
            return
        try:
            w = int(self._w_var.get())
            h = int(self._h_var.get())
        except ValueError:
            messagebox.showerror("Fehler", "Ungültige Größenangabe.")
            return
        if w < 2 or h < 2:
            messagebox.showerror("Fehler", "Mindestgröße ist 2×2 px.")
            return

        fps = int(self._fps_var.get())
        colors = QUALITY_MAP[self._quality_var.get()]
        loop_flag = LOOP_MAP[self._loop_var.get()]
        strip_meta = self._meta_var.get()

        # determine output path
        outdir = self._outdir or os.path.dirname(self._video_path)
        base = os.path.splitext(os.path.basename(self._video_path))[0]
        out_path = os.path.join(outdir, f"{base}.gif")

        # temp file for preview
        fd, self._tmp_gif = tempfile.mkstemp(suffix=".gif")
        os.close(fd)

        self._set_converting(True)
        self._status_lbl.configure(text="")
        self._progress.set(0)

        self._stop_event = converter.convert_threaded(
            input_path=self._video_path,
            output_path=self._tmp_gif,
            fps=fps,
            colors=colors,
            loop_flag=loop_flag,
            width=w,
            height=h,
            strip_metadata=strip_meta,
            progress_cb=self._on_progress,
            done_cb=lambda p, e: self.after(0, self._on_done, p, e, out_path),
        )

    def _on_cancel(self):
        if self._stop_event:
            self._stop_event.set()

    def _on_progress(self, value):
        self.after(0, self._progress.set, min(value, 1.0))

    def _on_done(self, tmp_path, error, out_path):
        self._set_converting(False)
        if error:
            self._status_lbl.configure(text=f"Fehler: {error[:120]}")
            self._progress.set(0)
            self._cleanup_tmp()
            return

        self._out_path = out_path
        self._progress.set(1.0)
        self._show_preview(tmp_path)

    def _set_converting(self, active):
        self._converting = active
        state = "disabled" if active else ("normal" if self._video_path else "disabled")
        self._convert_btn.configure(state=state)
        if active:
            self._cancel_btn.pack(fill="x", pady=(0, 4),
                                   before=self._status_lbl)
            self._convert_btn.configure(text="⏳  Konvertiere…")
        else:
            self._cancel_btn.pack_forget()
            self._convert_btn.configure(text="▶  In GIF umwandeln")

    # ---------------------------------------------------------------- preview

    def _show_preview(self, gif_path):
        self._preview_placeholder.pack_forget()
        self._preview_hint.pack_forget()
        self._gif_label.pack(pady=8)
        self._gif_label.load(gif_path)
        self._btn_row.pack(pady=(4, 12))
        self._save_btn.pack(side="left", padx=6)
        self._discard_btn.pack(side="left", padx=6)

    def _clear_preview(self):
        self._gif_label.stop()
        self._gif_label.pack_forget()
        self._btn_row.pack_forget()
        self._save_btn.pack_forget()
        self._discard_btn.pack_forget()
        self._preview_placeholder.pack(pady=4)
        self._preview_hint.pack(pady=(0, 8))
        self._cleanup_tmp()

    def _on_save(self):
        if not self._tmp_gif or not os.path.exists(self._tmp_gif):
            return
        try:
            shutil.copy2(self._tmp_gif, self._out_path)
        except OSError as e:
            messagebox.showerror("Fehler", f"Speichern fehlgeschlagen:\n{e}")
            return
        self._clear_preview()
        self._progress.set(0)
        messagebox.showinfo("Gespeichert", f"GIF gespeichert:\n{self._out_path}")

    def _on_discard(self):
        self._clear_preview()
        self._progress.set(0)

    def _cleanup_tmp(self):
        if self._tmp_gif:
            try:
                os.unlink(self._tmp_gif)
            except OSError:
                pass
            self._tmp_gif = None
