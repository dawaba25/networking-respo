# tinkter.py
import tkinter as tk
from tkinter import messagebox
import threading

CELL = 80  # pixels

class GameGUI:
    def __init__(self, client_id, grid_size=5):
        self.client_id = client_id
        self.grid_size = grid_size
        self.acquire_callback = None
        self.buffered_grid = [[0]*grid_size for _ in range(grid_size)]
        self.root = tk.Tk()
        self.root.title(f"Grid Clash - Client {client_id}")
        self.canvas = tk.Canvas(self.root, width=grid_size*CELL, height=grid_size*CELL)
        self.canvas.pack()
        self.rects = {}
        for r in range(grid_size):
            for c in range(grid_size):
                x0, y0 = c*CELL, r*CELL
                x1, y1 = x0+CELL, y0+CELL
                rect = self.canvas.create_rectangle(x0,y0,x1,y1, fill="white", outline="black")
                self.rects[(r,c)] = rect
                # bind with closure
                self.canvas.tag_bind(rect, "<Button-1>", lambda e, rr=r, cc=c: self._on_click(rr,cc))
        # start GUI updater loop
        self._running = False

    def set_acquire_callback(self, cb):
        self.acquire_callback = cb

    def set_buffered_grid(self, buf):
        # called from other thread: copy content under lock
        self.buffered_grid = [row[:] for row in buf]

    def _on_click(self, r, c):
        # immediate visual feedback (optimistic)
        if self.acquire_callback:
            self.acquire_callback(r, c)

    def update_draw(self):
        # draw current buffered_grid to canvas (called in main thread)
        for r in range(self.grid_size):
            for c in range(self.grid_size):
                pid = self.buffered_grid[r][c]
                color = "white" if pid == 0 else ["red","blue","green","orange","purple","cyan"][(pid-1) % 6]
                self.canvas.itemconfig(self.rects[(r,c)], fill=color)

    def show_game_over(self, text):
        # simple popup in main thread
        messagebox.showinfo("GAME OVER", text)

    def _gui_loop(self):
        self._running = True
        def tick():
            self.update_draw()
            if self._running:
                self.root.after(50, tick)  # 20 fps GUI refresh
        tick()
        self.root.mainloop()

    def run(self):
        # run mainloop in main thread
        self._gui_loop()
