#!/usr/bin/env python3
import tkinter as tk
from tkinter import messagebox, scrolledtext
import subprocess
import threading
import os
import re

PROJECT_DIR = os.path.expanduser("~/discord-claimer")
VENV_PYTHON = os.path.join(PROJECT_DIR, "venv", "bin", "python")
CLAIMER_SCRIPT = os.path.join(PROJECT_DIR, "claimer.py")
ENV_FILE = os.path.join(PROJECT_DIR, ".env")


class ClaimerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Discord Claimer")
        self.root.geometry("980x820")
        self.root.minsize(760, 600)
        self.root.resizable(True, True)

        self.process = None
        self.running = False
        self.channel_ignore_vars = {}

        # Root grid: content expands, logs get most space
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(5, weight=1)

        # --- Credentials ---
        cred = tk.LabelFrame(root, text="Credentials", padx=8, pady=6)
        cred.grid(row=0, column=0, sticky="ew", padx=10, pady=(8, 4))
        cred.columnconfigure(1, weight=1)

        tk.Label(cred, text="DISCORD_TOKEN:").grid(row=0, column=0, sticky="w", padx=4, pady=3)
        self.token_entry = tk.Entry(cred, show="*")
        self.token_entry.grid(row=0, column=1, sticky="ew", padx=4, pady=3)
        self.show_token_var = tk.BooleanVar(value=False)
        tk.Checkbutton(cred, text="Show", variable=self.show_token_var,
                       command=self.toggle_token_visibility).grid(row=0, column=2, padx=4, pady=3)

        tk.Label(cred, text="GUILD_ID:").grid(row=1, column=0, sticky="w", padx=4, pady=3)
        self.guild_entry = tk.Entry(cred)
        self.guild_entry.grid(row=1, column=1, columnspan=2, sticky="ew", padx=4, pady=3)

        tk.Label(cred, text="CHANNEL_IDS:").grid(row=2, column=0, sticky="w", padx=4, pady=3)
        self.channel_entry = tk.Entry(cred)
        self.channel_entry.insert(0, "1561135234127237231,1561134365973418065")
        self.channel_entry.grid(row=2, column=1, sticky="ew", padx=4, pady=3)
        tk.Button(cred, text="Refresh channels", command=self.rebuild_channel_controls).grid(
            row=2, column=2, padx=4, pady=3)
        tk.Label(cred, text="Comma-separated channel IDs. Click Refresh after editing.",
                 fg="#666", font=("Arial", 8)).grid(row=3, column=0, columnspan=3, sticky="w", padx=4)

        # --- Settings ---
        settings = tk.LabelFrame(root, text="Claim settings", padx=8, pady=6)
        settings.grid(row=1, column=0, sticky="ew", padx=10, pady=4)
        for c in (1, 3):
            settings.columnconfigure(c, weight=1)

        tk.Label(settings, text="MIN_PAYOUT ($):").grid(row=0, column=0, sticky="w", padx=4, pady=2)
        self.min_payout_entry = tk.Entry(settings, width=10)
        self.min_payout_entry.insert(0, "3.0")
        self.min_payout_entry.grid(row=0, column=1, sticky="w", padx=4, pady=2)

        tk.Label(settings, text="MAX_PAYOUT ($):").grid(row=0, column=2, sticky="w", padx=4, pady=2)
        self.max_payout_entry = tk.Entry(settings, width=10)
        self.max_payout_entry.insert(0, "999999.0")
        self.max_payout_entry.grid(row=0, column=3, sticky="w", padx=4, pady=2)

        tk.Label(settings, text="CLICK_DELAY_MIN (s):").grid(row=1, column=0, sticky="w", padx=4, pady=2)
        self.delay_min_entry = tk.Entry(settings, width=10)
        self.delay_min_entry.insert(0, "2.0")
        self.delay_min_entry.grid(row=1, column=1, sticky="w", padx=4, pady=2)

        tk.Label(settings, text="CLICK_DELAY_MAX (s):").grid(row=1, column=2, sticky="w", padx=4, pady=2)
        self.delay_max_entry = tk.Entry(settings, width=10)
        self.delay_max_entry.insert(0, "5.0")
        self.delay_max_entry.grid(row=1, column=3, sticky="w", padx=4, pady=2)

        tk.Label(settings, text="CODE_DELAY_MIN (s):").grid(row=2, column=0, sticky="w", padx=4, pady=2)
        self.code_delay_min_entry = tk.Entry(settings, width=10)
        self.code_delay_min_entry.insert(0, "1.0")
        self.code_delay_min_entry.grid(row=2, column=1, sticky="w", padx=4, pady=2)

        tk.Label(settings, text="CODE_DELAY_MAX (s):").grid(row=2, column=2, sticky="w", padx=4, pady=2)
        self.code_delay_max_entry = tk.Entry(settings, width=10)
        self.code_delay_max_entry.insert(0, "3.0")
        self.code_delay_max_entry.grid(row=2, column=3, sticky="w", padx=4, pady=2)

        opts = tk.Frame(settings)
        opts.grid(row=3, column=0, columnspan=4, sticky="w", pady=(4, 0))
        self.auto_code_var = tk.BooleanVar(value=True)
        tk.Checkbutton(opts, text="AUTO_CODE (auto-enter verification code)",
                       variable=self.auto_code_var).pack(side=tk.LEFT, padx=4)
        self.clipboard_code_var = tk.BooleanVar(value=True)
        tk.Checkbutton(opts, text="CLIPBOARD_CODES (copy 2-digit codes)",
                       variable=self.clipboard_code_var).pack(side=tk.LEFT, padx=12)

        # --- Force claim items ---
        items_frame = tk.LabelFrame(root, text="Force-claim items (bypass MIN_PAYOUT when all items match)", padx=8, pady=6)
        items_frame.grid(row=2, column=0, sticky="ew", padx=10, pady=4)
        items_frame.columnconfigure(0, weight=1)
        tk.Label(items_frame, text="One per line: ItemName or ItemName:qty (no qty = unlimited). Exact name match.",
                 fg="#555", font=("Arial", 9)).grid(row=0, column=0, sticky="w", padx=2, pady=(0, 4))
        self.force_items_text = tk.Text(items_frame, height=4, width=80, font=("Monaco", 10), wrap=tk.NONE)
        self.force_items_text.grid(row=1, column=0, sticky="ew", padx=2)
        fi_scroll = tk.Scrollbar(items_frame, orient="vertical", command=self.force_items_text.yview)
        fi_scroll.grid(row=1, column=1, sticky="ns")
        self.force_items_text.configure(yscrollcommand=fi_scroll.set)
        self.force_items_text.insert("1.0", "Mystery 1B/s+ Brainrot")

        # --- Channels ---
        self.channels_frame = tk.LabelFrame(root, text="Per-channel: ignore unless all items are on force-claim list", padx=8, pady=6)
        self.channels_frame.grid(row=3, column=0, sticky="ew", padx=10, pady=4)
        self.channels_inner = tk.Frame(self.channels_frame)
        self.channels_inner.grid(row=0, column=0, sticky="ew")
        self.channels_frame.columnconfigure(0, weight=1)

        # --- Controls ---
        ctrl = tk.Frame(root)
        ctrl.grid(row=4, column=0, sticky="ew", padx=10, pady=6)
        ctrl.columnconfigure(2, weight=1)

        self.start_btn = tk.Button(ctrl, text="START", width=14, bg="#4CAF50", fg="white",
                                   command=self.start_bot, font=("Arial", 10, "bold"))
        self.start_btn.grid(row=0, column=0, padx=6)

        self.stop_btn = tk.Button(ctrl, text="STOP", width=14, bg="#f44336", fg="white",
                                  command=self.stop_bot, state=tk.DISABLED, font=("Arial", 10, "bold"))
        self.stop_btn.grid(row=0, column=1, padx=6)

        self.status_var = tk.StringVar(value="Status: Stopped")
        self.status_label = tk.Label(ctrl, textvariable=self.status_var, fg="#666", font=("Arial", 10, "bold"))
        self.status_label.grid(row=0, column=2, sticky="w", padx=12)

        self.save_feedback_var = tk.StringVar(value="")
        tk.Label(ctrl, textvariable=self.save_feedback_var, fg="#2e7d32", font=("Arial", 9)).grid(
            row=0, column=3, sticky="e", padx=6)

        # --- Logs ---
        log_frame = tk.LabelFrame(root, text="Live logs", padx=6, pady=4)
        log_frame.grid(row=5, column=0, sticky="nsew", padx=10, pady=(4, 8))
        log_frame.rowconfigure(0, weight=1)
        log_frame.columnconfigure(0, weight=1)

        self.log_text = tk.Text(log_frame, state=tk.DISABLED, font=("Monaco", 10), wrap=tk.NONE)
        self.log_text.grid(row=0, column=0, sticky="nsew")
        yscroll = tk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll = tk.Scrollbar(log_frame, orient="horizontal", command=self.log_text.xview)
        xscroll.grid(row=1, column=0, sticky="ew")
        self.log_text.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)

        log_btns = tk.Frame(log_frame)
        log_btns.grid(row=2, column=0, columnspan=2, sticky="e", pady=(4, 0))
        tk.Button(log_btns, text="Clear logs", command=self.clear_logs).pack(side=tk.RIGHT)

        self.load_env()
        self.rebuild_channel_controls()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    # --- UI helpers ---
    def toggle_token_visibility(self):
        self.token_entry.config(show="" if self.show_token_var.get() else "*")

    def parse_channel_ids(self):
        ids = []
        for x in self.channel_entry.get().split(","):
            x = x.strip()
            if not x:
                continue
            try:
                ids.append(int(x))
            except ValueError:
                pass
        return ids

    def rebuild_channel_controls(self):
        for w in self.channels_inner.winfo_children():
            w.destroy()
        old_vars = self.channel_ignore_vars
        self.channel_ignore_vars = {}
        ids = self.parse_channel_ids()
        if not ids:
            tk.Label(self.channels_inner, text="No valid channel IDs. Enter IDs above and click Refresh.",
                     fg="#666").grid(row=0, column=0, sticky="w", padx=4, pady=2)
            return
        for i, cid in enumerate(ids):
            var = old_vars.get(str(cid), tk.BooleanVar(value=False))
            self.channel_ignore_vars[str(cid)] = var
            label = f"Ignore items in ch ...{str(cid)[-6:]} unless all on force-claim list"
            tk.Checkbutton(self.channels_inner, text=label, variable=var).grid(
                row=i, column=0, sticky="w", padx=4, pady=1)
        self.save_feedback_var.set("")

    def get_force_items_string(self):
        # Convert multiline text to comma-separated string for claimer/.env compatibility
        lines = self.force_items_text.get("1.0", tk.END).strip().splitlines()
        items = [ln.strip() for ln in lines if ln.strip()]
        return ", ".join(items)

    def set_force_items_from_string(self, s):
        self.force_items_text.delete("1.0", tk.END)
        if not s:
            return
        parts = [p.strip() for p in s.split(",") if p.strip()]
        self.force_items_text.insert("1.0", "\n".join(parts))

    # --- Persistence ---
    def load_env(self):
        if not os.path.exists(ENV_FILE):
            self.rebuild_channel_controls()
            return
        with open(ENV_FILE) as f:
            for line in f:
                if "=" not in line:
                    continue
                k, v = line.rstrip("\n").split("=", 1)
                if k == "DISCORD_TOKEN":
                    self.token_entry.delete(0, tk.END)
                    self.token_entry.insert(0, v)
                elif k == "GUILD_ID":
                    self.guild_entry.delete(0, tk.END)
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
                    self.set_force_items_from_string(v)
                elif k.startswith("IGNORE_UNLESS_INCLUDED_"):
                    cid = k.replace("IGNORE_UNLESS_INCLUDED_", "")
                    self.channel_ignore_vars[cid] = tk.BooleanVar(value=v.lower() == "true")
        self.rebuild_channel_controls()
        # re-apply loaded ignore states after rebuild
        if os.path.exists(ENV_FILE):
            with open(ENV_FILE) as f:
                for line in f:
                    if "=" not in line:
                        continue
                    k, v = line.rstrip("\n").split("=", 1)
                    if k.startswith("IGNORE_UNLESS_INCLUDED_"):
                        cid = k.replace("IGNORE_UNLESS_INCLUDED_", "")
                        if cid in self.channel_ignore_vars:
                            self.channel_ignore_vars[cid].set(v.lower() == "true")

    def save_env(self):
        self.rebuild_channel_controls()
        with open(ENV_FILE, "w") as f:
            f.write(f"DISCORD_TOKEN={self.token_entry.get().strip()}\n")
            f.write(f"GUILD_ID={self.guild_entry.get().strip()}\n")
            f.write(f"CHANNEL_IDS={self.channel_entry.get().strip()}\n")
            f.write(f"MIN_PAYOUT={self.min_payout_entry.get().strip()}\n")
            f.write(f"MAX_PAYOUT={self.max_payout_entry.get().strip()}\n")
            f.write(f"CLICK_DELAY_MIN={self.delay_min_entry.get().strip()}\n")
            f.write(f"CLICK_DELAY_MAX={self.delay_max_entry.get().strip()}\n")
            f.write(f"CODE_DELAY_MIN={self.code_delay_min_entry.get().strip()}\n")
            f.write(f"CODE_DELAY_MAX={self.code_delay_max_entry.get().strip()}\n")
            f.write(f"AUTO_CODE={self.auto_code_var.get()}\n")
            f.write(f"CLIPBOARD_CODES={self.clipboard_code_var.get()}\n")
            f.write(f"FORCE_CLAIM_ITEMS={self.get_force_items_string()}\n")
            for cid, var in self.channel_ignore_vars.items():
                f.write(f"IGNORE_UNLESS_INCLUDED_{cid}={var.get()}\n")
        self.save_feedback_var.set("Settings saved")
        self.root.after(2500, lambda: self.save_feedback_var.set(""))

    # --- Validation ---
    def validate_inputs(self):
        errors = []
        if not self.token_entry.get().strip():
            errors.append("DISCORD_TOKEN is required.")
        if not self.guild_entry.get().strip():
            errors.append("GUILD_ID is required.")
        else:
            try:
                int(self.guild_entry.get().strip())
            except ValueError:
                errors.append("GUILD_ID must be a number.")
        ch_ids = self.parse_channel_ids()
        if not ch_ids:
            errors.append("At least one valid CHANNEL_ID is required.")
        for label, widget in [
            ("MIN_PAYOUT", self.min_payout_entry),
            ("MAX_PAYOUT", self.max_payout_entry),
            ("CLICK_DELAY_MIN", self.delay_min_entry),
            ("CLICK_DELAY_MAX", self.delay_max_entry),
            ("CODE_DELAY_MIN", self.code_delay_min_entry),
            ("CODE_DELAY_MAX", self.code_delay_max_entry),
        ]:
            try:
                float(widget.get().strip())
            except Exception:
                errors.append(f"{label} must be a number.")
        return errors

    # --- Logging ---
    def log(self, msg):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, msg + "\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def clear_logs(self):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.config(state=tk.DISABLED)

    # --- Bot control ---
    def run_bot(self):
        env = os.environ.copy()
        env["DISCORD_TOKEN"] = self.token_entry.get().strip()
        env["GUILD_ID"] = self.guild_entry.get().strip()
        env["CHANNEL_IDS"] = self.channel_entry.get().strip()
        env["MIN_PAYOUT"] = self.min_payout_entry.get().strip()
        env["MAX_PAYOUT"] = self.max_payout_entry.get().strip()
        env["CLICK_DELAY_MIN"] = self.delay_min_entry.get().strip()
        env["CLICK_DELAY_MAX"] = self.delay_max_entry.get().strip()
        env["CODE_DELAY_MIN"] = self.code_delay_min_entry.get().strip()
        env["CODE_DELAY_MAX"] = self.code_delay_max_entry.get().strip()
        env["AUTO_CODE"] = str(self.auto_code_var.get())
        env["CLIPBOARD_CODES"] = str(self.clipboard_code_var.get())
        env["FORCE_CLAIM_ITEMS"] = self.get_force_items_string()
        for cid, var in self.channel_ignore_vars.items():
            env[f"IGNORE_UNLESS_INCLUDED_{cid}"] = str(var.get())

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
        errors = self.validate_inputs()
        if errors:
            messagebox.showerror("Invalid settings", "\n".join(errors))
            return

        self.save_env()
        self.running = True
        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.status_var.set("Status: Running")
        self.status_label.config(fg="#2e7d32")
        self.log("=" * 60)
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
        self.status_label.config(fg="#666")
        self.log("Bot stopped.")
        self.log("=" * 60)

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
