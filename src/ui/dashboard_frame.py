"""Dashboard with 6-month bar chart using CustomTkinter + Canvas."""

from __future__ import annotations

import tkinter as tk
import customtkinter as ctk
from datetime import date
from decimal import Decimal

from src.services.summary_service import SummaryService
from src.services.format_utils import FormatUtils
from src.ui.main_window import COLORS


class DashboardFrame:
    """Dashboard with a 6-month income vs expenses bar chart."""

    def __init__(self, parent, summary_service: SummaryService):
        self._parent = parent
        self._summary_service = summary_service
        self._months_data: list[dict] = []
        self._needs_refresh = True
        self._build_ui()
        self._parent.bind("<Visibility>", self._on_visibility)

    def _on_visibility(self, event=None) -> None:
        if self._needs_refresh:
            self.refresh()
            self._needs_refresh = False

    def _build_ui(self) -> None:
        ctk.CTkLabel(self._parent, text="6-Month Overview", font=ctk.CTkFont(size=18, weight="bold")).pack(anchor="w", padx=20, pady=(15, 5))

        # Legend
        legend = ctk.CTkFrame(self._parent, fg_color="transparent")
        legend.pack(anchor="w", padx=20, pady=(0, 5))
        ctk.CTkLabel(legend, text="■", text_color="#66bb6a", font=ctk.CTkFont(size=14)).pack(side="left")
        ctk.CTkLabel(legend, text="Income").pack(side="left", padx=(2, 15))
        ctk.CTkLabel(legend, text="■", text_color="#ef5350", font=ctk.CTkFont(size=14)).pack(side="left")
        ctk.CTkLabel(legend, text="Expenses").pack(side="left", padx=(2, 0))

        # Canvas
        self._canvas = tk.Canvas(self._parent, height=280, highlightthickness=0, bg=COLORS.get("canvas_bg", "#1a1a2e"))
        self._canvas.pack(fill="both", expand=True, padx=20, pady=5)
        self._canvas.bind("<Configure>", lambda e: self._draw_chart())

        # Totals
        totals = ctk.CTkFrame(self._parent, fg_color="transparent")
        totals.pack(fill="x", padx=20, pady=(5, 15))
        self._income_total = ctk.CTkLabel(totals, text="Income: 0,00 €", text_color="#66bb6a", font=ctk.CTkFont(size=12, weight="bold"))
        self._income_total.pack(side="left", padx=(0, 25))
        self._expense_total = ctk.CTkLabel(totals, text="Expenses: 0,00 €", text_color="#ef5350", font=ctk.CTkFont(size=12, weight="bold"))
        self._expense_total.pack(side="left", padx=(0, 25))
        self._net_total = ctk.CTkLabel(totals, text="Net: 0,00 €", font=ctk.CTkFont(size=12, weight="bold"))
        self._net_total.pack(side="left")

    def refresh(self) -> None:
        try:
            if not self._parent.winfo_ismapped():
                self._needs_refresh = True
                return
        except tk.TclError:
            self._needs_refresh = True
            return

        self._needs_refresh = False
        today = date.today()
        self._months_data = []
        total_income = Decimal("0")
        total_expenses = Decimal("0")

        for i in range(5, -1, -1):
            month = today.month - i
            year = today.year
            while month <= 0:
                month += 12
                year -= 1
            summary = self._summary_service.get_monthly_summary(year, month)
            month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
            self._months_data.append({"label": f"{month_names[month-1]}", "income": summary.total_income, "expenses": summary.total_expenses})
            total_income += summary.total_income
            total_expenses += summary.total_expenses

        self._income_total.configure(text=f"Income: {FormatUtils.format_amount(total_income)}")
        self._expense_total.configure(text=f"Expenses: {FormatUtils.format_amount(total_expenses)}")
        net = total_income - total_expenses
        color = "#66bb6a" if net >= 0 else "#ef5350"
        self._net_total.configure(text=f"Net: {FormatUtils.format_amount(net)}", text_color=color)
        self._draw_chart()

    def _draw_chart(self) -> None:
        self._canvas.delete("all")
        self._canvas.configure(bg=COLORS.get("canvas_bg", "#1a1a2e"))

        if not self._months_data:
            return

        w = self._canvas.winfo_width()
        h = self._canvas.winfo_height()
        if w < 100 or h < 80:
            return

        ml, mr, mt, mb = 60, 20, 15, 40
        cw, ch = w - ml - mr, h - mt - mb
        if cw <= 0 or ch <= 0:
            return

        max_val = max(max(float(d["income"]), float(d["expenses"])) for d in self._months_data)
        if max_val == 0:
            max_val = 100

        # Grid
        grid_color = COLORS.get("grid_color", "#3a3a5c")
        text_color = COLORS.get("text_light", "#9e9e9e")
        for i in range(5):
            y = mt + ch - (i / 4) * ch
            self._canvas.create_line(ml, y, w - mr, y, fill=grid_color, dash=(2, 3))
            val = (i / 4) * max_val
            label = f"{val/1000:.0f}k" if val >= 1000 else f"{val:.0f}"
            self._canvas.create_text(ml - 8, y, text=label, anchor="e", fill=text_color, font=("Segoe UI", 8))

        # Bars
        n = len(self._months_data)
        gw = cw / n
        bw = gw * 0.28
        gap = gw * 0.06

        for idx, d in enumerate(self._months_data):
            gx = ml + idx * gw

            # Income bar
            ih = (float(d["income"]) / max_val) * ch
            if ih > 0:
                self._canvas.create_rectangle(gx + gap, mt + ch - ih, gx + gap + bw, mt + ch, fill="#66bb6a", outline="")

            # Expense bar
            eh = (float(d["expenses"]) / max_val) * ch
            if eh > 0:
                self._canvas.create_rectangle(gx + gap + bw + gap, mt + ch - eh, gx + gap + bw + gap + bw, mt + ch, fill="#ef5350", outline="")

            # Label
            self._canvas.create_text(gx + gw / 2, mt + ch + 18, text=d["label"], fill=COLORS.get("text", "#e0e0e0"), font=("Segoe UI", 9))

        # Axes
        axis_color = COLORS.get("text_light", "#9e9e9e")
        self._canvas.create_line(ml, mt, ml, mt + ch, fill=axis_color)
        self._canvas.create_line(ml, mt + ch, w - mr, mt + ch, fill=axis_color)

    @staticmethod
    def _nice_step(max_val: float) -> float:
        if max_val <= 0:
            return 100
        import math
        mag = 10 ** math.floor(math.log10(max_val))
        r = max_val / mag
        if r <= 1.5: return mag * 0.5
        elif r <= 3: return mag
        elif r <= 7: return mag * 2
        else: return mag * 5
