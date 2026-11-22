#!/usr/bin/env python3
import tkinter as tk
from tkinter import messagebox, scrolledtext, filedialog, simpledialog
import tkinter.ttk as ttk
import subprocess
import threading
import os
import re
import json

PROJECT_DIR = os.path.expanduser("~/discord-claimer")
VENV_PYTHON = os.path.join(PROJECT_DIR, "venv", "bin", "python")
CLAIMER_SCRIPT = os.path.join(PROJECT_DIR, "claimer.py")
ENV_FILE = os.path.join(PROJECT_DIR, ".env")


class ClaimerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Discord Claimer")
        self.root.geometry("1000x850")
        self.root.minsize(800, 650)
        self.root.resizable(True, True)

        self.process = None
        self.running = False
        self.channel_ignore_vars = {}

        # Root grid: content expands, logs get most space
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(6, weight=1)

        # Notebook for tabs
        self.notebook = ttk.Notebook(root)
        self.notebook.grid(row=0, column=0, rowspan=7, sticky="nsew", padx=10, pady=8)

        # --- Tab 1: Main Settings ---
        main_tab = tk.Frame(self.notebook)
        self.notebook.add(main_tab, text="Main Settings")
        self.build_main_tab(main_tab)

        # --- Tab 2: Inventory ---
        inv_tab = tk.Frame(self.notebook)
        self.notebook.add(inv_tab, text="Inventory")
        self.build_inventory_tab(inv_tab)

        # --- Tab 3: Logs ---
        log_tab = tk.Frame(self.notebook)
        self.notebook.add(log_tab, text="Logs")
        self.build_log_tab(log_tab)

        # --- Tab 4: Stats ---
        stats_tab = tk.Frame(self.notebook)
        self.notebook.add(stats_tab, text="Channel Stats")
        self.build_stats_tab(stats_tab)

        self.load_env()
        self.rebuild_channel_controls()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ==================== TAB BUILDERS ====================

    def build_main_tab(self, parent):
        parent.columnconfigure(0, weight=1)

        # Credentials
        cred = tk.LabelFrame(parent, text="Credentials", padx=8, pady=6)
        cred.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 4))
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

        # Settings
        settings = tk.LabelFrame(parent, text="Claim settings", padx=8, pady=6)
        settings.grid(row=1, column=0, sticky="ew", padx=8, pady=4)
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

        # Force claim items (fallback only — used if Inventory tab is empty)
        items_frame = tk.LabelFrame(parent, text="Force-claim items (fallback — only used if Inventory tab empty)", padx=8, pady=6)
        items_frame.grid(row=2, column=0, sticky="ew", padx=8, pady=4)
        items_frame.columnconfigure(0, weight=1)
        tk.Label(items_frame, text="One per line: ItemName or ItemName:qty. Only used as fallback if per-account inventory is empty.",
                 fg="#555", font=("Arial", 9)).grid(row=0, column=0, sticky="w", padx=2, pady=(0, 4))
        self.force_items_text = tk.Text(items_frame, height=3, width=80, font=("Monaco", 10), wrap=tk.NONE)
        self.force_items_text.grid(row=1, column=0, sticky="ew", padx=2)
        fi_scroll = tk.Scrollbar(items_frame, orient="vertical", command=self.force_items_text.yview)
        fi_scroll.grid(row=1, column=1, sticky="ns")
        self.force_items_text.configure(yscrollcommand=fi_scroll.set)
        self.force_items_text.insert("1.0", "Mystery 1B/s+ Brainrot")

        # Per-channel ignore toggles
        self.channels_frame = tk.LabelFrame(parent, text="Per-channel: ignore unless all items are in claimable inventory", padx=8, pady=6)
        self.channels_frame.grid(row=3, column=0, sticky="ew", padx=8, pady=4)
        self.channels_inner = tk.Frame(self.channels_frame)
        self.channels_inner.grid(row=0, column=0, sticky="ew")
        self.channels_frame.columnconfigure(0, weight=1)

        # Controls
        ctrl = tk.Frame(parent)
        ctrl.grid(row=4, column=0, sticky="ew", padx=8, pady=6)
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

    def build_inventory_tab(self, parent):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)

        # Instructions
        instr = tk.LabelFrame(parent, text="Instructions", padx=8, pady=6)
        instr.grid(row=0, column=0, sticky="ew", padx=8, pady=8)
        tk.Label(instr, text="1. Define inventory per Roblox account (matches Chrome profile folder names in ~/roblox-profiles/)\n"
                             "2. Map each force-claim item to the account that holds it\n"
                             "3. Quantities auto-decrement on successful claim\n"
                             "4. Changes saved to .env on START and after each claim",
                 fg="#555", font=("Arial", 9), justify="left").grid(row=0, column=0, sticky="w", padx=4)

        # Two panes: Inventory + Mapping
        panes = tk.Frame(parent)
        panes.grid(row=1, column=0, sticky="nsew", padx=8, pady=4)
        panes.columnconfigure(0, weight=1)
        panes.columnconfigure(1, weight=1)
        panes.rowconfigure(0, weight=1)

        # Left: Per-account inventory
        inv_frame = tk.LabelFrame(panes, text="Per-Account Inventory", padx=6, pady=6)
        inv_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        inv_frame.columnconfigure(0, weight=1)
        inv_frame.rowconfigure(1, weight=1)

        # Account selector
        acc_sel = tk.Frame(inv_frame)
        acc_sel.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        tk.Label(acc_sel, text="Account:").pack(side=tk.LEFT)
        self.inv_account_var = tk.StringVar()
        self.inv_account_combo = ttk.Combobox(acc_sel, textvariable=self.inv_account_var, state="readonly", width=20)
        self.inv_account_combo.pack(side=tk.LEFT, padx=4)
        self.inv_account_combo.bind("<<ComboboxSelected>>", self.on_inventory_account_change)
        tk.Button(acc_sel, text="+ Add Account", command=self.add_inventory_account).pack(side=tk.LEFT, padx=4)
        tk.Button(acc_sel, text="− Remove", command=self.remove_inventory_account).pack(side=tk.LEFT, padx=4)

        # Inventory table for selected account
        inv_table_frame = tk.Frame(inv_frame)
        inv_table_frame.grid(row=1, column=0, sticky="nsew")
        inv_table_frame.columnconfigure(0, weight=1)
        inv_table_frame.rowconfigure(0, weight=1)

        self.inv_tree = ttk.Treeview(inv_table_frame, columns=("item", "qty"), show="headings", height=12)
        self.inv_tree.heading("item", text="Item Name")
        self.inv_tree.heading("qty", text="Qty")
        self.inv_tree.column("item", width=250, anchor="w")
        self.inv_tree.column("qty", width=60, anchor="center")
        self.inv_tree.grid(row=0, column=0, sticky="nsew")

        inv_y_scroll = ttk.Scrollbar(inv_table_frame, orient="vertical", command=self.inv_tree.yview)
        inv_y_scroll.grid(row=0, column=1, sticky="ns")
        self.inv_tree.configure(yscrollcommand=inv_y_scroll.set)

        inv_btns = tk.Frame(inv_frame)
        inv_btns.grid(row=2, column=0, sticky="ew", pady=(4, 0))
        tk.Button(inv_btns, text="+ Add Item", command=self.add_inventory_item).pack(side=tk.LEFT, padx=2)
        tk.Button(inv_btns, text="Edit Qty", command=self.edit_inventory_item).pack(side=tk.LEFT, padx=2)
        tk.Button(inv_btns, text="− Remove Item", command=self.remove_inventory_item).pack(side=tk.LEFT, padx=2)

        # Right: Item → Account mapping
        map_frame = tk.LabelFrame(panes, text="Item → Account Mapping (which account fulfills each item)", padx=6, pady=6)
        map_frame.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        map_frame.columnconfigure(0, weight=1)
        map_frame.rowconfigure(1, weight=1)

        self.map_tree = ttk.Treeview(map_frame, columns=("item", "account"), show="headings", height=12)
        self.map_tree.heading("item", text="Force-Claim Item")
        self.map_tree.heading("account", text="Account")
        self.map_tree.column("item", width=220, anchor="w")
        self.map_tree.column("account", width=120, anchor="center")
        self.map_tree.grid(row=1, column=0, sticky="nsew")

        map_y_scroll = ttk.Scrollbar(map_frame, orient="vertical", command=self.map_tree.yview)
        map_y_scroll.grid(row=1, column=1, sticky="ns")
        self.map_tree.configure(yscrollcommand=map_y_scroll.set)

        map_btns = tk.Frame(map_frame)
        map_btns.grid(row=2, column=0, sticky="ew", pady=(4, 0))
        tk.Button(map_btns, text="+ Add Mapping", command=self.add_item_mapping).pack(side=tk.LEFT, padx=2)
        tk.Button(map_btns, text="Edit", command=self.edit_item_mapping).pack(side=tk.LEFT, padx=2)
        tk.Button(map_btns, text="− Remove", command=self.remove_item_mapping).pack(side=tk.LEFT, padx=2)

        # Save button for inventory tab
        tk.Button(parent, text="Save Inventory & Mapping to .env", command=self.save_inventory_from_gui,
                  bg="#2196F3", fg="white", font=("Arial", 10, "bold")).grid(row=2, column=0, pady=8)

    def build_log_tab(self, parent):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)

        # Filter toolbar
        filter_frame = tk.Frame(parent)
        filter_frame.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 0))
        
        tk.Label(filter_frame, text="Filter:").pack(side=tk.LEFT)
        self.log_filter_var = tk.StringVar(value="All")
        self.log_filter_combo = ttk.Combobox(filter_frame, textvariable=self.log_filter_var,
                                                 values=["All", "Claims", "Errors", "Codes", "Inventory", "Stats"],
                                                 state="readonly", width=14)
        self.log_filter_combo.pack(side=tk.LEFT, padx=4)
        self.log_filter_combo.bind("<<ComboboxSelected>>", self.apply_log_filter)

        tk.Label(filter_frame, text="Search:").pack(side=tk.LEFT, padx=(12, 0))
        self.log_search_var = tk.StringVar()
        self.log_search_entry = tk.Entry(filter_frame, textvariable=self.log_search_var, width=20)
        self.log_search_entry.pack(side=tk.LEFT, padx=4)
        self.log_search_entry.bind("<KeyRelease>", self.apply_log_filter)

        tk.Button(filter_frame, text="Export Logs", command=self.export_logs).pack(side=tk.RIGHT, padx=4)
        tk.Button(filter_frame, text="Clear Logs", command=self.clear_logs).pack(side=tk.RIGHT, padx=4)

        # Log display
        log_frame = tk.LabelFrame(parent, text="Live Logs", padx=6, pady=4)
        log_frame.grid(row=1, column=0, sticky="nsew", padx=8, pady=8)
        log_frame.rowconfigure(0, weight=1)
        log_frame.columnconfigure(0, weight=1)

        self.log_text = tk.Text(log_frame, state=tk.DISABLED, font=("Monaco", 10), wrap=tk.NONE)
        self.log_text.grid(row=0, column=0, sticky="nsew")
        yscroll = tk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll = tk.Scrollbar(log_frame, orient="horizontal", command=self.log_text.xview)
        xscroll.grid(row=1, column=0, sticky="ew")
        self.log_text.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)

        # Store all log lines for filtering
        self.all_log_lines = []

    def build_stats_tab(self, parent):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)

        tk.Label(parent, text="Per-Channel Statistics (resets on bot restart)",
                 fg="#555", font=("Arial", 9)).grid(row=0, column=0, sticky="w", padx=8, pady=(8, 4))

        stats_frame = tk.LabelFrame(parent, text="Channel Stats", padx=6, pady=6)
        stats_frame.grid(row=1, column=0, sticky="nsew", padx=8, pady=4)
        stats_frame.columnconfigure(0, weight=1)
        stats_frame.rowconfigure(0, weight=1)

        self.stats_tree = ttk.Treeview(stats_frame, 
            columns=("channel", "offers", "claimed", "failed", "too_late", "payout", "claim_rate"),
            show="headings", height=10)
        self.stats_tree.heading("channel", text="Channel ID")
        self.stats_tree.heading("offers", text="Offers Seen")
        self.stats_tree.heading("claimed", text="Claimed")
        self.stats_tree.heading("failed", text="Failed")
        self.stats_tree.heading("too_late", text="Too Late")
        self.stats_tree.heading("payout", text="Total Payout ($)")
        self.stats_tree.heading("claim_rate", text="Claim Rate")
        
        self.stats_tree.column("channel", width=150, anchor="center")
        self.stats_tree.column("offers", width=100, anchor="center")
        self.stats_tree.column("claimed", width=80, anchor="center")
        self.stats_tree.column("failed", width=80, anchor="center")
        self.stats_tree.column("too_late", width=80, anchor="center")
        self.stats_tree.column("payout", width=120, anchor="center")
        self.stats_tree.column("claim_rate", width=100, anchor="center")
        self.stats_tree.grid(row=0, column=0, sticky="nsew")

        stats_y_scroll = ttk.Scrollbar(stats_frame, orient="vertical", command=self.stats_tree.yview)
        stats_y_scroll.grid(row=0, column=1, sticky="ns")
        self.stats_tree.configure(yscrollcommand=stats_y_scroll.set)

        tk.Button(parent, text="Refresh Stats", command=self.refresh_stats_display).grid(row=2, column=0, pady=8)

    # ==================== UI HELPERS ====================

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
        lines = self.force_items_text.get("1.0", tk.END).strip().splitlines()
        items = [ln.strip() for ln in lines if ln.strip()]
        return ", ".join(items)

    def set_force_items_from_string(self, s):
        self.force_items_text.delete("1.0", tk.END)
        if not s:
            return
        parts = [p.strip() for p in s.split(",") if p.strip()]
        self.force_items_text.insert("1.0", "\n".join(parts))

    # ==================== INVENTORY TAB LOGIC ====================

    def load_inventory_data(self):
        """Load ACCOUNT_INVENTORY and ITEM_ACCOUNT_MAP from .env into GUI."""
        # Load from claimer module's parsed env (we'll re-parse here)
        self.gui_inventory = {}
        self.gui_item_account_map = {}
        
        if os.path.exists(ENV_FILE):
            with open(ENV_FILE) as f:
                for line in f:
                    if "=" not in line:
                        continue
                    k, v = line.rstrip("\n").split("=", 1)
                    if k == "ACCOUNT_INVENTORY":
                        try:
                            self.gui_inventory = json.loads(v)
                        except json.JSONDecodeError:
                            self.gui_inventory = {}
                    elif k == "ITEM_ACCOUNT_MAP":
                        try:
                            self.gui_item_account_map = json.loads(v)
                        except json.JSONDecodeError:
                            self.gui_item_account_map = {}
        
        # Populate account combo
        accounts = list(self.gui_inventory.keys())
        self.inv_account_combo["values"] = accounts
        if accounts:
            self.inv_account_var.set(accounts[0])
            self.on_inventory_account_change()
        
        # Populate mapping tree
        self.refresh_mapping_tree()

    def on_inventory_account_change(self, event=None):
        """Refresh inventory tree for selected account."""
        account = self.inv_account_var.get()
        self.inv_tree.delete(*self.inv_tree.get_children())
        if account in self.gui_inventory:
            for item, qty in sorted(self.gui_inventory[account].items()):
                self.inv_tree.insert("", "end", values=(item, qty))

    def refresh_mapping_tree(self):
        self.map_tree.delete(*self.map_tree.get_children())
        for item, account_list in sorted(self.gui_item_account_map.items()):
            if isinstance(account_list, list):
                account_str = " → ".join(account_list)
            else:
                account_str = str(account_list)
            self.map_tree.insert("", "end", values=(item, account_str))

    def add_inventory_account(self):
        name = tk.simpledialog.askstring("Add Account", "Account name (folder name in ~/roblox-profiles/):")
        if name and name not in self.gui_inventory:
            self.gui_inventory[name] = {}
            self.inv_account_combo["values"] = list(self.gui_inventory.keys())
            self.inv_account_var.set(name)
            self.on_inventory_account_change()

    def remove_inventory_account(self):
        account = self.inv_account_var.get()
        if not account:
            return
        if messagebox.askyesno("Remove Account", f"Remove account '{account}' and all its items?"):
            del self.gui_inventory[account]
            # Also remove from mapping
            self.gui_item_account_map = {k: v for k, v in self.gui_item_account_map.items() if v != account}
            self.inv_account_combo["values"] = list(self.gui_inventory.keys())
            if self.gui_inventory:
                self.inv_account_var.set(list(self.gui_inventory.keys())[0])
            else:
                self.inv_account_var.set("")
            self.on_inventory_account_change()
            self.refresh_mapping_tree()

    def add_inventory_item(self):
        account = self.inv_account_var.get()
        if not account:
            messagebox.showerror("Error", "Select an account first")
            return
        item = tk.simpledialog.askstring("Add Item", "Item name (exact match, case-insensitive):")
        if not item:
            return
        qty_str = tk.simpledialog.askstring("Add Item", f"Quantity for '{item}':")
        try:
            qty = int(qty_str) if qty_str else 0
        except (ValueError, TypeError):
            qty = 0
        item_lower = item.lower()
        self.gui_inventory[account][item_lower] = qty
        self.on_inventory_account_change()

    def edit_inventory_item(self):
        account = self.inv_account_var.get()
        selection = self.inv_tree.selection()
        if not selection:
            return
        item = self.inv_tree.item(selection[0])["values"][0]
        current_qty = self.inv_tree.item(selection[0])["values"][1]
        qty_str = tk.simpledialog.askstring("Edit Quantity", f"New quantity for '{item}':", initialvalue=str(current_qty))
        try:
            qty = int(qty_str) if qty_str else 0
        except (ValueError, TypeError):
            qty = 0
        self.gui_inventory[account][item.lower()] = qty
        self.on_inventory_account_change()

    def remove_inventory_item(self):
        account = self.inv_account_var.get()
        selection = self.inv_tree.selection()
        if not selection:
            return
        item = self.inv_tree.item(selection[0])["values"][0]
        if messagebox.askyesno("Remove Item", f"Remove '{item}' from {account}?"):
            del self.gui_inventory[account][item.lower()]
            self.on_inventory_account_change()

    def add_item_mapping(self):
        # Get items from inventory (all items across all accounts with qty > 0)
        inventory_items = set()
        for acc, items in self.gui_inventory.items():
            for item, qty in items.items():
                if qty > 0:
                    inventory_items.add(item)
        force_items = sorted(inventory_items)
        accounts = list(self.gui_inventory.keys())
        
        if not force_items or not accounts:
            messagebox.showerror("Error", "Need force-claim items and at least one account")
            return
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Add Item → Account Mapping (select multiple for split fulfillment)")
        dialog.geometry("400x350")
        dialog.transient(self.root)
        dialog.grab_set()
        
        tk.Label(dialog, text="Item:").grid(row=0, column=0, sticky="w", padx=8, pady=8)
        item_var = tk.StringVar()
        item_combo = ttk.Combobox(dialog, textvariable=item_var, values=force_items, state="readonly")
        item_combo.grid(row=0, column=1, padx=8, pady=8, sticky="ew")
        
        tk.Label(dialog, text="Accounts (select in fulfillment order):").grid(row=1, column=0, sticky="nw", padx=8, pady=8)
        
        # Listbox with multi-select
        lb_frame = tk.Frame(dialog)
        lb_frame.grid(row=1, column=1, sticky="nsew", padx=8, pady=8)
        dialog.columnconfigure(1, weight=1)
        dialog.rowconfigure(1, weight=1)
        lb_frame.columnconfigure(0, weight=1)
        lb_frame.rowconfigure(0, weight=1)
        
        acc_listbox = tk.Listbox(lb_frame, selectmode=tk.EXTENDED, height=8)
        for acc in accounts:
            acc_listbox.insert(tk.END, acc)
        acc_listbox.grid(row=0, column=0, sticky="nsew")
        
        lb_scroll = ttk.Scrollbar(lb_frame, orient="vertical", command=acc_listbox.yview)
        lb_scroll.grid(row=0, column=1, sticky="ns")
        acc_listbox.configure(yscrollcommand=lb_scroll.set)
        
        # Order buttons
        order_frame = tk.Frame(dialog)
        order_frame.grid(row=2, column=1, sticky="e", pady=4)
        def move_up():
            sel = acc_listbox.curselection()
            for idx in sel:
                if idx > 0:
                    val = acc_listbox.get(idx)
                    acc_listbox.delete(idx)
                    acc_listbox.insert(idx-1, val)
                    acc_listbox.selection_set(idx-1)
        def move_down():
            sel = acc_listbox.curselection()
            for idx in reversed(sel):
                if idx < acc_listbox.size() - 1:
                    val = acc_listbox.get(idx)
                    acc_listbox.delete(idx)
                    acc_listbox.insert(idx+1, val)
                    acc_listbox.selection_set(idx+1)
        tk.Button(order_frame, text="↑ Up", command=move_up).pack(side=tk.LEFT, padx=2)
        tk.Button(order_frame, text="↓ Down", command=move_down).pack(side=tk.LEFT, padx=2)
        
        def on_ok():
            item = item_var.get().lower()
            selected_indices = acc_listbox.curselection()
            if item and selected_indices:
                selected_accounts = [acc_listbox.get(i) for i in selected_indices]
                self.gui_item_account_map[item] = selected_accounts
                self.refresh_mapping_tree()
                dialog.destroy()
        
        tk.Button(dialog, text="Add", command=on_ok).grid(row=3, column=0, columnspan=2, pady=12)

    def edit_item_mapping(self):
        selection = self.map_tree.selection()
        if not selection:
            return
        item = self.map_tree.item(selection[0])["values"][0]
        # Current mapping could be string (old) or list (new)
        current_val = self.gui_item_account_map.get(item.lower(), [])
        if isinstance(current_val, str):
            current_accounts = [current_val]
        else:
            current_accounts = current_val
        accounts = list(self.gui_inventory.keys())
        
        dialog = tk.Toplevel(self.root)
        dialog.title(f"Edit Mapping: {item}")
        dialog.geometry("400x350")
        dialog.transient(self.root)
        dialog.grab_set()
        
        tk.Label(dialog, text=f"Item: {item}").grid(row=0, column=0, columnspan=2, padx=8, pady=8)
        tk.Label(dialog, text="Accounts (select in fulfillment order):").grid(row=1, column=0, sticky="nw", padx=8, pady=8)
        
        lb_frame = tk.Frame(dialog)
        lb_frame.grid(row=1, column=1, sticky="nsew", padx=8, pady=8)
        dialog.columnconfigure(1, weight=1)
        dialog.rowconfigure(1, weight=1)
        lb_frame.columnconfigure(0, weight=1)
        lb_frame.rowconfigure(0, weight=1)
        
        acc_listbox = tk.Listbox(lb_frame, selectmode=tk.EXTENDED, height=8)
        for acc in accounts:
            acc_listbox.insert(tk.END, acc)
            if acc in current_accounts:
                acc_listbox.selection_set(acc_listbox.size() - 1)
        acc_listbox.grid(row=0, column=0, sticky="nsew")
        
        lb_scroll = ttk.Scrollbar(lb_frame, orient="vertical", command=acc_listbox.yview)
        lb_scroll.grid(row=0, column=1, sticky="ns")
        acc_listbox.configure(yscrollcommand=lb_scroll.set)
        
        order_frame = tk.Frame(dialog)
        order_frame.grid(row=2, column=1, sticky="e", pady=4)
        def move_up():
            sel = acc_listbox.curselection()
            for idx in sel:
                if idx > 0:
                    val = acc_listbox.get(idx)
                    acc_listbox.delete(idx)
                    acc_listbox.insert(idx-1, val)
                    acc_listbox.selection_set(idx-1)
        def move_down():
            sel = acc_listbox.curselection()
            for idx in reversed(sel):
                if idx < acc_listbox.size() - 1:
                    val = acc_listbox.get(idx)
                    acc_listbox.delete(idx)
                    acc_listbox.insert(idx+1, val)
                    acc_listbox.selection_set(idx+1)
        tk.Button(order_frame, text="↑ Up", command=move_up).pack(side=tk.LEFT, padx=2)
        tk.Button(order_frame, text="↓ Down", command=move_down).pack(side=tk.LEFT, padx=2)
        
        def on_ok():
            selected_indices = acc_listbox.curselection()
            if selected_indices:
                selected_accounts = [acc_listbox.get(i) for i in selected_indices]
                self.gui_item_account_map[item.lower()] = selected_accounts
                self.refresh_mapping_tree()
                dialog.destroy()
        
        tk.Button(dialog, text="Save", command=on_ok).grid(row=3, column=0, columnspan=2, pady=12)

    def remove_item_mapping(self):
        selection = self.map_tree.selection()
        if not selection:
            return
        item = self.map_tree.item(selection[0])["values"][0]
        if messagebox.askyesno("Remove Mapping", f"Remove mapping for '{item}'?"):
            del self.gui_item_account_map[item.lower()]
            self.refresh_mapping_tree()

    def save_inventory_from_gui(self):
        """Write GUI inventory and mapping to .env"""
        if not os.path.exists(ENV_FILE):
            messagebox.showerror("Error", ".env file not found")
            return
        
        with open(ENV_FILE, "r") as f:
            lines = f.readlines()
        
        # Remove existing lines
        lines = [l for l in lines if not l.startswith("ACCOUNT_INVENTORY=") and not l.startswith("ITEM_ACCOUNT_MAP=")]
        
        # Add updated
        lines.append(f"ACCOUNT_INVENTORY={json.dumps(self.gui_inventory)}\n")
        lines.append(f"ITEM_ACCOUNT_MAP={json.dumps(self.gui_item_account_map)}\n")
        
        with open(ENV_FILE, "w") as f:
            f.writelines(lines)
        
        messagebox.showinfo("Saved", "Inventory and mapping saved to .env")
        self.save_feedback_var.set("Inventory saved")
        self.root.after(2500, lambda: self.save_feedback_var.set(""))

    # ==================== LOG TAB LOGIC ====================

    def log(self, msg):
        # Store for filtering
        self.all_log_lines.append(msg)
        # Apply current filter
        if self.passes_filter(msg):
            self.log_text.config(state=tk.NORMAL)
            self.log_text.insert(tk.END, msg + "\n")
            self.log_text.see(tk.END)
            self.log_text.config(state=tk.DISABLED)

    def passes_filter(self, msg):
        filter_val = self.log_filter_var.get()
        search = self.log_search_var.get().lower()
        
        if filter_val == "All":
            pass
        elif filter_val == "Claims" and "CLAIM" not in msg.upper() and "FORCE_CLAIM" not in msg.upper() and "SUCCESS clicked" not in msg:
            return False
        elif filter_val == "Errors" and "FAILED" not in msg.upper() and "ERROR" not in msg.upper() and "skip" not in msg.lower():
            return False
        elif filter_val == "Codes" and "CODE" not in msg.upper() and "CLIPBOARD" not in msg.upper() and "MODAL" not in msg.upper():
            return False
        elif filter_val == "Inventory" and "DECREMENT" not in msg.upper() and "INVENTORY" not in msg.upper():
            return False
        elif filter_val == "Stats" and "STAT" not in msg.upper() and "payout" not in msg.lower():
            return False
        
        if search and search not in msg.lower():
            return False
        
        return True

    def apply_log_filter(self, event=None):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        for msg in self.all_log_lines:
            if self.passes_filter(msg):
                self.log_text.insert(tk.END, msg + "\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def export_logs(self):
        filepath = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
            initialfile=f"claimer_logs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        )
        if filepath:
            with open(filepath, "w") as f:
                for msg in self.all_log_lines:
                    f.write(msg + "\n")
            messagebox.showinfo("Exported", f"Logs exported to {filepath}")

    def clear_logs(self):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.config(state=tk.DISABLED)
        self.all_log_lines.clear()

    # ==================== STATS TAB LOGIC ====================

    def refresh_stats_display(self):
        self.stats_tree.delete(*self.stats_tree.get_children())
        # Note: channel_stats lives in claimer.py process, not accessible here
        # This would need IPC to work fully. For now, show placeholder.
        self.stats_tree.insert("", "end", values=(
            "Run bot to see stats", "", "", "", "", "", ""
        ))

    # ==================== PERSISTENCE ====================

    def load_env(self):
        if not os.path.exists(ENV_FILE):
            self.rebuild_channel_controls()
            self.load_inventory_data()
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
        # Re-apply loaded ignore states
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
        # Load inventory data
        self.load_inventory_data()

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
            # Also save inventory and mapping from GUI
            f.write(f"ACCOUNT_INVENTORY={json.dumps(self.gui_inventory)}\n")
            f.write(f"ITEM_ACCOUNT_MAP={json.dumps(self.gui_item_account_map)}\n")
        self.save_feedback_var.set("Settings saved")
        self.root.after(2500, lambda: self.save_feedback_var.set(""))

    # ==================== VALIDATION ====================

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

    # ==================== BOT CONTROL ====================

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
        # Inventory and mapping from GUI
        env["ACCOUNT_INVENTORY"] = json.dumps(self.gui_inventory)
        env["ITEM_ACCOUNT_MAP"] = json.dumps(self.gui_item_account_map)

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