"""Simple graphical interface for the Dokkan bot (Tkinter, no extra dependency).

Run with:  python gui.py
"""
import queue
import threading
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

import main as bot

DIFFICULTIES = {
    'EZA': 0,
    'Hard': 1,
    'Z-Hard': 2,
    'Super': 3,
    'Super 2': 4,
    'Super 3': 5,
}
DEFAULT_DIFFICULTY = 'Super'
DEFAULT_THRESHOLD = 0.81
UNLIMITED = 9999999
POLL_MS = 100


class BotApp:
    def __init__(self, root):
        self.root = root
        self.messages = queue.Queue()
        # Device lists found by the background thread, shown by poll()
        self.device_results = queue.Queue()
        self.stop_event = threading.Event()
        self.worker = None

        root.title('Dokkan Bot')
        root.minsize(460, 420)
        root.protocol('WM_DELETE_WINDOW', self.on_close)

        # Bot messages go to the window instead of the terminal
        bot.log = self.messages.put
        bot.live_terminal = False

        self.build_widgets()
        self.refresh_devices()
        self.root.after(POLL_MS, self.poll)

    def build_widgets(self):
        settings = ttk.LabelFrame(self.root, text='Settings', padding=10)
        settings.pack(fill='x', padx=10, pady=(10, 5))
        settings.columnconfigure(1, weight=1)

        # Device
        ttk.Label(settings, text='Device:').grid(row=0, column=0, sticky='w', pady=3)
        self.device_var = tk.StringVar()
        self.device_box = ttk.Combobox(settings, textvariable=self.device_var, state='readonly')
        self.device_box.grid(row=0, column=1, sticky='ew', padx=5)
        self.refresh_button = ttk.Button(settings, text='Refresh', command=self.refresh_devices)
        self.refresh_button.grid(row=0, column=2)

        # Difficulty
        ttk.Label(settings, text='Difficulty:').grid(row=1, column=0, sticky='w', pady=3)
        self.difficulty_var = tk.StringVar(value=DEFAULT_DIFFICULTY)
        ttk.Combobox(
            settings, textvariable=self.difficulty_var, values=list(DIFFICULTIES), state='readonly'
        ).grid(row=1, column=1, sticky='ew', padx=5)

        # Number of clears
        ttk.Label(settings, text='Clears:').grid(row=2, column=0, sticky='w', pady=3)
        clears = ttk.Frame(settings)
        clears.grid(row=2, column=1, columnspan=2, sticky='w', padx=5)
        self.clears_var = tk.IntVar(value=10)
        self.clears_spin = ttk.Spinbox(clears, from_=1, to=10000, textvariable=self.clears_var, width=8)
        self.clears_spin.pack(side='left')
        self.unlimited_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            clears, text='Unlimited', variable=self.unlimited_var, command=self.toggle_unlimited
        ).pack(side='left', padx=10)

        # Detection threshold
        ttk.Label(settings, text='Detection:').grid(row=3, column=0, sticky='w', pady=3)
        self.threshold_var = tk.DoubleVar(value=DEFAULT_THRESHOLD)
        ttk.Scale(
            settings, from_=0.5, to=1.0, variable=self.threshold_var,
            command=lambda _: self.threshold_label.config(text=f'{self.threshold_var.get():.2f}')
        ).grid(row=3, column=1, sticky='ew', padx=5)
        self.threshold_label = ttk.Label(settings, text=f'{DEFAULT_THRESHOLD:.2f}', width=5)
        self.threshold_label.grid(row=3, column=2)
        ttk.Label(
            settings, foreground='gray',
            text='Higher = stricter. Lower it if nothing is detected, raise it if it taps the wrong things.'
        ).grid(row=4, column=0, columnspan=3, sticky='w')

        # Start / Stop
        controls = ttk.Frame(self.root, padding=(10, 5))
        controls.pack(fill='x')
        self.start_button = ttk.Button(controls, text='Start', command=self.start)
        self.start_button.pack(side='left')
        self.stop_button = ttk.Button(controls, text='Stop', command=self.stop, state='disabled')
        self.stop_button.pack(side='left', padx=5)
        self.status_label = ttk.Label(controls, text='Stopped')
        self.status_label.pack(side='right')

        # Log
        self.log_box = ScrolledText(self.root, height=12, state='disabled', wrap='word')
        self.log_box.pack(fill='both', expand=True, padx=10, pady=(5, 10))

    def write_log(self, message):
        self.log_box.config(state='normal')
        self.log_box.insert('end', message.rstrip() + '\n')
        self.log_box.see('end')
        self.log_box.config(state='disabled')

    def toggle_unlimited(self):
        self.clears_spin.config(state='disabled' if self.unlimited_var.get() else 'normal')

    def refresh_devices(self):
        # Listing devices may start the adb server, so do it off the UI thread
        self.refresh_button.config(state='disabled')
        self.device_box.set('Searching...')

        def task():
            try:
                devices = bot.list_devices()
            except Exception as e:
                devices = []
                self.messages.put(f'Could not list devices: {e}')
            # Tkinter must only be touched from the main thread
            self.device_results.put(devices)

        threading.Thread(target=task, daemon=True).start()

    def show_devices(self, devices):
        self.refresh_button.config(state='normal')
        self.device_box.config(values=devices)
        if devices:
            self.device_box.set(devices[0])
        else:
            self.device_box.set('')
            self.write_log('No device found. Start your emulator (or plug your phone with USB debugging), '
                           'then click Refresh.')

    def start(self):
        serial = self.device_var.get()
        if serial not in self.device_box.cget('values'):
            self.write_log('Select a device first.')
            return
        try:
            clears = UNLIMITED if self.unlimited_var.get() else int(self.clears_var.get())
        except (tk.TclError, ValueError):
            self.write_log('Clears must be a number.')
            return

        self.stop_event.clear()
        self.set_running(True)
        self.write_log(f'Starting on {serial} ({self.difficulty_var.get()})...')
        self.worker = threading.Thread(
            target=self.run_worker,
            args=(DIFFICULTIES[self.difficulty_var.get()], clears, round(self.threshold_var.get(), 2), serial),
            daemon=True,
        )
        self.worker.start()

    def run_worker(self, difficulty, clears, threshold, serial):
        try:
            bot.run_bot(difficulty, clears, threshold, serial=serial, stop_event=self.stop_event)
            self.messages.put('Stopped.' if self.stop_event.is_set() else f'Done: {bot.succ} clears.')
        except Exception as e:
            self.messages.put(f'Error: {e}')

    def stop(self):
        if not self.worker:
            return
        self.stop_event.set()
        self.stop_button.config(state='disabled')
        self.status_label.config(text='Stopping...')

    def set_running(self, running):
        self.start_button.config(state='disabled' if running else 'normal')
        self.stop_button.config(state='normal' if running else 'disabled')

    def poll(self):
        while True:
            try:
                self.write_log(self.messages.get_nowait())
            except queue.Empty:
                break
        while not self.device_results.empty():
            self.show_devices(self.device_results.get_nowait())

        if self.worker and not self.worker.is_alive():
            self.worker = None
            self.set_running(False)
            self.status_label.config(text='Stopped')
        elif self.worker and not self.stop_event.is_set():
            self.status_label.config(text=f'Running - clears: {bot.succ}')

        self.root.after(POLL_MS, self.poll)

    def on_close(self):
        self.stop_event.set()
        self.root.destroy()


if __name__ == '__main__':
    root = tk.Tk()
    BotApp(root)
    root.mainloop()
