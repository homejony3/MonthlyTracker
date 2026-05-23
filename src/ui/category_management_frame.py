"""Category management with CustomTkinter."""

import customtkinter as ctk
from tkinter import messagebox

from src.models.result import Err, Ok
from src.services.category_service import CategoryService


class CategoryManagementFrame:
    """Category CRUD interface."""

    def __init__(self, parent, category_service: CategoryService, on_categories_changed=None):
        self._parent = parent
        self._category_service = category_service
        self._on_categories_changed = on_categories_changed
        self._build_ui()
        self._refresh_category_list()

    def _build_ui(self) -> None:
        ctk.CTkLabel(self._parent, text="Category Management", font=ctk.CTkFont(size=18, weight="bold")).pack(anchor="w", padx=20, pady=(15, 10))

        # Add form
        add_frame = ctk.CTkFrame(self._parent)
        add_frame.pack(fill="x", padx=20, pady=(0, 10))

        row = ctk.CTkFrame(add_frame, fg_color="transparent")
        row.pack(fill="x", padx=15, pady=10)
        ctk.CTkLabel(row, text="Name:").pack(side="left", padx=(0, 8))
        self._name_entry = ctk.CTkEntry(row, width=200, placeholder_text="Category name")
        self._name_entry.pack(side="left", padx=(0, 10))
        self._name_entry.bind("<Return>", lambda e: self.add_category())
        ctk.CTkButton(row, text="Add", width=70, command=self.add_category).pack(side="left")

        self._error_label = ctk.CTkLabel(add_frame, text="", text_color="#ef5350", font=ctk.CTkFont(size=11))
        self._error_label.pack(anchor="w", padx=15, pady=(0, 5))

        # Category list
        ctk.CTkLabel(self._parent, text="Categories", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=20, pady=(10, 5))

        self._list_frame = ctk.CTkScrollableFrame(self._parent, height=350)
        self._list_frame.pack(fill="both", expand=True, padx=20, pady=(0, 15))

    def _refresh_category_list(self) -> None:
        for w in self._list_frame.winfo_children():
            w.destroy()

        categories = self._category_service.get_all_categories()
        for cat in categories:
            row = ctk.CTkFrame(self._list_frame, fg_color="transparent")
            row.pack(fill="x", pady=2)

            ctk.CTkLabel(row, text=cat.name, width=180, anchor="w", font=ctk.CTkFont(size=12)).pack(side="left", padx=(0, 10))
            badge_text = "default" if cat.is_default else "custom"
            badge_color = "gray" if cat.is_default else "#4fc3f7"
            ctk.CTkLabel(row, text=badge_text, width=60, text_color=badge_color, font=ctk.CTkFont(size=11)).pack(side="left", padx=(0, 10))
            ctk.CTkButton(
                row, text="Delete", width=65, height=26, corner_radius=6,
                fg_color="#ef5350", hover_color="#c62828",
                command=lambda cid=cat.id: self.delete_category(cid),
            ).pack(side="left")

    def add_category(self) -> None:
        self._error_label.configure(text="")
        name = self._name_entry.get().strip()
        if not name:
            self._error_label.configure(text="Name is required (1-30 chars, letters/numbers/spaces/hyphens).")
            return
        result = self._category_service.create_category(name)
        if isinstance(result, Ok):
            self._name_entry.delete(0, "end")
            self._refresh_category_list()
            if self._on_categories_changed:
                self._on_categories_changed()
        elif isinstance(result, Err):
            self._error_label.configure(text=result.error)

    def delete_category(self, category_id: int) -> None:
        result = self._category_service.delete_category(category_id, confirmed=False)
        if isinstance(result, Ok):
            self._refresh_category_list()
            if self._on_categories_changed:
                self._on_categories_changed()
        elif isinstance(result, Err):
            if "cannot be deleted" in result.error:
                messagebox.showerror("Cannot Delete", result.error)
            elif "Please confirm" in result.error:
                if messagebox.askyesno("Confirm", f"{result.error}\n\nProceed?"):
                    confirm_result = self._category_service.delete_category(category_id, confirmed=True)
                    if isinstance(confirm_result, Ok):
                        self._refresh_category_list()
                        if self._on_categories_changed:
                            self._on_categories_changed()
            else:
                messagebox.showerror("Error", result.error)
