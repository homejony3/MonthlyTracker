# Requirements Document

## Introduction

A personal monthly finance tracker application built in Python. The app provides a simple, clean UI for tracking income and expenses on a monthly basis. It stores data locally using SQLite (lightweight, no external dependencies) and is distributed as a standalone executable so users can run it without installing Python or any dependencies.

## Glossary

- **App**: The monthly finance tracker desktop application
- **Transaction**: A single financial record representing either income or an expense
- **Category**: A classification label for a transaction (e.g., "Groceries", "Salary", "Rent")
- **Monthly_Summary**: An aggregated view of income, expenses, and balance for a given month
- **Database**: The local SQLite file used to persist all financial data
- **Executable**: A standalone packaged binary that runs without requiring a Python installation
- **EU_Format**: The European formatting conventions used throughout the App, including Euro (€) currency symbol as suffix, comma as decimal separator, period as thousands separator, and DD/MM/YYYY date format

## Requirements

### Requirement 1: Add Transactions

**User Story:** As a user, I want to add income and expense transactions, so that I can record my financial activity.

#### Acceptance Criteria

1. WHEN the user submits a new transaction, THE App SHALL store the transaction with a date, amount, category, type (income or expense), and an optional description (maximum 200 characters), and SHALL display a confirmation that the transaction was saved
2. WHEN the user submits a transaction without a date, THE App SHALL default the date to the current date
3. IF the user submits a transaction with an invalid amount (non-numeric, zero, negative, or exceeding 999,999,999.99), THEN THE App SHALL display an error message indicating the amount is invalid and reject the transaction
4. IF the user submits a transaction without selecting a category, THEN THE App SHALL display an error message indicating a category is required and reject the transaction
5. IF the user submits a transaction with a description exceeding 200 characters, THEN THE App SHALL display an error message indicating the description is too long and reject the transaction

### Requirement 2: View Monthly Summary

**User Story:** As a user, I want to view a summary of my finances for any given month, so that I can understand my spending and income patterns.

#### Acceptance Criteria

1. WHEN the user selects a month, THE App SHALL display the total income, total expenses, and net balance (calculated as total income minus total expenses) for that month
2. WHEN the user selects a month, THE App SHALL display a list of all transactions for that month sorted by date (most recent first), showing each transaction's date, type, category, amount, and description
3. WHEN the user opens the app, THE App SHALL default to showing the current month's summary
4. IF the user selects a month that contains no transactions, THEN THE App SHALL display the summary with total income, total expenses, and net balance each as zero and an empty transaction list
5. THE App SHALL allow the user to select any month and year combination to view its summary

### Requirement 3: Manage Categories

**User Story:** As a user, I want to create and manage transaction categories, so that I can organize my finances in a way that makes sense to me.

#### Acceptance Criteria

1. THE App SHALL provide a set of default categories (Salary, Groceries, Rent, Utilities, Transport, Entertainment, Healthcare, Other)
2. WHEN the user creates a new category, THE App SHALL add the category to the available list, accepting names between 1 and 30 characters consisting of letters, numbers, spaces, and hyphens
3. WHEN the user attempts to create a category with a name that already exists (case-insensitive comparison), THE App SHALL display an error message indicating the name is already in use and reject the duplicate
4. IF the user attempts to delete a category that has associated transactions, THEN THE App SHALL warn the user and require confirmation before reassigning those transactions to "Other"
5. WHEN the user deletes a category that has no associated transactions, THE App SHALL remove the category from the available list immediately
6. IF the user attempts to delete the "Other" category, THEN THE App SHALL display an error message indicating that the default fallback category cannot be deleted

### Requirement 4: Edit and Delete Transactions

**User Story:** As a user, I want to edit or delete existing transactions, so that I can correct mistakes in my records.

#### Acceptance Criteria

1. WHEN the user edits a transaction, THE App SHALL allow modification of the date, amount, category, type, and description fields, and update the stored record with the new values
2. IF the user submits an edited transaction with an invalid amount (non-numeric or zero) or without a category, THEN THE App SHALL display an error message and reject the edit, preserving the original values
3. WHEN the user requests to delete a transaction, THE App SHALL prompt for confirmation before removing the record
4. IF the user cancels the delete confirmation, THEN THE App SHALL retain the transaction record unchanged
5. WHEN a transaction is deleted, THE App SHALL remove the record from the Database permanently and update the displayed monthly summary

### Requirement 5: Data Persistence with SQLite

**User Story:** As a user, I want my financial data to be saved automatically, so that I do not lose my records between sessions.

#### Acceptance Criteria

1. THE App SHALL store all data in a local SQLite database file
2. WHEN the user adds, edits, or deletes a transaction, THE App SHALL persist the change to the Database within 1 second of the user confirming the action
3. WHEN the app starts, THE App SHALL load existing data from the Database and display the current month's summary
4. IF the Database file does not exist on startup, THEN THE App SHALL create a new Database with the required tables for transactions and categories, and populate the default categories defined in Requirement 3
5. IF a Database write operation fails, THEN THE App SHALL display an error message indicating the failure reason and preserve the user's input so the operation can be retried
6. IF the Database file exists but cannot be read on startup, THEN THE App SHALL display an error message indicating the database is inaccessible and prompt the user to resolve the issue or create a new database

### Requirement 6: Monthly Expense Breakdown by Category

**User Story:** As a user, I want to see how my expenses are distributed across categories, so that I can identify where I spend the most.

#### Acceptance Criteria

1. WHEN the user views a monthly summary, THE App SHALL display a breakdown of expenses grouped by category showing each category's total amount and its percentage of total monthly expenses, rounded to 1 decimal place, sorted by amount descending (highest spending first)
2. WHEN a category has no expenses for the selected month, THE App SHALL omit that category from the breakdown
3. IF the selected month has no expenses recorded, THEN THE App SHALL display a message indicating no expense data is available for that month instead of showing an empty breakdown

### Requirement 7: Simple and Clean User Interface

**User Story:** As a user, I want a simple and clean interface, so that I can manage my finances without confusion.

#### Acceptance Criteria

1. THE App SHALL present a main window with labeled navigation elements for transaction entry, monthly summary, and category management, where each navigation element displays a text label identifying its section
2. THE App SHALL use a tabbed or sidebar layout to separate transaction entry, monthly summary, and category management, and SHALL visually indicate the currently active section
3. THE App SHALL display monetary values formatted with two decimal places and a Euro sign (€) suffix, using a comma as the decimal separator and a period as the thousands separator (e.g., 1.234,56 €), and SHALL display negative values with a minus sign prefix (e.g., -50,00 €)
4. WHEN the user switches between sections, THE App SHALL display the selected section within 1 second while keeping the navigation elements visible and accessible

### Requirement 8: Standalone Executable Distribution

**User Story:** As a user, I want to run the app as a standalone executable, so that I do not need to install Python or any dependencies.

#### Acceptance Criteria

1. THE App SHALL be packaged as a single standalone executable file using PyInstaller or a similar tool
2. WHEN the user launches the executable, THE App SHALL display the main window within 10 seconds without requiring any pre-installed runtime or libraries
3. THE App SHALL store the Database file in the same directory as the executable by default
4. IF the App cannot write to the Database file location on startup, THEN THE App SHALL display an error message indicating the path is not writable and prompt the user to choose an alternative location or run from a writable directory
5. THE App SHALL target Windows as the primary supported operating system for the standalone executable

### Requirement 9: Export Data

**User Story:** As a user, I want to export my financial data, so that I can use it in spreadsheets or share it with others.

#### Acceptance Criteria

1. WHEN the user requests an export for a selected month, THE App SHALL generate a CSV file containing all transactions for that month, sorted by date in ascending order, with dates formatted as DD/MM/YYYY and amounts as numeric values with two decimal places using a comma as the decimal separator
2. WHEN the user requests an export, THE App SHALL allow the user to choose the save location via a file dialog, and IF the user cancels the file dialog, THEN THE App SHALL abort the export without creating a file
3. THE App SHALL include headers (Date, Type, Category, Amount, Description) as the first row in the exported CSV file, using a semicolon (;) as the field delimiter to avoid conflicts with the comma decimal separator used in EU number formatting
4. IF the user requests an export for a month that contains no transactions, THEN THE App SHALL display a message indicating no data is available to export and SHALL NOT create a file

### Requirement 10: EU Localization

**User Story:** As a European user, I want the app to follow EU conventions for currency, dates, and number formatting, so that the financial data is presented in a familiar and correct format.

#### Acceptance Criteria

1. THE App SHALL use the Euro (€) as the currency symbol, displayed as a suffix after the numeric value with a space separator (e.g., 1.234,56 €)
2. THE App SHALL format numeric values using a comma as the decimal separator and a period as the thousands separator (e.g., 1.234,56 instead of 1,234.56)
3. THE App SHALL display dates in DD/MM/YYYY format throughout the user interface (e.g., 25/03/2025 instead of 03/25/2025)
4. WHEN the user enters a date manually, THE App SHALL accept dates in DD/MM/YYYY format and reject dates in other formats with an error message indicating the expected format
5. WHEN the user exports data to CSV, THE App SHALL format dates as DD/MM/YYYY and monetary amounts using the EU number format (comma as decimal separator) in the exported file
6. IF the user enters a monetary amount, THEN THE App SHALL accept input using either a comma or a period as the decimal separator and interpret the value correctly according to EU conventions
