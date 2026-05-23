"""Transaction entry/edit form with CustomTkinter."""

from __future__ import annotations

import customtkinter as ctk
from datetime import date

from src.models.transaction import Transaction
from src.services.category_service import CategoryService
from src.services.currency_service import CurrencyService
from src.services.format_utils import FormatUtils
from src.services.transaction_service import TransactionInput, TransactionService


class TransactionEntryFrame:
    """Transaction entry/edit form."""

    def __init__(
        self,
        parent: ctk.CTkFrame,
        transaction_service: TransactionService,
        category_service: CategoryService,
        currency_service: CurrencyService | None = None,
        on_transaction_changed=None,
    ):
        self._parent = parent
        self._transaction_service = transaction_service
        self._category_service = category_service
        self._currency_service = currency_service or CurrencyService()
        self._on_transaction_changed = on_transaction_changed
        self._editing_transaction_id: int | None = None
        self._category_map: dict[str, int] = {}
        self._fade_after_id = None

        self._build_form()
        self._refresh_categories()

    def _build_form(self) -> None:
        """Build the form UI."""
        # Title
        self._title_label = ctk.CTkLabel(
            self._parent, text="Add Transaction",
            font=ctk.CTkFont(size=18, weight="bold"),
        )
        self._title_label.pack(anchor="w", padx=20, pady=(15, 10))

        # Form frame
        form = ctk.CTkFrame(self._parent, fg_color="transparent")
        form.pack(fill="x", padx=20, pady=(0, 10))

        # Date
        row1 = ctk.CTkFrame(form, fg_color="transparent")
        row1.pack(fill="x", pady=5)
        ctk.CTkLabel(row1, text="Date (DD/MM/YYYY):", width=140, anchor="w").pack(side="left")
        self._date_entry = ctk.CTkEntry(row1, width=150, placeholder_text="DD/MM/YYYY")
        self._date_entry.pack(side="left", padx=(0, 10))
        self._date_entry.insert(0, FormatUtils.format_date(date.today()))

        # Amount + Currency
        row2 = ctk.CTkFrame(form, fg_color="transparent")
        row2.pack(fill="x", pady=5)
        ctk.CTkLabel(row2, text="Amount:", width=140, anchor="w").pack(side="left")
        self._amount_entry = ctk.CTkEntry(row2, width=150, placeholder_text="0,00")
        self._amount_entry.pack(side="left", padx=(0, 10))
        self._currency_var = ctk.StringVar(value="EUR")
        self._currency_menu = ctk.CTkOptionMenu(row2, values=["EUR", "PLN"], variable=self._currency_var, width=70)
        self._currency_menu.pack(side="left")

        # Category
        row3 = ctk.CTkFrame(form, fg_color="transparent")
        row3.pack(fill="x", pady=5)
        ctk.CTkLabel(row3, text="Category:", width=140, anchor="w").pack(side="left")
        self._category_var = ctk.StringVar(value="")
        self._category_menu = ctk.CTkOptionMenu(row3, values=[""], variable=self._category_var, width=200)
        self._category_menu.pack(side="left")

        # Type
        row4 = ctk.CTkFrame(form, fg_color="transparent")
        row4.pack(fill="x", pady=5)
        ctk.CTkLabel(row4, text="Type:", width=140, anchor="w").pack(side="left")
        self._type_var = ctk.StringVar(value="expense")
        ctk.CTkRadioButton(row4, text="Expense", variable=self._type_var, value="expense").pack(side="left", padx=(0, 15))
        ctk.CTkRadioButton(row4, text="Income", variable=self._type_var, value="income").pack(side="left")

        # Description
        row5 = ctk.CTkFrame(form, fg_color="transparent")
        row5.pack(fill="x", pady=5)
        ctk.CTkLabel(row5, text="Description:", width=140, anchor="w").pack(side="left")
        self._desc_entry = ctk.CTkEntry(row5, width=350, placeholder_text="Optional (max 200 chars)")
        self._desc_entry.pack(side="left", padx=(0, 10))
        self._char_label = ctk.CTkLabel(row5, text="0/200", text_color="gray")
        self._char_label.pack(side="left")
        self._desc_entry.bind("<KeyRelease>", self._update_char_count)

        # Buttons
        btn_frame = ctk.CTkFrame(self._parent, fg_color="transparent")
        btn_frame.pack(fill="x", padx=20, pady=(10, 5))

        self._submit_btn = ctk.CTkButton(
            btn_frame, text="Add Transaction", command=self.submit_transaction,
            width=160, height=36, corner_radius=8,
        )
        self._submit_btn.pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_frame, text="Clear", command=self.clear_form,
            width=80, height=36, corner_radius=8, fg_color="gray",
        ).pack(side="left")

        # Message label
        self._message_label = ctk.CTkLabel(self._parent, text="", font=ctk.CTkFont(size=12))
        self._message_label.pack(anchor="w", padx=20, pady=(5, 0))

        # Conversion info
        self._conversion_label = ctk.CTkLabel(self._parent, text="", text_color="gray", font=ctk.CTkFont(size=11))
        self._conversion_label.pack(anchor="w", padx=20)

    def _update_char_count(self, event=None) -> None:
        count = len(self._desc_entry.get())
        self._char_label.configure(text=f"{count}/200")

    def _refresh_categories(self) -> None:
        categories = self._category_service.get_all_categories()
        self._category_map = {cat.name: cat.id for cat in categories}
        names = list(self._category_map.keys())
        self._category_menu.configure(values=names if names else [""])
        if self._category_var.get() not in names:
            self._category_var.set(names[0] if names else "")

    def submit_transaction(self) -> None:
        """Submit the form."""
        self._message_label.configure(text="")
        self._conversion_label.configure(text="")

        date_str = self._date_entry.get().strip()
        amount_str = self._amount_entry.get().strip()
        currency = self._currency_var.get()
        category_name = self._category_var.get()
        txn_type = self._type_var.get()
        description = self._desc_entry.get()

        # PLN conversion
        if currency == "PLN" and amount_str:
            parse_result = FormatUtils.parse_amount(amount_str)
            if parse_result.is_error:
                self._show_message(parse_result.error, is_error=True)
                return
            pln_amount = parse_result.value
            eur_amount = self._currency_service.convert_pln_to_eur(pln_amount)
            if eur_amount is None:
                self._show_message("Could not fetch exchange rate. Check internet.", is_error=True)
                return
            rate = self._currency_service.get_pln_to_eur_rate()
            rate_str = f"{rate:.4f}" if rate else "?"
            self._conversion_label.configure(
                text=f"{FormatUtils.format_amount_csv(pln_amount)} PLN → {FormatUtils.format_amount(eur_amount)} (rate: {rate_str})"
            )
            amount_str = str(eur_amount)
            if description:
                description = f"{description} [PLN {FormatUtils.format_amount_csv(pln_amount)}, rate {rate_str}]"
            else:
                description = f"[PLN {FormatUtils.format_amount_csv(pln_amount)}, rate {rate_str}]"

        category_id = self._category_map.get(category_name)
        txn_input = TransactionInput(
            date=date_str if date_str else None,
            amount=amount_str,
            category_id=category_id,
            type=txn_type,
            description=description,
        )

        if self._editing_transaction_id is not None:
            result = self._transaction_service.edit_transaction(self._editing_transaction_id, txn_input)
        else:
            result = self._transaction_service.add_transaction(txn_input)

        if result.is_ok:
            action = "updated" if self._editing_transaction_id else "saved"
            msg = f"Transaction {action} ✓" + (" (converted from PLN)" if currency == "PLN" else "")
            self._show_message(msg, is_error=False)
            self.clear_form()
            if self._on_transaction_changed:
                self._on_transaction_changed()
        else:
            self._show_message(result.error, is_error=True)

    def load_transaction(self, transaction: Transaction) -> None:
        """Load a transaction for editing."""
        self._editing_transaction_id = transaction.id
        self._title_label.configure(text="Edit Transaction")
        self._submit_btn.configure(text="Update Transaction")

        self._date_entry.delete(0, "end")
        self._date_entry.insert(0, FormatUtils.format_date(transaction.date))
        self._amount_entry.delete(0, "end")
        self._amount_entry.insert(0, FormatUtils.format_amount_csv(transaction.amount))
        self._currency_var.set("EUR")
        self._type_var.set(transaction.type)
        self._desc_entry.delete(0, "end")
        self._desc_entry.insert(0, transaction.description)

        self._refresh_categories()
        for name, cat_id in self._category_map.items():
            if cat_id == transaction.category_id:
                self._category_var.set(name)
                break

    def clear_form(self) -> None:
        """Reset all fields."""
        self._editing_transaction_id = None
        self._title_label.configure(text="Add Transaction")
        self._submit_btn.configure(text="Add Transaction")
        self._date_entry.delete(0, "end")
        self._date_entry.insert(0, FormatUtils.format_date(date.today()))
        self._amount_entry.delete(0, "end")
        self._currency_var.set("EUR")
        self._category_var.set("")
        self._type_var.set("expense")
        self._desc_entry.delete(0, "end")
        self._conversion_label.configure(text="")
        self._message_label.configure(text="")
        self._refresh_categories()

    def _show_message(self, message: str, is_error: bool) -> None:
        color = "#ef5350" if is_error else "#66bb6a"
        self._message_label.configure(text=message, text_color=color)
        if not is_error and message:
            if self._fade_after_id:
                self._parent.after_cancel(self._fade_after_id)
            self._fade_after_id = self._parent.after(3000, lambda: self._message_label.configure(text=""))
