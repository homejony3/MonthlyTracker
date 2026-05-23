"""Main application window with CustomTkinter — modern UI with built-in dark mode."""

import customtkinter as ctk


# Color constants for custom elements (charts, etc.)
COLORS: dict[str, str] = {}


def _update_colors() -> None:
    """Update the COLORS dict based on current appearance mode."""
    is_dark = ctk.get_appearance_mode() == "Dark"
    COLORS.clear()
    if is_dark:
        COLORS.update({
            "bg": "#1a1a2e",
            "card_bg": "#25253a",
            "primary": "#e0e0e0",
            "accent": "#4fc3f7",
            "success": "#66bb6a",
            "danger": "#ef5350",
            "text": "#e0e0e0",
            "text_light": "#9e9e9e",
            "border": "#3a3a5c",
            "selected_bg": "#3a3a5c",
            "row_even": "#25253a",
            "row_odd": "#1e1e30",
            "income_green": "#66bb6a",
            "expense_red": "#ef5350",
            "entry_bg": "#2e2e48",
            "canvas_bg": "#1a1a2e",
            "grid_color": "#3a3a5c",
        })
    else:
        COLORS.update({
            "bg": "#f5f5f5",
            "card_bg": "#ffffff",
            "primary": "#212121",
            "accent": "#1976d2",
            "success": "#2e7d32",
            "danger": "#c62828",
            "text": "#212121",
            "text_light": "#757575",
            "border": "#e0e0e0",
            "selected_bg": "#bbdefb",
            "row_even": "#ffffff",
            "row_odd": "#fafafa",
            "income_green": "#2e7d32",
            "expense_red": "#c62828",
            "entry_bg": "#ffffff",
            "canvas_bg": "#ffffff",
            "grid_color": "#eeeeee",
        })


# Initialize colors on import
_update_colors()


class MainWindow:
    """Root application window with CustomTkinter tabbed navigation."""

    def __init__(self, root: ctk.CTk):
        """Initialize main window with tabs."""
        self.root = root
        self.root.title("Monthly Finance Tracker")
        self.root.minsize(950, 700)

        # Start in dark mode
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        _update_colors()

        # Header
        header = ctk.CTkFrame(self.root, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(15, 5))

        ctk.CTkLabel(
            header,
            text="💰 Monthly Finance Tracker",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).pack(side="left")

        self._theme_btn = ctk.CTkButton(
            header,
            text="☀️ Light Mode",
            command=self._toggle_theme,
            width=130,
            height=32,
            corner_radius=8,
        )
        self._theme_btn.pack(side="right")

        # Tabview
        self.tabview = ctk.CTkTabview(self.root, corner_radius=10)
        self.tabview.pack(fill="both", expand=True, padx=15, pady=10)

        # Create tabs
        self.tabview.add("➕ Entry")
        self.tabview.add("📊 Summary")
        self.tabview.add("🔄 Recurring")
        self.tabview.add("📈 Dashboard")
        self.tabview.add("🏷️ Categories")

        # Expose tab frames
        self.transaction_entry_frame = self.tabview.tab("➕ Entry")
        self.monthly_summary_frame = self.tabview.tab("📊 Summary")
        self.recurring_frame = self.tabview.tab("🔄 Recurring")
        self.dashboard_frame = self.tabview.tab("📈 Dashboard")
        self.category_management_frame = self.tabview.tab("🏷️ Categories")

    def _toggle_theme(self) -> None:
        """Toggle between light and dark mode."""
        current = ctk.get_appearance_mode()
        if current == "Dark":
            ctk.set_appearance_mode("light")
            self._theme_btn.configure(text="🌙 Dark Mode")
        else:
            ctk.set_appearance_mode("dark")
            self._theme_btn.configure(text="☀️ Light Mode")

        _update_colors()

        # Notify other components
        if hasattr(self, "_on_theme_changed") and self._on_theme_changed:
            self._on_theme_changed()

    def switch_tab(self, tab_name: str) -> None:
        """Switch to a named tab."""
        tab_map = {
            "entry": "➕ Entry",
            "summary": "📊 Summary",
            "recurring": "🔄 Recurring",
            "dashboard": "📈 Dashboard",
            "categories": "🏷️ Categories",
        }
        if tab_name in tab_map:
            self.tabview.set(tab_map[tab_name])
