# Implementation Plan: Monthly Finance Tracker

## Overview

A layered Python desktop application using tkinter for UI, SQLite for persistence, and EU formatting conventions throughout. Implementation proceeds bottom-up: data models and utilities first, then repositories, services, UI frames, and finally integration wiring and packaging.

## Tasks

- [x] 1. Set up project structure, data models, and database layer
  - [x] 1.1 Create project directory structure and data models
    - Create the following directory structure: `src/`, `src/models/`, `src/repositories/`, `src/services/`, `src/ui/`, `tests/`, `tests/unit/`, `tests/property/`, `tests/integration/`
    - Create `src/models/transaction.py` with the `Transaction` dataclass (id, date, amount as Decimal, category_id, type, description)
    - Create `src/models/category.py` with the `Category` dataclass (id, name, is_default)
    - Create `src/models/result.py` with a generic `Result[T, E]` type for success/error returns
    - Create `src/models/__init__.py` exporting all models
    - _Requirements: 1.1, 5.1_

  - [x] 1.2 Implement DatabaseManager with schema initialization
    - Create `src/repositories/database_manager.py` with the `DatabaseManager` class
    - Implement `initialize()` to create `categories` and `transactions` tables with the schema from the design (COLLATE NOCASE on category name, CHECK constraint on type, indexes on date and category_id)
    - Implement default category seeding (Salary, Groceries, Rent, Utilities, Transport, Entertainment, Healthcare, Other) with `is_default = 1`
    - Implement `get_connection()` and `close()` methods
    - Store dates as ISO 8601 (YYYY-MM-DD) and amounts as text for Decimal precision
    - Handle database file creation if it doesn't exist, and raise `DatabaseError` if the file is inaccessible
    - _Requirements: 5.1, 5.4, 5.6, 3.1_

  - [x] 1.3 Implement CategoryRepository
    - Create `src/repositories/category_repository.py` with the `CategoryRepository` class
    - Implement `insert(name) -> int`, `delete(category_id)`, `find_all() -> list[Category]`, `find_by_name(name) -> Category | None` (case-insensitive), and `find_other_category() -> Category`
    - All queries use parameterized SQL
    - _Requirements: 3.1, 3.2, 3.3, 3.5_

  - [x] 1.4 Implement TransactionRepository
    - Create `src/repositories/transaction_repository.py` with the `TransactionRepository` class
    - Implement `insert(transaction) -> int`, `update(transaction)`, `delete(transaction_id)`, `find_by_month(year, month) -> list[Transaction]` (sorted by date descending), `count_by_category(category_id) -> int`, `reassign_category(from_id, to_id)`
    - Convert between Decimal and text at the repository boundary
    - _Requirements: 1.1, 4.1, 4.5, 3.4_

  - [x] 1.5 Write integration tests for database initialization
    - Test that `DatabaseManager.initialize()` creates tables and seeds default categories
    - Test that calling initialize on an existing database is idempotent
    - Create `tests/integration/test_database_init.py`
    - _Requirements: 5.4, 3.1_

- [x] 2. Implement FormatUtils (EU formatting)
  - [x] 2.1 Implement FormatUtils class
    - Create `src/services/format_utils.py` with the `FormatUtils` class
    - Implement `format_amount(value: Decimal) -> str` producing EU format (e.g., `1.234,56 €`) with period thousands separator, comma decimal separator, two decimal places, and € suffix with space
    - Implement `parse_amount(raw: str) -> Result[Decimal, str]` accepting both comma and period as decimal separator, validating range 0.01–999,999,999.99
    - Implement `format_date(date) -> str` producing DD/MM/YYYY
    - Implement `parse_date(raw: str) -> Result[date, str]` parsing DD/MM/YYYY, rejecting other formats
    - Implement `format_amount_csv(value: Decimal) -> str` producing comma-decimal format without thousands separator (e.g., `1234,56`)
    - Handle negative values with minus prefix for display (e.g., `-50,00 €`)
    - _Requirements: 7.3, 10.1, 10.2, 10.3, 10.4, 10.5, 10.6_

  - [x] 2.2 Write property test for amount formatting round-trip (Property 13)
    - **Property 13: Amount formatting EU convention**
    - For any valid Decimal value, `format_amount` produces a string ending with " €", uses comma decimal separator with two decimal places, uses period thousands separators, and parsing back returns the original value
    - Create `tests/property/test_format_properties.py`
    - **Validates: Requirements 7.3, 10.1, 10.2**

  - [x] 2.3 Write property test for date formatting round-trip (Property 14)
    - **Property 14: Date formatting round-trip**
    - For any valid Python date object, `format_date` followed by `parse_date` returns the original date
    - Add to `tests/property/test_format_properties.py`
    - **Validates: Requirements 10.3, 10.4**

  - [x] 2.4 Write property test for amount parsing accepts comma and period (Property 15)
    - **Property 15: Amount parsing accepts comma and period**
    - For any valid Decimal in range [0.01, 999,999,999.99] with up to 2 decimal places, formatting with comma decimal and parsing returns original, and formatting with period decimal and parsing also returns original
    - Add to `tests/property/test_format_properties.py`
    - **Validates: Requirements 10.6**

  - [x] 2.5 Write unit tests for FormatUtils edge cases
    - Test specific examples: 0.01, 999999999.99, 1234.56, negative values
    - Test invalid inputs: empty string, letters, zero, negative, exceeding max
    - Test date edge cases: leap year dates, end-of-month dates
    - Create `tests/unit/test_format_utils.py`
    - _Requirements: 10.1, 10.2, 10.3, 10.6_

- [x] 3. Checkpoint - Ensure data layer and formatting tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 4. Implement business logic services
  - [x] 4.1 Implement TransactionService
    - Create `src/services/transaction_service.py` with the `TransactionService` class
    - Implement `add_transaction(input: TransactionInput) -> Result[Transaction, str]` with validation: valid date (DD/MM/YYYY or None for today), valid amount (via FormatUtils.parse_amount), category must exist, type must be "income" or "expense", description ≤ 200 chars
    - Implement `edit_transaction(transaction_id, input) -> Result[Transaction, str]` with same validation, preserving original on failure
    - Implement `delete_transaction(transaction_id) -> bool`
    - Default date to today when None is provided
    - Wrap database operations in try/except to raise user-friendly errors on failure
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 4.1, 4.2, 4.5, 5.2, 5.5_

  - [x] 4.2 Write property test for transaction persistence round-trip (Property 1)
    - **Property 1: Transaction persistence round-trip**
    - For any valid transaction input, adding and then retrieving by ID returns identical field values
    - Create `tests/property/test_transaction_properties.py`
    - **Validates: Requirements 1.1**

  - [x] 4.3 Write property test for invalid amount rejection (Property 2)
    - **Property 2: Invalid amount rejection**
    - For any non-numeric, zero, negative, or >999,999,999.99 string, `parse_amount` returns error and no transaction is created
    - Add to `tests/property/test_transaction_properties.py`
    - **Validates: Requirements 1.3**

  - [x] 4.4 Write property test for description length validation (Property 3)
    - **Property 3: Description length validation**
    - For any string with length > 200, submitting a transaction with that description is rejected
    - Add to `tests/property/test_transaction_properties.py`
    - **Validates: Requirements 1.5**

  - [x] 4.5 Write property test for transaction edit round-trip (Property 9)
    - **Property 9: Transaction edit round-trip**
    - For any existing transaction and valid new field values, editing and retrieving returns the new values
    - Add to `tests/property/test_transaction_properties.py`
    - **Validates: Requirements 4.1**

  - [x] 4.6 Write property test for invalid edit preserves original (Property 10)
    - **Property 10: Invalid edit preserves original**
    - For any existing transaction, editing with invalid amount or missing category leaves stored transaction unchanged
    - Add to `tests/property/test_transaction_properties.py`
    - **Validates: Requirements 4.2**

  - [x] 4.7 Implement CategoryService
    - Create `src/services/category_service.py` with the `CategoryService` class
    - Implement `create_category(name) -> Result[Category, str]` with validation: 1–30 chars, only letters/numbers/spaces/hyphens, case-insensitive duplicate check
    - Implement `delete_category(category_id, confirmed) -> Result[None, str]`: reject if "Other", warn if has transactions and not confirmed, reassign transactions to "Other" on confirmed delete, remove immediately if no transactions
    - Implement `get_all_categories() -> list[Category]` sorted alphabetically
    - _Requirements: 3.2, 3.3, 3.4, 3.5, 3.6_

  - [x] 4.8 Write property test for category name validation (Property 6)
    - **Property 6: Category name validation**
    - Valid names (1–30 chars from [a-zA-Z0-9 -]) succeed; empty, >30 chars, or invalid chars are rejected
    - Create `tests/property/test_category_properties.py`
    - **Validates: Requirements 3.2**

  - [x] 4.9 Write property test for category duplicate detection (Property 7)
    - **Property 7: Category duplicate detection (case-insensitive)**
    - After creating a category, creating another with any case-variant of the same name is rejected
    - Add to `tests/property/test_category_properties.py`
    - **Validates: Requirements 3.3**

  - [x] 4.10 Write property test for category deletion reassignment (Property 8)
    - **Property 8: Category deletion reassigns to Other**
    - After confirmed deletion of a category with transactions, all its transactions have category_id updated to "Other"
    - Add to `tests/property/test_category_properties.py`
    - **Validates: Requirements 3.4**

  - [x] 4.11 Implement SummaryService
    - Create `src/services/summary_service.py` with the `SummaryService` class
    - Implement `get_monthly_summary(year, month) -> MonthlySummary` computing total_income, total_expenses, net_balance, transaction list (sorted by date descending), and category breakdown
    - Category breakdown: group expenses by category, compute each category's total and percentage of total expenses (rounded to 1 decimal), sorted by amount descending, omit categories with zero expenses
    - Return zeros and empty lists for months with no transactions
    - _Requirements: 2.1, 2.2, 2.4, 6.1, 6.2, 6.3_

  - [x] 4.12 Write property test for monthly summary totals (Property 4)
    - **Property 4: Monthly summary totals correctness**
    - For any list of transactions in a month, total_income = sum of income amounts, total_expenses = sum of expense amounts, net_balance = total_income - total_expenses
    - Create `tests/property/test_summary_properties.py`
    - **Validates: Requirements 2.1**

  - [x] 4.13 Write property test for transaction sort order (Property 5)
    - **Property 5: Transaction sort order**
    - Transactions in monthly summary are sorted by date descending
    - Add to `tests/property/test_transaction_properties.py`
    - **Validates: Requirements 2.2**

  - [x] 4.14 Write property test for category breakdown correctness (Property 12)
    - **Property 12: Category breakdown correctness**
    - Breakdown includes only categories with expenses, totals match sum of expenses per category, percentages = (category_total / total_expenses) * 100 rounded to 1 decimal, sorted by amount descending
    - Add to `tests/property/test_summary_properties.py`
    - **Validates: Requirements 6.1, 6.2**

  - [x] 4.15 Write property test for transaction deletion updates summary (Property 11)
    - **Property 11: Transaction deletion updates summary**
    - After deleting a transaction, monthly summary totals are recalculated without it and it no longer appears in the list
    - Add to `tests/property/test_transaction_properties.py`
    - **Validates: Requirements 4.5**

  - [x] 4.16 Implement ExportService
    - Create `src/services/export_service.py` with the `ExportService` class
    - Implement `export_month_to_csv(year, month, file_path) -> Result[None, str]`
    - Generate CSV with semicolon delimiter, header row "Date;Type;Category;Amount;Description"
    - Sort transactions by date ascending, format dates as DD/MM/YYYY, amounts with comma decimal separator (no thousands separator)
    - Return error if no transactions exist for the month
    - Write to temporary file first, then move to target path to avoid corruption
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 10.5_

  - [x] 4.17 Write property test for CSV export correctness (Property 16)
    - **Property 16: CSV export correctness**
    - For any non-empty set of transactions, exported CSV has correct header, one row per transaction sorted by date ascending, DD/MM/YYYY dates, comma decimal amounts, semicolon delimiters
    - Create `tests/property/test_export_properties.py`
    - **Validates: Requirements 9.1, 9.3, 10.5**

  - [x] 4.18 Write unit tests for services
    - Create `tests/unit/test_transaction_service.py` — test validation edge cases, default date behavior, database error handling
    - Create `tests/unit/test_category_service.py` — test "Other" deletion rejection, reassignment flow, duplicate detection
    - Create `tests/unit/test_summary_service.py` — test empty month, single transaction, multiple categories
    - Create `tests/unit/test_export_service.py` — test empty month rejection, file write, correct formatting
    - _Requirements: 1.2, 1.3, 1.4, 1.5, 3.4, 3.6, 5.5, 6.3, 9.4_

- [x] 5. Checkpoint - Ensure all business logic tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 6. Implement UI layer
  - [x] 6.1 Implement MainWindow with tabbed navigation
    - Create `src/ui/main_window.py` with the `MainWindow` class
    - Use `ttk.Notebook` for tabbed layout with three tabs: "Transaction Entry", "Monthly Summary", "Category Management"
    - Each tab displays a text label identifying its section
    - Visually indicate the currently active tab (handled by ttk.Notebook default behavior)
    - Set window title, minimum size, and configure root tk.Tk instance
    - _Requirements: 7.1, 7.2, 7.4_

  - [x] 6.2 Implement TransactionEntryFrame
    - Create `src/ui/transaction_entry_frame.py` with the `TransactionEntryFrame` class
    - Build form with fields: date (text entry, DD/MM/YYYY, defaults to today), amount (text entry), category (dropdown from CategoryService), type (radio buttons: income/expense), description (text entry, max 200 chars)
    - Implement `submit_transaction()` calling TransactionService.add_transaction, displaying confirmation on success or inline error on failure
    - Implement `load_transaction(transaction)` to populate form for editing
    - Implement `clear_form()` to reset all fields
    - Preserve user input on validation failure so they can correct and retry
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 5.5, 10.4, 10.6_

  - [x] 6.3 Implement MonthlySummaryFrame
    - Create `src/ui/monthly_summary_frame.py` with the `MonthlySummaryFrame` class
    - Add month/year selector (dropdowns or spinboxes), default to current month on load
    - Display total income, total expenses, and net balance formatted with EU conventions
    - Display transaction list in a Treeview widget (columns: Date, Type, Category, Amount, Description), sorted by date descending
    - Display category breakdown section showing each category's total and percentage, sorted by amount descending
    - Show "No expense data available" message when no expenses exist for the month
    - Add Edit and Delete buttons for selected transactions (Edit loads TransactionEntryFrame, Delete prompts confirmation)
    - Add Export button triggering CSV export with file dialog
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 4.3, 4.4, 4.5, 6.1, 6.2, 6.3, 7.3, 9.2_

  - [x] 6.4 Implement CategoryManagementFrame
    - Create `src/ui/category_management_frame.py` with the `CategoryManagementFrame` class
    - Display list of all categories with indication of default categories
    - Add form for creating new categories (text entry + Add button)
    - Add Delete button per category, calling CategoryService.delete_category
    - Show confirmation dialog when deleting a category with transactions (warn about reassignment to "Other")
    - Show error when attempting to delete "Other" category
    - Display inline validation errors for invalid category names or duplicates
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6_

  - [x] 6.5 Write unit tests for UI validation logic
    - Test that form validation calls service methods correctly (mock services)
    - Test that error messages are displayed for invalid inputs
    - Test month selector defaults to current month
    - Create `tests/unit/test_ui_validation.py`
    - _Requirements: 7.1, 7.2, 7.3_

- [x] 7. Checkpoint - Ensure UI integrates correctly with services
  - Ensure all tests pass, ask the user if questions arise.

- [x] 8. Application entry point and integration
  - [x] 8.1 Create application entry point and wire all components
    - Create `src/app.py` as the main entry point
    - Instantiate `DatabaseManager` with path relative to executable location (same directory as the .exe or script)
    - Call `DatabaseManager.initialize()` on startup
    - Instantiate all repositories, services, and UI frames with proper dependency injection
    - Handle startup errors: if database is inaccessible, show error dialog with options (retry, create new, choose location)
    - If directory is not writable, prompt user for alternative location via file dialog
    - Load current month's summary on startup
    - _Requirements: 5.3, 5.4, 5.6, 8.3, 8.4_

  - [x] 8.2 Write integration tests for end-to-end persistence flows
    - Test full flow: add transaction → verify in summary → edit → verify changes → delete → verify removal
    - Test category lifecycle: create → use in transaction → delete with reassignment → verify
    - Test export flow: add transactions → export → verify CSV content
    - Create `tests/integration/test_persistence.py`
    - _Requirements: 5.2, 5.3_

  - [x] 8.3 Create pytest configuration and shared fixtures
    - Create `tests/conftest.py` with shared fixtures: in-memory SQLite database, pre-seeded categories, sample transactions
    - Create `pytest.ini` or `pyproject.toml` with pytest configuration (test paths, markers)
    - Create `requirements-dev.txt` with test dependencies: pytest, pytest-mock, hypothesis, pytest-cov
    - Configure hypothesis settings: `max_examples=100` as default profile
    - _Requirements: 5.1_

- [x] 9. PyInstaller packaging
  - [x] 9.1 Configure PyInstaller for standalone executable
    - Create `build.spec` or `pyproject.toml` PyInstaller configuration for single-file Windows executable
    - Configure to include all necessary tkinter and SQLite dependencies
    - Set executable name and icon (if available)
    - Create `build.py` or document build command: `pyinstaller --onefile --windowed src/app.py`
    - Verify the executable starts and displays the main window
    - _Requirements: 8.1, 8.2, 8.3, 8.5_

- [x] 10. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate universal correctness properties from the design document
- Unit tests validate specific examples and edge cases
- The application uses Python's `decimal.Decimal` throughout to avoid floating-point precision issues with monetary values
- All database operations use parameterized queries to prevent SQL injection
- Dates are stored as ISO 8601 internally but displayed/exported as DD/MM/YYYY

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "8.3"] },
    { "id": 1, "tasks": ["1.2"] },
    { "id": 2, "tasks": ["1.3", "1.4", "2.1"] },
    { "id": 3, "tasks": ["1.5", "2.2", "2.3", "2.4", "2.5"] },
    { "id": 4, "tasks": ["4.1", "4.7", "4.11", "4.16"] },
    { "id": 5, "tasks": ["4.2", "4.3", "4.4", "4.5", "4.6", "4.8", "4.9", "4.10", "4.12", "4.13", "4.14", "4.15", "4.17", "4.18"] },
    { "id": 6, "tasks": ["6.1"] },
    { "id": 7, "tasks": ["6.2", "6.3", "6.4"] },
    { "id": 8, "tasks": ["6.5"] },
    { "id": 9, "tasks": ["8.1"] },
    { "id": 10, "tasks": ["8.2"] },
    { "id": 11, "tasks": ["9.1"] }
  ]
}
```
