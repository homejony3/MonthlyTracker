"""Unit tests for MainWindow with tabbed navigation."""

import tkinter as tk
from tkinter import ttk

import pytest

from src.ui.main_window import MainWindow


@pytest.fixture
def root():
    """Create a Tk root instance for testing."""
    root = tk.Tk()
    root.withdraw()  # Hide the window during tests
    yield root
    root.destroy()


class TestMainWindow:
    """Tests for MainWindow initialization and tab navigation."""

    def test_window_title(self, root):
        """Window title should be 'Monthly Finance Tracker'."""
        MainWindow(root)
        assert root.title() == "Monthly Finance Tracker"

    def test_minimum_size(self, root):
        """Window should have a minimum size of 800x600."""
        MainWindow(root)
        min_width = root.minsize()[0]
        min_height = root.minsize()[1]
        assert min_width == 800
        assert min_height == 600

    def test_notebook_exists(self, root):
        """MainWindow should contain a ttk.Notebook widget."""
        window = MainWindow(root)
        assert isinstance(window.notebook, ttk.Notebook)

    def test_three_tabs_exist(self, root):
        """Notebook should have exactly three tabs."""
        window = MainWindow(root)
        assert window.notebook.index("end") == 3

    def test_tab_labels(self, root):
        """Tabs should have correct text labels."""
        window = MainWindow(root)
        assert window.notebook.tab(0, "text") == "Transaction Entry"
        assert window.notebook.tab(1, "text") == "Monthly Summary"
        assert window.notebook.tab(2, "text") == "Category Management"

    def test_switch_tab_entry(self, root):
        """switch_tab('entry') should select the first tab."""
        window = MainWindow(root)
        window.switch_tab("summary")  # Switch away first
        window.switch_tab("entry")
        assert window.notebook.index(window.notebook.select()) == 0

    def test_switch_tab_summary(self, root):
        """switch_tab('summary') should select the second tab."""
        window = MainWindow(root)
        window.switch_tab("summary")
        assert window.notebook.index(window.notebook.select()) == 1

    def test_switch_tab_categories(self, root):
        """switch_tab('categories') should select the third tab."""
        window = MainWindow(root)
        window.switch_tab("categories")
        assert window.notebook.index(window.notebook.select()) == 2

    def test_switch_tab_invalid_name_does_nothing(self, root):
        """switch_tab with an invalid name should not raise or change tab."""
        window = MainWindow(root)
        current = window.notebook.index(window.notebook.select())
        window.switch_tab("nonexistent")
        assert window.notebook.index(window.notebook.select()) == current

    def test_placeholder_frames_are_ttk_frames(self, root):
        """Each tab should contain a ttk.Frame."""
        window = MainWindow(root)
        assert isinstance(window.transaction_entry_frame, ttk.Frame)
        assert isinstance(window.monthly_summary_frame, ttk.Frame)
        assert isinstance(window.category_management_frame, ttk.Frame)
