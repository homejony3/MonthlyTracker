"""Application entry point for the Monthly Finance Tracker.

Wires all components together with proper dependency injection and handles
startup errors (database inaccessible, directory not writable).
"""

import os
import shutil
import sys
import tkinter as tk
from datetime import date

import customtkinter as ctk

from src.repositories.database_manager import DatabaseManager, DatabaseError
from src.repositories.category_repository import CategoryRepository
from src.repositories.transaction_repository import TransactionRepository
from src.repositories.recurring_repository import RecurringRepository
from src.services.transaction_service import TransactionService
from src.services.category_service import CategoryService
from src.services.summary_service import SummaryService
from src.services.export_service import ExportService
from src.services.recurring_service import RecurringService
from src.ui.main_window import MainWindow
from src.ui.transaction_entry_frame import TransactionEntryFrame
from src.ui.monthly_summary_frame import MonthlySummaryFrame
from src.ui.category_management_frame import CategoryManagementFrame
from src.ui.dashboard_frame import DashboardFrame
from src.ui.recurring_frame import RecurringFrame


DB_FILENAME = "finance_tracker.db"


def get_db_path() -> str:
    """Determine the database path based on the executable/script location."""
    if getattr(sys, "frozen", False):
        app_dir = os.path.dirname(sys.executable)
    else:
        app_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(app_dir, DB_FILENAME)


def backup_database(db_path: str) -> None:
    """Create a backup of the database file on startup."""
    if os.path.exists(db_path):
        try:
            shutil.copy2(db_path, db_path + ".bak")
        except OSError:
            pass


def main() -> None:
    """Application entry point. Wires all components and starts the main loop."""
    # Initialize database before creating the window
    db_path = get_db_path()
    backup_database(db_path)

    try:
        db_manager = DatabaseManager(db_path)
        db_manager.initialize()
    except DatabaseError as e:
        import tkinter.messagebox
        tk.Tk().withdraw()
        tkinter.messagebox.showerror(
            "Database Error",
            f"Failed to open database:\n{e}\n\nPath: {db_path}",
        )
        sys.exit(1)

    # Create the root CTk window
    root = ctk.CTk()

    try:
        # Repositories
        category_repo = CategoryRepository(db_manager)
        transaction_repo = TransactionRepository(db_manager)
        recurring_repo = RecurringRepository(db_manager)

        # Services
        transaction_service = TransactionService(transaction_repo, category_repo)
        category_service = CategoryService(category_repo, transaction_repo)
        summary_service = SummaryService(transaction_repo, category_repo)
        export_service = ExportService(transaction_repo, category_repo)
        recurring_service = RecurringService(recurring_repo, transaction_repo, category_repo)

        # UI
        main_window = MainWindow(root)

        _dashboard_ref: list = []

        transaction_entry = TransactionEntryFrame(
            main_window.transaction_entry_frame,
            transaction_service,
            category_service,
            on_transaction_changed=lambda: (
                monthly_summary._reload_current_month(),
                _dashboard_ref[0].refresh() if _dashboard_ref else None,
            ),
        )

        def on_edit_transaction(transaction):
            transaction_entry.load_transaction(transaction)
            main_window.switch_tab("entry")

        monthly_summary = MonthlySummaryFrame(
            main_window.monthly_summary_frame,
            summary_service,
            export_service,
            transaction_service,
            on_edit_transaction=on_edit_transaction,
        )

        category_management = CategoryManagementFrame(
            main_window.category_management_frame,
            category_service,
            on_categories_changed=lambda: (
                transaction_entry._refresh_categories(),
                monthly_summary._reload_current_month(),
                dashboard.refresh(),
            ),
        )

        dashboard = DashboardFrame(main_window.dashboard_frame, summary_service)
        _dashboard_ref.append(dashboard)

        recurring_frame = RecurringFrame(
            main_window.recurring_frame,
            recurring_service,
            category_service,
            on_recurring_changed=lambda: (
                monthly_summary._reload_current_month(),
                dashboard.refresh(),
            ),
        )

        # Auto-generate recurring transactions for current month
        recurring_service.generate_for_month(date.today().year, date.today().month)

        # Theme change callback
        main_window._on_theme_changed = lambda: (
            monthly_summary._reload_current_month(),
            dashboard._draw_chart(),
            category_management._refresh_category_list(),
            recurring_frame._refresh_list(),
        )

        # Load current month on startup
        monthly_summary._load_current_month()

        # Keyboard shortcuts
        root.bind("<Control-n>", lambda e: main_window.switch_tab("entry"))
        root.bind("<Control-e>", lambda e: monthly_summary.export_month())
        root.bind("<Control-Key-1>", lambda e: main_window.switch_tab("entry"))
        root.bind("<Control-Key-2>", lambda e: main_window.switch_tab("summary"))
        root.bind("<Control-Key-3>", lambda e: main_window.switch_tab("recurring"))
        root.bind("<Control-Key-4>", lambda e: main_window.switch_tab("dashboard"))
        root.bind("<Control-Key-5>", lambda e: main_window.switch_tab("categories"))

        root.mainloop()
    finally:
        db_manager.close()


if __name__ == "__main__":
    main()
