#!/usr/bin/env python3
import tkinter as tk
from tkinter import messagebox, scrolledtext
import subprocess
import threading
import os
import sys

PROJECT_DIR = os.path.expanduser("~/discord-claimer")
VENV_PYTHON = os.path.join(PROJECT_DIR, "venv", "bin", "python")
CLAIMER_SCRIPT = os.path.join(PROJECT_DIR, "claimer.py")
ENV_FILE = os.path.join(PROJECT_DIR, ".env")

class ClaimerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Discord Claimer")
        self.root.geometry("820x720")
        self.root.resizable(False, False)

        self.process = None
        self.running = False

        # Config fields — compact
        row = 0
        tk.Label(root, text="DISCORD_TOKEN:").grid(row=row, column=0, sticky="w", padx=8, pady=3)
        self.token_entry = tk.Entry(root, width=70, show="*")
        self.token_entry.grid(row=row, column=1, padx=8, pady=3)

        row += 1
        tk.Label(root, text="GUILD_ID:").grid(row=row, column=0, sticky="w", padx=8, pady=3)
        self.guild_entry = tk.Entry(root, width=70)
        self.guild_entry.grid(row=row, column=1, padx=8, pady=3)

        row += 1
        tk.Label(root, text="CHANNEL_IDS:").grid(row=row, column=0, sticky="w", padx=8, pady=3)
        self.channel_entry = tk.Entry(root, width=70)
        self.channel_entry.insert(0, "1561135234127237231,1561134365973418065")
        self.channel_entry.grid(row=row, column=1, padx=8, pady=3)

        # Settings frame — tight grid
        row += 1
        settings_frame = tk.LabelFrame(root, text="Settings", padx=6, pady=4)
        settings_frame.grid(row=row, column=0, columnspan=2, sticky="ew", padx=8, pady=4)
        settings_frame.columnconfigure(1, weight=1)

        tk.Label(settings_frame, text="MIN_PAYOUT ($):").grid(row=0, column=0, sticky="w", padx=4, pady=2)
        self.min_payout_entry = tk.Entry(settings_frame, width=8)
        self.min_payout_entry.insert(0, "3.0")
        self.min_payout_entry.grid(row=0, column=1, sticky="w", padx=4, pady=2)

        tk.Label(settings_frame, text="MAX_PAYOUT ($):").grid(row=0, column=2, sticky="w", padx=4, pady=2)
        self.max_payout_entry = tk.Entry(settings_frame, width=8)
        self.max_payout_entry.insert(0, "999999.0")
        self.max_payout_entry.grid(row=0, column=3, sticky="w", padx=4, pady=2)

        tk.Label(settings_frame, text="CLICK_DELAY_MIN (s):").grid(row=1, column=0, sticky="w", padx=4, pady=2)
        self.delay_min_entry = tk.Entry(settings_frame, width=8)
        self.delay_min_entry.insert(0, "2.0")
        self.delay_min_entry.grid(row=1, column=1, sticky="w", padx=4, pady=2)

        tk.Label(settings_frame, text="CLICK_DELAY_MAX (s):").grid(row=1, column=2, sticky="w", padx=4, pady=2)
        self.delay_max_entry = tk.Entry(settings_frame, width=8)
        self.delay_max_entry.insert(0, "5.0")
        self.delay_max_entry.grid(row=1, column=3, sticky="w", padx=4, pady=2)

        tk.Label(settings_frame, text="CODE_DELAY_MIN (s):").grid(row=2, column=0, sticky="w", padx=4, pady=2)
        self.code_delay_min_entry = tk.Entry(settings_frame, width=8)
        self.code_delay_min_entry.insert(0, "1.0")
        self.code_delay_min_entry.grid(row=2, column=1, sticky="w", padx=4, pady=2)

        tk.Label(settings_frame, text="CODE_DELAY_MAX (s):").grid(row=2, column=2, sticky="w", padx=4, pady=2)
        self.code_delay_max_entry = tk.Entry(settings_frame, width=8)
        self.code_delay_max_entry.insert(0, "3.0")
        self.code_delay_max_entry.grid(row=2, column=3, sticky="w", padx=4, pady=2)

        self.auto_code_var = tk.BooleanVar(value=True)
        self.auto_code_check = tk.Checkbutton(settings_frame, text="AUTO_CODE (auto-enter code)",
                                              variable=self.auto_code_var)
        self.auto_code_check.grid(row=3, column=0, columnspan=4, sticky="w", padx=4, pady=2)

        self.clipboard_code_var = tk.BooleanVar(value=True)
        self.clipboard_code_check = tk.Checkbutton(settings_frame, text="CLIPBOARD_CODES (auto-copy any 2-digit code)",
                                                   variable=self.clipboard_code_var)
        self.clipboard_code_check.grid(row=4, column=0, columnspan=4, sticky="w", padx=4, pady=2)

        tk.Label(settings_frame, text="FORCE_CLAIM_ITEMS:", fg="#666", font=("Arial", 8)).grid(row=5, column=0, sticky="w", padx=4, pady=1)
        self.force_claim_entry = tk.Entry(settings_frame, width=55)
        self.force_claim_entry.insert(0, "Mystery 1B/s+ Brainrot")
        self.force_claim_entry.grid(row=5, column=1, columnspan=3, sticky="w", padx=4, pady=1)
        tk.Label(settings_frame, text="Name or Name:qty  e.g. Garama and Madundung:2, Emberbow:1", fg="#666", font=("Arial", 8)).grid(row=6, column=0, columnspan=4, sticky="w", padx=4, pady=1)

        self.ignore_unless_1561135234127237231 = tk.BooleanVar(value=False)
        self.ignore_1561135234127237231_check = tk.Checkbutton(settings_frame, text="Ignore items in ch 1561135234127237231 unless on list",
                                                              variable=self.ignore_unless_1561135234127237231)
        self.ignore_1561135234127237231_check.grid(row=7, column=0, columnspan=4, sticky="w", padx=4, pady=2)

        self.ignore_unless_1561134365973418065 = tk.BooleanVar(value=False)
        self.ignore_1561134365973418065_check = tk.Checkbutton(settings_frame, text="Ignore items in ch 1561134365973418065 unless on list",
                                                               variable=self.ignore_unless_1561134365973418065)
        self.ignore_1561134365973418065_check.grid(row=8, column=0, columnspan=4, sticky="w", padx=4, pady=2)

        # Buttons
        row += 1
        btn_frame = tk.Frame(root)
        btn_frame.grid(row=row, column=0, columnspan=2, pady=6)

        self.start_btn = tk.Button(btn_frame, text="START", width=14, bg="#4CAF50", fg="white",
                                   command=self.start_bot, font=("Arial", 10, "bold"))
        self.start_btn.pack(side=tk.LEFT, padx=6)

        self.stop_btn = tk.Button(btn_frame, text="STOP", width=14, bg="#f44336", fg="white",
                                  command=self.stop_bot, state=tk.DISABLED, font=("Arial", 10, "bold"))
        self.stop_btn.pack(side=tk.LEFT, padx=6)

        # Log output
        row += 1
        tk.Label(root, text="Live Logs:").grid(row=row, column=0, sticky="nw", padx=8, pady=3)
        self.log_text = scrolledtext.ScrolledText(root, width=90, height=24, state=tk.DISABLED, font=("Monaco", 10))
        self.log_text.grid(row=row, column=1, padx=8, pady=3)

        # Status
        row += 1
        self.status_var = tk.StringVar(value="Status: Stopped")
        self.status_label = tk.Label(root, textvariable=self.status_var, fg="#666", font=("Arial", 9))
        self.status_label.grid(row=row, column=0, columnspan=2, pady=3)

        self.load_env()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def load_env(self):
        if os.path.exists(ENV_FILE):
            with open(ENV_FILE) as f:
                for line in f:
                    if "=" in line:
                        k, v = line.strip().split("=", 1)
                        if k == "DISCORD_TOKEN":
                            self.token_entry.insert(0, v)
                        elif k == "GUILD_ID":
                            self.guild_entry.insert(0, v)
                        elif k == "CHANNEL_IDS":
                            self.channel_entry.delete(0, tk.END)
                            self.channel_entry.insert(0, v)
                        elif k == "MIN_PAYOUT":
                            self.min_payout_entry.delete(0, tk.END)
                            self.min_payout_entry.insert(0, v)
                        elif k == "MAX_PAYOUT":
                            self.max_payout_entry.delete(0, tk.END)
                            self.max_payout_entry.insert(0, v)
                        elif k == "CLICK_DELAY_MIN":
                            self.delay_min_entry.delete(0, tk.END)
                            self.delay_min_entry.insert(0, v)
                        elif k == "CLICK_DELAY_MAX":
                            self.delay_max_entry.delete(0, tk.END)
                            self.delay_max_entry.insert(0, v)
                        elif k == "CODE_DELAY_MIN":
                            self.code_delay_min_entry.delete(0, tk.END)
                            self.code_delay_min_entry.insert(0, v)
                        elif k == "CODE_DELAY_MAX":
                            self.code_delay_max_entry.delete(0, tk.END)
                            self.code_delay_max_entry.insert(0, v)
                        elif k == "AUTO_CODE":
                            self.auto_code_var.set(v.lower() == "true")
                        elif k == "CLIPBOARD_CODES":
                            self.clipboard_code_var.set(v.lower() == "true")
                        elif k == "FORCE_CLAIM_ITEMS":
                            self.force_claim_entry.delete(0, tk.END)
                            self.force_claim_entry.insert(0, v)
                        elif k == "IGNORE_UNLESS_INCLUDED_1561135234127237231":
                            self.ignore_unless_1561135234127237231.set(v.lower() == "true")
                        elif k == "IGNORE_UNLESS_INCLUDED_1561134365973418065":
                            self.ignore_unless_1561134365973418065.set(v.lower() == "true")

    def save_env(self):
        with open(ENV_FILE, "w") as f:
            f.write(f"DISCORD_TOKEN={self.token_entry.get()}\n")
            f.write(f"GUILD_ID={self.guild_entry.get()}\n")
            f.write(f"CHANNEL_IDS={self.channel_entry.get()}\n")
            f.write(f"MIN_PAYOUT={self.min_payout_entry.get()}\n")
            f.write(f"MAX_PAYOUT={self.max_payout_entry.get()}\n")
            f.write(f"CLICK_DELAY_MIN={self.delay_min_entry.get()}\n")
            f.write(f"CLICK_DELAY_MAX={self.delay_max_entry.get()}\n")
            f.write(f"CODE_DELAY_MIN={self.code_delay_min_entry.get()}\n")
            f.write(f"CODE_DELAY_MAX={self.code_delay_max_entry.get()}\n")
            f.write(f"AUTO_CODE={self.auto_code_var.get()}\n")
            f.write(f"CLIPBOARD_CODES={self.clipboard_code_var.get()}\n")
            f.write(f"FORCE_CLAIM_ITEMS={self.force_claim_entry.get()}\n")
            f.write(f"IGNORE_UNLESS_INCLUDED_1561135234127237231={self.ignore_unless_1561135234127237231.get()}\n")
            f.write(f"IGNORE_UNLESS_INCLUDED_1561134365973418065={self.ignore_unless_1561134365973418065.get()}\n")

    def log(self, msg):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, msg + "\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def run_bot(self):
        env = os.environ.copy()
        env["DISCORD_TOKEN"] = self.token_entry.get()
        env["GUILD_ID"] = self.guild_entry.get()
        env["CHANNEL_IDS"] = self.channel_entry.get()
        env["MIN_PAYOUT"] = self.min_payout_entry.get()
        env["MAX_PAYOUT"] = self.max_payout_entry.get()
        env["CLICK_DELAY_MIN"] = self.delay_min_entry.get()
        env["CLICK_DELAY_MAX"] = self.delay_max_entry.get()
        env["CODE_DELAY_MIN"] = self.code_delay_min_entry.get()
        env["CODE_DELAY_MAX"] = self.code_delay_max_entry.get()
        env["AUTO_CODE"] = str(self.auto_code_var.get())
        env["CLIPBOARD_CODES"] = str(self.clipboard_code_var.get())
        env["FORCE_CLAIM_ITEMS"] = self.force_claim_entry.get()
        env["IGNORE_UNLESS_INCLUDED_1561135234127237231"] = str(self.ignore_unless_1561135234127237231.get())
        env["IGNORE_UNLESS_INCLUDED_1561134365973418065"] = str(self.ignore_unless_1561134365973418065.get())

        self.process = subprocess.Popen(
            [VENV_PYTHON, CLAIMER_SCRIPT],
            cwd=PROJECT_DIR,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )

        for line in self.process.stdout:
            self.root.after(0, lambda l=line.rstrip(): self.log(l))

        self.process.wait()
        self.root.after(0, self.on_bot_stopped)

    def start_bot(self):
        if not self.token_entry.get() or not self.guild_entry.get():
            messagebox.showerror("Error", "Token and Guild ID are required")
            return

        self.save_env()
        self.running = True
        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.status_var.set("Status: Running")
        self.status_label.config(fg="#4CAF50")
        self.log("=" * 50)
        self.log("Starting bot...")

        threading.Thread(target=self.run_bot, daemon=True).start()

    def stop_bot(self):
        if self.process:
            self.process.terminate()
            self.log("Stopping bot...")

    def on_bot_stopped(self):
        self.running = False
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self.status_var.set("Status: Stopped")
        self.status_label.config(fg="#f44336")
        self.log("Bot stopped.")
        self.log("=" * 50)

    def on_close(self):
        if self.running:
            if messagebox.askokcancel("Quit", "Bot is running. Stop and quit?"):
                self.stop_bot()
                self.root.after(1000, self.root.destroy)
        else:
            self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = ClaimerGUI(root)
    root.mainloop()