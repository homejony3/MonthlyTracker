"""Recurring transactions management with CustomTkinter."""

from __future__ import annotations

import customtkinter as ctk
from tkinter import messagebox
from datetime import date

from src.services.category_service import CategoryService
from src.services.format_utils import FormatUtils
from src.services.recurring_service import RecurringService


class RecurringFrame:
    """UI for managing recurring monthly transactions."""

    def __init__(self, parent, recurring_service: RecurringService, category_service: CategoryService, on_recurring_changed=None):
        self._parent = parent
        self._recurring_service = recurring_service
        self._category_service = category_service
        self._on_recurring_changed = on_recurring_changed
        self._category_map: dict[str, int] = {}
        self._build_ui()
        self._refresh_categories()
        self._refresh_list()

    def _build_ui(self) -> None:
        ctk.CTkLabel(self._parent, text="Recurring Transactions", font=ctk.CTkFont(size=18, weight="bold")).pack(anchor="w", padx=20, pady=(15, 2))
        ctk.CTkLabel(self._parent, text="Subscriptions, bills, and regular payments.", text_color="gray", font=ctk.CTkFont(size=11)).pack(anchor="w", padx=20, pady=(0, 10))

        # Add form
        form_frame = ctk.CTkFrame(self._parent)
        form_frame.pack(fill="x", padx=20, pady=(0, 10))

        row1 = ctk.CTkFrame(form_frame, fg_color="transparent")
        row1.pack(fill="x", padx=15, pady=(10, 5))
        ctk.CTkLabel(row1, text="Name:").pack(side="left", padx=(0, 5))
        self._name_entry = ctk.CTkEntry(row1, width=150, placeholder_text="e.g. Netflix")
        self._name_entry.pack(side="left", padx=(0, 12))
        ctk.CTkLabel(row1, text="Amount (€):").pack(side="left", padx=(0, 5))
        self._amount_entry = ctk.CTkEntry(row1, width=100, placeholder_text="12,99")
        self._amount_entry.pack(side="left", padx=(0, 12))
        ctk.CTkLabel(row1, text="Day:").pack(side="left", padx=(0, 5))
        self._day_entry = ctk.CTkEntry(row1, width=45, placeholder_text="1")
        self._day_entry.pack(side="left")
        self._day_entry.insert(0, "1")

        row2 = ctk.CTkFrame(form_frame, fg_color="transparent")
        row2.pack(fill="x", padx=15, pady=(0, 10))
        ctk.CTkLabel(row2, text="Category:").pack(side="left", padx=(0, 5))
        self._category_var = ctk.StringVar(value="")
        self._category_menu = ctk.CTkOptionMenu(row2, values=[""], variable=self._category_var, width=120)
        self._category_menu.pack(side="left", padx=(0, 12))

        ctk.CTkLabel(row2, text="Type:").pack(side="left", padx=(0, 5))
        self._type_var = ctk.StringVar(value="expense")
        ctk.CTkRadioButton(row2, text="Expense", variable=self._type_var, value="expense").pack(side="left", padx=(0, 8))
        ctk.CTkRadioButton(row2, text="Income", variable=self._type_var, value="income").pack(side="left", padx=(0, 12))

        ctk.CTkLabel(row2, text="Frequency:").pack(side="left", padx=(0, 5))
        self._freq_var = ctk.StringVar(value="Every month")
        self._freq_menu = ctk.CTkOptionMenu(row2, values=["Every month", "Every 2 months", "Every 3 months", "Every 6 months", "Every year"], variable=self._freq_var, width=140)
        self._freq_menu.pack(side="left", padx=(0, 12))

        ctk.CTkButton(row2, text="Add", width=70, command=self._add_recurring).pack(side="left")

        self._error_label = ctk.CTkLabel(form_frame, text="", text_color="#ef5350", font=ctk.CTkFont(size=11))
        self._error_label.pack(anchor="w", padx=15, pady=(0, 5))

        # Generate button
        gen_frame = ctk.CTkFrame(self._parent, fg_color="transparent")
        gen_frame.pack(fill="x", padx=20, pady=(0, 5))
        ctk.CTkButton(gen_frame, text="⚡ Generate This Month", width=180, fg_color="#66bb6a", hover_color="#388e3c", command=self._generate_current_month).pack(side="left")
        self._gen_label = ctk.CTkLabel(gen_frame, text="", text_color="gray", font=ctk.CTkFont(size=11))
        self._gen_label.pack(side="left", padx=(10, 0))

        # List
        ctk.CTkLabel(self._parent, text="Active Recurring", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=20, pady=(10, 5))
        self._list_frame = ctk.CTkScrollableFrame(self._parent, height=250)
        self._list_frame.pack(fill="both", expand=True, padx=20, pady=(0, 5))

        # Action buttons
        btn_frame = ctk.CTkFrame(self._parent, fg_color="transparent")
        btn_frame.pack(fill="x", padx=20, pady=(5, 15))
        ctk.CTkButton(btn_frame, text="Delete Selected", width=120, fg_color="#ef5350", hover_color="#c62828", command=self._delete_selected).pack(side="left", padx=(0, 10))
        ctk.CTkButton(btn_frame, text="Toggle Active", width=120, command=self._toggle_selected).pack(side="left")

    def _refresh_categories(self) -> None:
        categories = self._category_service.get_all_categories()
        self._category_map = {cat.name: cat.id for cat in categories}
        names = list(self._category_map.keys())
        self._category_menu.configure(values=names if names else [""])

    def _refresh_list(self) -> None:
        for w in self._list_frame.winfo_children():
            w.destroy()

        all_recurring = self._recurring_service.get_all()
        categories = self._category_service.get_all_categories()
        cat_names = {c.id: c.name for c in categories}

        self._selected_id: int | None = None
        self._row_widgets: dict[int, ctk.CTkFrame] = {}

        freq_labels = {1: "Monthly", 2: "Bimonthly", 3: "Quarterly", 6: "Half-yearly", 12: "Yearly"}

        for r in all_recurring:
            row = ctk.CTkFrame(self._list_frame, fg_color="transparent", cursor="hand2")
            row.pack(fill="x", pady=2)

            name_text = r.name if r.is_active else f"⏸ {r.name}"
            name_color = None if r.is_active else "gray"

            ctk.CTkLabel(row, text=name_text, width=150, anchor="w", text_color=name_color).pack(side="left", padx=(0, 8))
            ctk.CTkLabel(row, text=FormatUtils.format_amount(r.amount), width=100, anchor="e").pack(side="left", padx=(0, 8))
            ctk.CTkLabel(row, text=cat_names.get(r.category_id, "?"), width=90, anchor="w", text_color="gray").pack(side="left", padx=(0, 8))
            ctk.CTkLabel(row, text=r.type.capitalize(), width=60).pack(side="left", padx=(0, 8))
            ctk.CTkLabel(row, text=f"Day {r.day_of_month}", width=50, text_color="gray").pack(side="left", padx=(0, 8))
            ctk.CTkLabel(row, text=freq_labels.get(r.frequency_months, f"{r.frequency_months}mo"), width=80, text_color="gray").pack(side="left")

            # Click to select
            row.bind("<Button-1>", lambda e, rid=r.id, rw=row: self._select_row(rid, rw))
            for child in row.winfo_children():
                child.bind("<Button-1>", lambda e, rid=r.id, rw=row: self._select_row(rid, rw))

            self._row_widgets[r.id] = row

    def _select_row(self, recurring_id: int, row_widget: ctk.CTkFrame) -> None:
        # Deselect previous
        for w in self._row_widgets.values():
            w.configure(fg_color="transparent")
        # Select this one
        row_widget.configure(fg_color=("gray85", "gray30"))
        self._selected_id = recurring_id

    def _add_recurring(self) -> None:
        self._error_label.configure(text="")
        name = self._name_entry.get().strip()
        amount_str = self._amount_entry.get().strip()
        category_name = self._category_var.get()
        txn_type = self._type_var.get()

        try:
            day = int(self._day_entry.get())
        except ValueError:
            self._error_label.configure(text="Day must be 1-28.")
            return

        freq_map = {"Every month": 1, "Every 2 months": 2, "Every 3 months": 3, "Every 6 months": 6, "Every year": 12}
        frequency = freq_map.get(self._freq_var.get(), 1)

        parse_result = FormatUtils.parse_amount(amount_str)
        if parse_result.is_error:
            self._error_label.configure(text=parse_result.error)
            return

        category_id = self._category_map.get(category_name)
        if category_id is None:
            self._error_label.configure(text="Select a category.")
            return

        result = self._recurring_service.add_recurring(name, parse_result.value, category_id, txn_type, day, frequency)
        if result.is_ok:
            self._name_entry.delete(0, "end")
            self._amount_entry.delete(0, "end")
            self._day_entry.delete(0, "end")
            self._day_entry.insert(0, "1")
            self._freq_var.set("Every month")
            self._refresh_list()
        else:
            self._error_label.configure(text=result.error)

    def _delete_selected(self) -> None:
        if not self._selected_id:
            messagebox.showinfo("Delete", "Select a recurring item first.")
            return
        if messagebox.askyesno("Delete", "Delete this recurring transaction?"):
            self._recurring_service.delete_recurring(self._selected_id)
            self._selected_id = None
            self._refresh_list()

    def _toggle_selected(self) -> None:
        if not self._selected_id:
            messagebox.showinfo("Toggle", "Select a recurring item first.")
            return
        self._recurring_service.toggle_active(self._selected_id)
        self._refresh_list()

    def _generate_current_month(self) -> None:
        today = date.today()
        count = self._recurring_service.generate_for_month(today.year, today.month)
        if count > 0:
            self._gen_label.configure(text=f"✓ Generated {count} transaction(s)")
            if self._on_recurring_changed:
                self._on_recurring_changed()
        else:
            self._gen_label.configure(text="Already up to date.")
