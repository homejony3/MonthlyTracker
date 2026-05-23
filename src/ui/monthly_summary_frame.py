"""Monthly summary view with CustomTkinter — no ttk.Treeview."""

from __future__ import annotations

from tkinter import messagebox, filedialog
import customtkinter as ctk
from datetime import date

from src.services.summary_service import SummaryService, MonthlySummary
from src.services.export_service import ExportService
from src.services.transaction_service import TransactionService
from src.services.format_utils import FormatUtils


class MonthlySummaryFrame:
    """Monthly summary with transaction list and category breakdown."""

    def __init__(self, parent, summary_service, export_service, transaction_service, on_edit_transaction=None):
        self._parent = parent
        self._summary_service = summary_service
        self._export_service = export_service
        self._transaction_service = transaction_service
        self._on_edit_transaction = on_edit_transaction
        self._current_summary: MonthlySummary | None = None
        self._selector_after_id = None
        self._selected_txn_idx: int | None = None

        self._build_ui()
        self._load_current_month()

    def _build_ui(self) -> None:
        # Month selector
        sel_frame = ctk.CTkFrame(self._parent, fg_color="transparent")
        sel_frame.pack(fill="x", padx=15, pady=(10, 5))

        ctk.CTkButton(sel_frame, text="◀", width=35, command=self._prev_month).pack(side="left", padx=(0, 5))
        ctk.CTkLabel(sel_frame, text="Month:").pack(side="left", padx=(0, 5))
        self._month_var = ctk.StringVar(value=str(date.today().month))
        self._month_menu = ctk.CTkOptionMenu(sel_frame, values=[str(i) for i in range(1, 13)], variable=self._month_var, width=60, command=lambda _: self._on_selector_changed())
        self._month_menu.pack(side="left", padx=(0, 10))

        ctk.CTkLabel(sel_frame, text="Year:").pack(side="left", padx=(0, 5))
        self._year_entry = ctk.CTkEntry(sel_frame, width=70)
        self._year_entry.insert(0, str(date.today().year))
        self._year_entry.pack(side="left", padx=(0, 5))
        self._year_entry.bind("<Return>", lambda e: self._on_selector_changed())
        self._year_entry.bind("<FocusOut>", lambda e: self._on_selector_changed())

        ctk.CTkButton(sel_frame, text="▶", width=35, command=self._next_month).pack(side="left", padx=(5, 15))
        ctk.CTkButton(sel_frame, text="Export CSV", width=100, command=self.export_month).pack(side="left")

        # Totals
        totals_frame = ctk.CTkFrame(self._parent)
        totals_frame.pack(fill="x", padx=15, pady=5)
        self._income_label = ctk.CTkLabel(totals_frame, text="Income: 0,00 €", text_color="#66bb6a", font=ctk.CTkFont(size=13, weight="bold"))
        self._income_label.pack(side="left", padx=15, pady=8)
        self._expenses_label = ctk.CTkLabel(totals_frame, text="Expenses: 0,00 €", text_color="#ef5350", font=ctk.CTkFont(size=13, weight="bold"))
        self._expenses_label.pack(side="left", padx=15, pady=8)
        self._balance_label = ctk.CTkLabel(totals_frame, text="Balance: 0,00 €", font=ctk.CTkFont(size=13, weight="bold"))
        self._balance_label.pack(side="left", padx=15, pady=8)

        # Filter
        filter_frame = ctk.CTkFrame(self._parent, fg_color="transparent")
        filter_frame.pack(fill="x", padx=15, pady=(5, 0))
        ctk.CTkLabel(filter_frame, text="🔍").pack(side="left", padx=(0, 5))
        self._filter_entry = ctk.CTkEntry(filter_frame, width=250, placeholder_text="Filter transactions...")
        self._filter_entry.pack(side="left")
        self._filter_entry.bind("<KeyRelease>", lambda e: self._apply_filter())

        # Transaction list header
        header_frame = ctk.CTkFrame(self._parent, fg_color=("gray88", "gray25"), corner_radius=6)
        header_frame.pack(fill="x", padx=15, pady=(8, 0))
        for text, w in [("Date", 90), ("Type", 70), ("Category", 110), ("Amount", 110), ("Description", 220)]:
            ctk.CTkLabel(header_frame, text=text, width=w, anchor="w", font=ctk.CTkFont(size=11, weight="bold")).pack(side="left", padx=5, pady=5)

        # Scrollable transaction list
        self._txn_scroll = ctk.CTkScrollableFrame(self._parent, height=220)
        self._txn_scroll.pack(fill="both", expand=True, padx=15, pady=(0, 5))

        # Buttons
        btn_frame = ctk.CTkFrame(self._parent, fg_color="transparent")
        btn_frame.pack(fill="x", padx=15, pady=5)
        ctk.CTkButton(btn_frame, text="Edit", width=80, command=self._on_edit_clicked).pack(side="left", padx=(0, 10))
        ctk.CTkButton(btn_frame, text="Delete", width=80, fg_color="#ef5350", hover_color="#c62828", command=self._on_delete_clicked).pack(side="left")

        # Breakdown
        ctk.CTkLabel(self._parent, text="Expense Breakdown", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=15, pady=(10, 2))
        self._breakdown_frame = ctk.CTkFrame(self._parent)
        self._breakdown_frame.pack(fill="x", padx=15, pady=(0, 10))
        self._breakdown_label = ctk.CTkLabel(self._breakdown_frame, text="No expense data available", text_color="gray")
        self._breakdown_label.pack(pady=10)

    def _load_current_month(self) -> None:
        today = date.today()
        self._month_var.set(str(today.month))
        self._year_entry.delete(0, "end")
        self._year_entry.insert(0, str(today.year))
        self.load_month(today.year, today.month)

    def _on_selector_changed(self) -> None:
        if self._selector_after_id:
            self._parent.after_cancel(self._selector_after_id)
        self._selector_after_id = self._parent.after(150, self._do_load_selected)

    def _do_load_selected(self) -> None:
        self._selector_after_id = None
        try:
            month = int(self._month_var.get())
            year = int(self._year_entry.get())
        except (ValueError, TypeError):
            return
        if 1 <= month <= 12:
            self.load_month(year, month)

    def _prev_month(self) -> None:
        try:
            month = int(self._month_var.get())
            year = int(self._year_entry.get())
        except (ValueError, TypeError):
            return
        month -= 1
        if month < 1:
            month, year = 12, year - 1
        self._month_var.set(str(month))
        self._year_entry.delete(0, "end")
        self._year_entry.insert(0, str(year))
        self.load_month(year, month)

    def _next_month(self) -> None:
        try:
            month = int(self._month_var.get())
            year = int(self._year_entry.get())
        except (ValueError, TypeError):
            return
        month += 1
        if month > 12:
            month, year = 1, year + 1
        self._month_var.set(str(month))
        self._year_entry.delete(0, "end")
        self._year_entry.insert(0, str(year))
        self.load_month(year, month)

    def load_month(self, year: int, month: int) -> None:
        summary = self._summary_service.get_monthly_summary(year, month)
        self._current_summary = summary
        self._update_display(summary)

    def _update_display(self, summary: MonthlySummary) -> None:
        self._income_label.configure(text=f"Income: {FormatUtils.format_amount(summary.total_income)}")
        self._expenses_label.configure(text=f"Expenses: {FormatUtils.format_amount(summary.total_expenses)}")
        balance_color = "#66bb6a" if summary.net_balance >= 0 else "#ef5350"
        self._balance_label.configure(text=f"Balance: {FormatUtils.format_amount(summary.net_balance)}", text_color=balance_color)
        self._render_transactions(summary.transactions)
        self._update_breakdown(summary)

    def _render_transactions(self, transactions, filter_query: str = "") -> None:
        """Render transaction rows using CTk widgets."""
        for w in self._txn_scroll.winfo_children():
            w.destroy()
        self._selected_txn_idx = None
        self._txn_rows: list[tuple[ctk.CTkFrame, int]] = []

        for i, txn in enumerate(transactions):
            cat_name = self._get_category_name(txn.category_id)

            # Apply filter
            if filter_query:
                searchable = f"{FormatUtils.format_date(txn.date)} {txn.type} {cat_name} {txn.description}".lower()
                if filter_query not in searchable:
                    continue

            type_color = "#66bb6a" if txn.type == "income" else "#ef5350"
            row_color = ("gray95", "gray20") if len(self._txn_rows) % 2 == 0 else ("white", "gray17")

            row = ctk.CTkFrame(self._txn_scroll, fg_color=row_color, corner_radius=4, height=30)
            row.pack(fill="x", pady=1)
            row.pack_propagate(False)

            ctk.CTkLabel(row, text=FormatUtils.format_date(txn.date), width=90, anchor="w", font=ctk.CTkFont(size=11)).pack(side="left", padx=5)
            ctk.CTkLabel(row, text=txn.type.capitalize(), width=70, anchor="w", text_color=type_color, font=ctk.CTkFont(size=11, weight="bold")).pack(side="left", padx=5)
            ctk.CTkLabel(row, text=cat_name, width=110, anchor="w", font=ctk.CTkFont(size=11)).pack(side="left", padx=5)
            ctk.CTkLabel(row, text=FormatUtils.format_amount(txn.amount), width=110, anchor="w", font=ctk.CTkFont(size=11)).pack(side="left", padx=5)
            ctk.CTkLabel(row, text=txn.description[:40], width=220, anchor="w", font=ctk.CTkFont(size=11)).pack(side="left", padx=5)

            # Click to select, double-click to edit
            row.bind("<Button-1>", lambda e, idx=i, r=row: self._select_row(idx, r))
            row.bind("<Double-1>", lambda e, idx=i: self._edit_by_index(idx))
            for child in row.winfo_children():
                child.bind("<Button-1>", lambda e, idx=i, r=row: self._select_row(idx, r))
                child.bind("<Double-1>", lambda e, idx=i: self._edit_by_index(idx))

            self._txn_rows.append((row, i))

    def _select_row(self, idx: int, row: ctk.CTkFrame) -> None:
        for r, _ in self._txn_rows:
            is_even = self._txn_rows.index((r, _)) % 2 == 0 if (r, _) in self._txn_rows else True
        # Just highlight the clicked one
        for j, (r, _) in enumerate(self._txn_rows):
            r.configure(fg_color=("gray95", "gray20") if j % 2 == 0 else ("white", "gray17"))
        row.configure(fg_color=("lightblue", "gray35"))
        self._selected_txn_idx = idx

    def _edit_by_index(self, idx: int) -> None:
        if self._current_summary and self._on_edit_transaction:
            self._on_edit_transaction(self._current_summary.transactions[idx])

    def _apply_filter(self) -> None:
        if not self._current_summary:
            return
        query = self._filter_entry.get().strip().lower()
        self._render_transactions(self._current_summary.transactions, query)

    def _get_category_name(self, category_id: int) -> str:
        try:
            for cat in self._summary_service._category_repo.find_all():
                if cat.id == category_id:
                    return cat.name
        except Exception:
            pass
        return "Unknown"

    def _update_breakdown(self, summary: MonthlySummary) -> None:
        for w in self._breakdown_frame.winfo_children():
            w.destroy()
        if not summary.category_breakdown:
            ctk.CTkLabel(self._breakdown_frame, text="No expense data available", text_color="gray").pack(pady=10)
        else:
            for bd in summary.category_breakdown:
                row = ctk.CTkFrame(self._breakdown_frame, fg_color="transparent")
                row.pack(fill="x", padx=10, pady=2)
                ctk.CTkLabel(row, text=bd.category_name, width=120, anchor="w").pack(side="left")
                ctk.CTkLabel(row, text=FormatUtils.format_amount(bd.total_amount), width=100, anchor="e").pack(side="left", padx=(0, 10))
                ctk.CTkLabel(row, text=f"{bd.percentage}%", width=60, text_color="gray").pack(side="left")
                bar = ctk.CTkProgressBar(row, width=150, height=12)
                bar.pack(side="left", padx=(10, 0))
                bar.set(float(bd.percentage) / 100)

    def _on_edit_clicked(self) -> None:
        if self._selected_txn_idx is not None:
            self._edit_by_index(self._selected_txn_idx)

    def _on_delete_clicked(self) -> None:
        if self._selected_txn_idx is None or not self._current_summary:
            return
        txn = self._current_summary.transactions[self._selected_txn_idx]
        if messagebox.askyesno("Delete", f"Delete this transaction?\n{FormatUtils.format_date(txn.date)} — {FormatUtils.format_amount(txn.amount)}"):
            if txn.id and self._transaction_service.delete_transaction(txn.id):
                self._reload_current_month()

    def export_month(self) -> None:
        if not self._current_summary or not self._current_summary.transactions:
            messagebox.showinfo("Export", "No data to export.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if path:
            result = self._export_service.export_month_to_csv(self._current_summary.year, self._current_summary.month, path)
            if result.is_ok:
                messagebox.showinfo("Export", f"Exported to {path}")
            else:
                messagebox.showerror("Error", result.error)

    def _reload_current_month(self) -> None:
        try:
            self.load_month(int(self._year_entry.get()), int(self._month_var.get()))
        except (ValueError, TypeError):
            pass
