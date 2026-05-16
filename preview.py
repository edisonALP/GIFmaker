import tkinter as tk
from PIL import Image, ImageTk
import customtkinter as ctk


class AnimatedGifLabel(ctk.CTkLabel):
    """CTkLabel that plays an animated GIF in a loop."""

    def __init__(self, master, **kwargs):
        super().__init__(master, text="", **kwargs)
        self._frames = []
        self._delays = []
        self._idx = 0
        self._job = None

    def load(self, path):
        self.stop()
        self._frames = []
        self._delays = []
        self._idx = 0
        try:
            img = Image.open(path)
            while True:
                frame = img.copy().convert("RGBA")
                self._frames.append(ImageTk.PhotoImage(frame))
                delay = img.info.get("duration", 100)
                self._delays.append(max(20, delay))
                try:
                    img.seek(img.tell() + 1)
                except EOFError:
                    break
        except Exception:
            return
        if self._frames:
            self._show_frame()

    def stop(self):
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        self._frames = []

    def _show_frame(self):
        if not self._frames:
            return
        frame = self._frames[self._idx]
        self.configure(image=frame, text="")
        self._idx = (self._idx + 1) % len(self._frames)
        self._job = self.after(self._delays[self._idx - 1], self._show_frame)
