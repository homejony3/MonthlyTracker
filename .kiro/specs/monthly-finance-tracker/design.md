# Design Document: Monthly Finance Tracker

## Overview

The Monthly Finance Tracker is a standalone desktop application built in Python that allows users to record income and expense transactions, view monthly summaries with category breakdowns, and export data to CSV. The application uses tkinter for the GUI (zero external dependencies, bundled with Python), SQLite for local data persistence, and is distributed as a single Windows executable via PyInstaller.

All monetary values, dates, and number formatting follow EU conventions (Euro €, DD/MM/YYYY, comma decimal separator, period thousands separator).

### Key Design Decisions

- **tkinter** chosen over alternatives (PyQt, wxPython) because it ships with Python's standard library, simplifying PyInstaller bundling and eliminating licensing concerns.
- **SQLite** chosen for persistence — single-file database, no server process, included in Python's standard library.
- **Single-file architecture** — the database file lives alongside the executable for portability.
- **MVC-inspired layering** — separating data access, business logic, and UI to keep the codebase maintainable.

## Architecture

The application follows a layered architecture with clear separation of concerns:

```mermaid
graph TD
    subgraph UI Layer
        A[MainWindow - tkinter]
        B[TransactionEntryFrame]
        C[MonthlySummaryFrame]
        D[CategoryManagementFrame]
    end

    subgraph Business Logic Layer
        E[TransactionService]
        F[CategoryService]
        G[SummaryService]
        H[ExportService]
        I[FormatUtils]
    end

    subgraph Data Access Layer
        J[DatabaseManager]
        K[TransactionRepository]
        L[CategoryRepository]
    end

    subgraph Storage
        M[(SQLite Database)]
    end

    A --> B
    A --> C
    A --> D
    B --> E
    C --> G
    D --> F
    C --> H
    E --> I
    G --> I
    H --> I
    E --> K
    F --> L
    G --> K
    G --> L
    K --> J
    L --> J
    J --> M
```

### Layer Responsibilities

| Layer | Responsibility |
|-------|---------------|
| **UI Layer** | User interaction, input collection, display formatting, navigation |
| **Business Logic Layer** | Validation, calculations, formatting, export generation |
| **Data Access Layer** | SQL queries, database connection management, schema creation |
| **Storage** | SQLite file on disk |

## Components and Interfaces

### UI Layer

#### MainWindow
The root tkinter window that hosts navigation and content frames.

```python
class MainWindow:
    """Root application window with tabbed navigation."""
    
    def __init__(self, root: tk.Tk):
        """Initialize main window with tabs for each section."""
        ...
    
    def switch_tab(self, tab_name: str) -> None:
        """Switch visible content frame. Tabs: 'entry', 'summary', 'categories'."""
        ...
```

#### TransactionEntryFrame
Form for adding/editing transactions.

```python
class TransactionEntryFrame:
    """Transaction entry/edit form."""
    
    def __init__(self, parent: tk.Frame, transaction_service: TransactionService):
        ...
    
    def submit_transaction(self) -> None:
        """Validate and submit the current form data."""
        ...
    
    def load_transaction(self, transaction: Transaction) -> None:
        """Populate form fields for editing an existing transaction."""
        ...
    
    def clear_form(self) -> None:
        """Reset all form fields to defaults."""
        ...
```

#### MonthlySummaryFrame
Displays monthly summary, transaction list, category breakdown, and export button.

```python
class MonthlySummaryFrame:
    """Monthly summary view with transaction list and category breakdown."""
    
    def __init__(self, parent: tk.Frame, summary_service: SummaryService, export_service: ExportService):
        ...
    
    def load_month(self, year: int, month: int) -> None:
        """Load and display summary for the given month."""
        ...
    
    def export_month(self) -> None:
        """Trigger CSV export for the currently displayed month."""
        ...
```

#### CategoryManagementFrame
Interface for creating and deleting categories.

```python
class CategoryManagementFrame:
    """Category CRUD interface."""
    
    def __init__(self, parent: tk.Frame, category_service: CategoryService):
        ...
    
    def add_category(self) -> None:
        """Validate and add a new category."""
        ...
    
    def delete_category(self, category_id: int) -> None:
        """Delete category with confirmation and reassignment logic."""
        ...
```

### Business Logic Layer

#### TransactionService

```python
@dataclass
class TransactionInput:
    date: str | None          # DD/MM/YYYY or None for today
    amount: str               # Raw user input (accepts comma or period decimal)
    category_id: int | None
    type: str                 # "income" or "expense"
    description: str          # Max 200 chars

class TransactionService:
    """Handles transaction validation and persistence orchestration."""
    
    def __init__(self, transaction_repo: TransactionRepository, category_repo: CategoryRepository):
        ...
    
    def add_transaction(self, input: TransactionInput) -> Result[Transaction, str]:
        """Validate input and persist a new transaction. Returns error message on failure."""
        ...
    
    def edit_transaction(self, transaction_id: int, input: TransactionInput) -> Result[Transaction, str]:
        """Validate and update an existing transaction."""
        ...
    
    def delete_transaction(self, transaction_id: int) -> bool:
        """Delete a transaction by ID. Returns success status."""
        ...
```

#### CategoryService

```python
class CategoryService:
    """Handles category validation and management."""
    
    def __init__(self, category_repo: CategoryRepository, transaction_repo: TransactionRepository):
        ...
    
    def create_category(self, name: str) -> Result[Category, str]:
        """Validate and create a new category. Returns error on duplicate or invalid name."""
        ...
    
    def delete_category(self, category_id: int, confirmed: bool = False) -> Result[None, str]:
        """Delete category. If has transactions and not confirmed, returns warning message."""
        ...
    
    def get_all_categories(self) -> list[Category]:
        """Return all categories sorted alphabetically."""
        ...
```

#### SummaryService

```python
@dataclass
class MonthlySummary:
    year: int
    month: int
    total_income: Decimal
    total_expenses: Decimal
    net_balance: Decimal
    transactions: list[Transaction]
    category_breakdown: list[CategoryBreakdown]

@dataclass
class CategoryBreakdown:
    category_name: str
    total_amount: Decimal
    percentage: Decimal  # Rounded to 1 decimal place

class SummaryService:
    """Computes monthly summaries and category breakdowns."""
    
    def __init__(self, transaction_repo: TransactionRepository, category_repo: CategoryRepository):
        ...
    
    def get_monthly_summary(self, year: int, month: int) -> MonthlySummary:
        """Compute full summary for a given month."""
        ...
```

#### ExportService

```python
class ExportService:
    """Generates CSV exports of monthly transaction data."""
    
    def __init__(self, transaction_repo: TransactionRepository):
        ...
    
    def export_month_to_csv(self, year: int, month: int, file_path: str) -> Result[None, str]:
        """Export transactions for a month to CSV with EU formatting.
        Uses semicolon delimiter, DD/MM/YYYY dates, comma decimal separator.
        Returns error if no transactions exist for the month.
        """
        ...
```

#### FormatUtils

```python
class FormatUtils:
    """EU formatting utilities for monetary values and dates."""
    
    @staticmethod
    def format_amount(value: Decimal) -> str:
        """Format decimal to EU string: 1.234,56 €"""
        ...
    
    @staticmethod
    def parse_amount(raw: str) -> Result[Decimal, str]:
        """Parse user input accepting comma or period as decimal separator.
        Validates range: 0.01 to 999,999,999.99.
        """
        ...
    
    @staticmethod
    def format_date(date: date) -> str:
        """Format date to DD/MM/YYYY."""
        ...
    
    @staticmethod
    def parse_date(raw: str) -> Result[date, str]:
        """Parse DD/MM/YYYY string to date object. Rejects other formats."""
        ...
    
    @staticmethod
    def format_amount_csv(value: Decimal) -> str:
        """Format decimal for CSV export: 1234,56 (no thousands separator, comma decimal)."""
        ...
```

### Data Access Layer

#### DatabaseManager

```python
class DatabaseManager:
    """Manages SQLite connection lifecycle and schema initialization."""
    
    def __init__(self, db_path: str):
        ...
    
    def initialize(self) -> None:
        """Create tables if they don't exist. Populate default categories."""
        ...
    
    def get_connection(self) -> sqlite3.Connection:
        """Return the active database connection."""
        ...
    
    def close(self) -> None:
        """Close the database connection."""
        ...
```

#### TransactionRepository

```python
class TransactionRepository:
    """CRUD operations for transactions."""
    
    def __init__(self, db_manager: DatabaseManager):
        ...
    
    def insert(self, transaction: Transaction) -> int:
        """Insert a transaction, return its ID."""
        ...
    
    def update(self, transaction: Transaction) -> None:
        """Update an existing transaction."""
        ...
    
    def delete(self, transaction_id: int) -> None:
        """Delete a transaction by ID."""
        ...
    
    def find_by_month(self, year: int, month: int) -> list[Transaction]:
        """Return all transactions for a given month, sorted by date descending."""
        ...
    
    def count_by_category(self, category_id: int) -> int:
        """Count transactions associated with a category."""
        ...
    
    def reassign_category(self, from_category_id: int, to_category_id: int) -> None:
        """Reassign all transactions from one category to another."""
        ...
```

#### CategoryRepository

```python
class CategoryRepository:
    """CRUD operations for categories."""
    
    def __init__(self, db_manager: DatabaseManager):
        ...
    
    def insert(self, name: str) -> int:
        """Insert a category, return its ID."""
        ...
    
    def delete(self, category_id: int) -> None:
        """Delete a category by ID."""
        ...
    
    def find_all(self) -> list[Category]:
        """Return all categories sorted alphabetically."""
        ...
    
    def find_by_name(self, name: str) -> Category | None:
        """Case-insensitive lookup by name."""
        ...
    
    def find_other_category(self) -> Category:
        """Return the 'Other' fallback category."""
        ...
```

## Data Models

### Domain Models

```python
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

@dataclass
class Transaction:
    id: int | None
    date: date
    amount: Decimal          # Always stored as positive value
    category_id: int
    type: str                # "income" or "expense"
    description: str         # 0-200 characters

@dataclass
class Category:
    id: int | None
    name: str                # 1-30 characters, letters/numbers/spaces/hyphens
    is_default: bool         # True for pre-seeded categories
```

### SQLite Schema

```sql
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    is_default INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,              -- Stored as ISO 8601: YYYY-MM-DD
    amount TEXT NOT NULL,            -- Stored as string to preserve Decimal precision
    category_id INTEGER NOT NULL,
    type TEXT NOT NULL CHECK(type IN ('income', 'expense')),
    description TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (category_id) REFERENCES categories(id)
);

CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(date);
CREATE INDEX IF NOT EXISTS idx_transactions_category ON transactions(category_id);
```

### Design Notes on Storage

- **Dates** are stored in ISO 8601 format (`YYYY-MM-DD`) for correct SQLite sorting and querying, but displayed in DD/MM/YYYY format in the UI and exports.
- **Amounts** are stored as text representations of `Decimal` values to avoid floating-point precision issues. The application converts to/from `Decimal` at the repository boundary.
- **Category uniqueness** is enforced at the database level with `COLLATE NOCASE`.

### Default Categories (seeded on first run)

| Name | is_default |
|------|-----------|
| Salary | 1 |
| Groceries | 1 |
| Rent | 1 |
| Utilities | 1 |
| Transport | 1 |
| Entertainment | 1 |
| Healthcare | 1 |
| Other | 1 |


## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Transaction persistence round-trip

*For any* valid transaction input (valid date, amount between 0.01 and 999,999,999.99, existing category, type in {income, expense}, description ≤ 200 chars), adding the transaction and then retrieving it by ID should return a transaction with identical date, amount, category_id, type, and description fields.

**Validates: Requirements 1.1**

### Property 2: Invalid amount rejection

*For any* string that is non-numeric, represents zero, represents a negative number, or represents a value exceeding 999,999,999.99, calling `parse_amount` should return an error result and no transaction should be created.

**Validates: Requirements 1.3**

### Property 3: Description length validation

*For any* string with length greater than 200 characters, submitting a transaction with that description should be rejected and the transaction list should remain unchanged.

**Validates: Requirements 1.5**

### Property 4: Monthly summary totals correctness

*For any* list of transactions in a given month, the computed monthly summary should satisfy: `total_income` equals the sum of all amounts where type is "income", `total_expenses` equals the sum of all amounts where type is "expense", and `net_balance` equals `total_income - total_expenses`.

**Validates: Requirements 2.1**

### Property 5: Transaction sort order

*For any* set of transactions within a month, retrieving them via the monthly summary should return them sorted by date in descending order (most recent first).

**Validates: Requirements 2.2**

### Property 6: Category name validation

*For any* string consisting of 1–30 characters from the set [a-zA-Z0-9 -], creating a category with that name should succeed. *For any* string that is empty, exceeds 30 characters, or contains characters outside [a-zA-Z0-9 -], creation should be rejected.

**Validates: Requirements 3.2**

### Property 7: Category duplicate detection (case-insensitive)

*For any* valid category name, after successfully creating a category with that name, attempting to create another category with any case-variant of the same name should be rejected with a duplicate error.

**Validates: Requirements 3.3**

### Property 8: Category deletion reassigns to Other

*For any* category that has associated transactions, after confirmed deletion of that category, all previously associated transactions should have their category_id updated to the "Other" category's ID, and the deleted category should no longer appear in the category list.

**Validates: Requirements 3.4**

### Property 9: Transaction edit round-trip

*For any* existing transaction and any valid set of new field values (valid date, valid amount, existing category, valid type, description ≤ 200 chars), editing the transaction with those values and then retrieving it should return the new values.

**Validates: Requirements 4.1**

### Property 10: Invalid edit preserves original

*For any* existing transaction, attempting to edit it with an invalid amount or without a category should leave the stored transaction unchanged (all original field values preserved).

**Validates: Requirements 4.2**

### Property 11: Transaction deletion updates summary

*For any* month containing at least one transaction, deleting a transaction from that month should result in the monthly summary's totals being recalculated without the deleted transaction's amount, and the transaction should no longer appear in the transaction list.

**Validates: Requirements 4.5**

### Property 12: Category breakdown correctness

*For any* set of expense transactions in a month across multiple categories, the category breakdown should: (a) include only categories that have at least one expense in that month, (b) show each category's total equal to the sum of its expense amounts, (c) show each category's percentage equal to `(category_total / total_expenses) * 100` rounded to 1 decimal place, and (d) be sorted by total amount in descending order.

**Validates: Requirements 6.1, 6.2**

### Property 13: Amount formatting EU convention

*For any* valid Decimal value, `format_amount` should produce a string that: ends with " €", uses a comma as the decimal separator with exactly two decimal places, uses periods as thousands separators for the integer part, and when parsed back (ignoring the € suffix) returns the original value.

**Validates: Requirements 7.3, 10.1, 10.2**

### Property 14: Date formatting round-trip

*For any* valid Python `date` object, formatting it with `format_date` and then parsing the result with `parse_date` should return the original date object.

**Validates: Requirements 10.3, 10.4**

### Property 15: Amount parsing accepts comma and period

*For any* valid Decimal value in the range [0.01, 999,999,999.99] with up to 2 decimal places, formatting it with a comma as decimal separator and parsing it should return the original value, AND formatting it with a period as decimal separator and parsing it should also return the original value.

**Validates: Requirements 10.6**

### Property 16: CSV export correctness

*For any* non-empty set of transactions in a month, exporting to CSV and parsing the result should yield: (a) a header row "Date;Type;Category;Amount;Description", (b) one data row per transaction sorted by date ascending, (c) dates in DD/MM/YYYY format, (d) amounts with comma decimal separator and two decimal places, and (e) semicolon-delimited fields.

**Validates: Requirements 9.1, 9.3, 10.5**

## Error Handling

### Error Categories and Strategies

| Error Type | Source | Strategy |
|-----------|--------|----------|
| Validation errors | User input (amounts, dates, categories, descriptions) | Display inline error message, preserve user input, allow correction |
| Database write failure | SQLite I/O | Display error dialog with failure reason, preserve input for retry |
| Database read failure on startup | Corrupt/locked file | Display error dialog, offer to create new database or choose alternative path |
| File permission error | Read-only directory | Display error with path info, prompt for alternative location |
| Export failure | File I/O during CSV write | Display error dialog, no partial file left on disk |

### Validation Error Messages

All validation errors are returned as `Result[T, str]` from service methods, where the error string is a user-friendly message:

- **Invalid amount**: "Invalid amount. Please enter a positive number up to 999.999.999,99."
- **Missing category**: "Please select a category."
- **Description too long**: "Description must be 200 characters or fewer."
- **Invalid date format**: "Please enter a date in DD/MM/YYYY format."
- **Duplicate category**: "A category with this name already exists."
- **Category name invalid**: "Category name must be 1–30 characters using letters, numbers, spaces, or hyphens."
- **Cannot delete Other**: "The 'Other' category cannot be deleted as it is the default fallback."

### Database Error Recovery

```python
class DatabaseError(Exception):
    """Raised when a database operation fails."""
    def __init__(self, operation: str, reason: str):
        self.operation = operation
        self.reason = reason
        super().__init__(f"Database {operation} failed: {reason}")
```

- On write failure: the UI catches `DatabaseError`, shows a dialog with the reason, and keeps the form populated so the user can retry.
- On startup read failure: the app shows a dialog with options to "Try Again", "Create New Database", or "Choose Different Location".
- All database operations use transactions (`BEGIN`/`COMMIT`/`ROLLBACK`) to ensure atomicity.

### Export Error Handling

- If the target file cannot be written (permissions, disk full), display an error and do not leave partial files.
- The export writes to a temporary file first, then moves it to the target path to avoid corruption.

## Testing Strategy

### Testing Framework

- **Unit tests**: `pytest` with `pytest-mock` for mocking
- **Property-based tests**: `hypothesis` library (Python's standard PBT library)
- **Coverage**: `pytest-cov` for coverage reporting

### Test Structure

```
tests/
├── unit/
│   ├── test_format_utils.py       # FormatUtils unit tests
│   ├── test_transaction_service.py # TransactionService logic
│   ├── test_category_service.py    # CategoryService logic
│   ├── test_summary_service.py     # SummaryService calculations
│   └── test_export_service.py      # ExportService CSV generation
├── property/
│   ├── test_format_properties.py   # Properties 13, 14, 15
│   ├── test_transaction_properties.py  # Properties 1, 2, 3, 5, 9, 10, 11
│   ├── test_category_properties.py     # Properties 6, 7, 8
│   ├── test_summary_properties.py      # Properties 4, 12
│   └── test_export_properties.py       # Property 16
├── integration/
│   ├── test_database_init.py      # Database creation, schema, defaults
│   └── test_persistence.py        # End-to-end persistence flows
└── conftest.py                    # Shared fixtures (in-memory SQLite, etc.)
```

### Property-Based Testing Configuration

- Library: `hypothesis` (Python)
- Minimum iterations: 100 per property (configured via `@settings(max_examples=100)`)
- Each property test is tagged with a comment referencing its design property:
  ```python
  # Feature: monthly-finance-tracker, Property 14: Date formatting round-trip
  @given(d=dates())
  @settings(max_examples=100)
  def test_date_format_round_trip(d):
      assert parse_date(format_date(d)) == d
  ```

### Unit Test Focus Areas

- Specific examples demonstrating correct behavior (e.g., formatting 1234.56 → "1.234,56 €")
- Edge cases: zero transactions in a month, single transaction, maximum amount
- Error conditions: database failures (mocked), invalid inputs at boundaries
- Integration points: service → repository interaction

### What Is NOT Property-Tested

- UI layout and navigation (tested manually + example-based)
- Database initialization and schema creation (smoke tests)
- PyInstaller packaging (build verification)
- Startup performance (manual timing)
- File dialog interactions (mocked in unit tests)
