"""Property-based tests for transaction operations."""

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from hypothesis.strategies import (
    dates,
    decimals,
    just,
    one_of,
    sampled_from,
    text,
)

from src.models.result import Err, Ok
from src.models.transaction import Transaction
from src.repositories.category_repository import CategoryRepository
from src.repositories.database_manager import DatabaseManager
from src.repositories.transaction_repository import TransactionRepository
from src.services.format_utils import FormatUtils
from src.services.summary_service import SummaryService
from src.services.transaction_service import TransactionInput, TransactionService


# --- Strategies ---

valid_amounts = decimals(
    min_value=Decimal("0.01"),
    max_value=Decimal("999999999.99"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

valid_types = sampled_from(["income", "expense"])

valid_descriptions = text(
    alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,!?-",
    min_size=0,
    max_size=200,
)

# Category IDs 1-8 correspond to the 8 default seeded categories
valid_category_ids = sampled_from([1, 2, 3, 4, 5, 6, 7, 8])


# --- Helpers ---


def _create_in_memory_db():
    """Create an in-memory DatabaseManager with seeded categories."""
    db_manager = DatabaseManager(":memory:")
    db_manager.initialize()
    return db_manager


def _create_in_memory_service():
    """Create a TransactionService backed by an in-memory SQLite database.

    Returns the service and a valid category_id for use in tests.
    """
    db_manager = _create_in_memory_db()
    transaction_repo = TransactionRepository(db_manager)
    category_repo = CategoryRepository(db_manager)
    service = TransactionService(transaction_repo, category_repo)

    # Get a valid category_id (e.g., "Other")
    other_cat = category_repo.find_other_category()
    return service, other_cat.id


def _get_category_ids(category_repo: CategoryRepository) -> list[int]:
    """Get all category IDs from the seeded database."""
    categories = category_repo.find_all()
    return [cat.id for cat in categories]


# Feature: monthly-finance-tracker, Property 1: Transaction persistence round-trip
class TestTransactionPersistenceRoundTrip:
    """Property 1: Transaction persistence round-trip.

    For any valid transaction input (valid date, amount between 0.01 and
    999,999,999.99, existing category, type in {income, expense}, description
    ≤ 200 chars), adding the transaction and then retrieving it by ID should
    return a transaction with identical date, amount, category_id, type, and
    description fields.

    **Validates: Requirements 1.1**
    """

    @given(
        d=dates(),
        amount=valid_amounts,
        txn_type=valid_types,
        desc=valid_descriptions,
    )
    @settings(max_examples=100)
    def test_add_then_retrieve_returns_identical_fields(
        self, d, amount, txn_type, desc
    ):
        """Adding a transaction and retrieving it returns identical field values."""
        # Set up fresh in-memory database for each test case
        db_manager = _create_in_memory_db()
        try:
            category_repo = CategoryRepository(db_manager)
            transaction_repo = TransactionRepository(db_manager)
            service = TransactionService(transaction_repo, category_repo)

            category_ids = _get_category_ids(category_repo)
            # Use the first category (all are valid seeded categories)
            category_id = category_ids[0]

            date_str = d.strftime("%d/%m/%Y")
            amount_str = str(amount)

            txn_input = TransactionInput(
                date=date_str,
                amount=amount_str,
                category_id=category_id,
                type=txn_type,
                description=desc,
            )

            # Add the transaction
            result = service.add_transaction(txn_input)
            assert isinstance(result, Ok), (
                f"Expected Ok result, got error: {result.error}"
            )

            added_transaction = result.value
            assert added_transaction.id is not None

            # Retrieve via find_by_month
            year = d.year
            month = d.month
            transactions = transaction_repo.find_by_month(year, month)

            # Find our transaction in the results
            matching = [t for t in transactions if t.id == added_transaction.id]
            assert len(matching) == 1, (
                f"Expected exactly 1 matching transaction, found {len(matching)}"
            )

            retrieved = matching[0]

            # Verify all fields match
            assert retrieved.date == d, (
                f"Date mismatch: expected {d}, got {retrieved.date}"
            )
            assert retrieved.amount == amount, (
                f"Amount mismatch: expected {amount}, got {retrieved.amount}"
            )
            assert retrieved.category_id == category_id, (
                f"Category mismatch: expected {category_id}, got {retrieved.category_id}"
            )
            assert retrieved.type == txn_type, (
                f"Type mismatch: expected {txn_type}, got {retrieved.type}"
            )
            assert retrieved.description == desc, (
                f"Description mismatch: expected '{desc}', got '{retrieved.description}'"
            )
        finally:
            db_manager.close()


# Feature: monthly-finance-tracker, Property 3: Description length validation
class TestDescriptionLengthValidation:
    """Property 3: Description length validation.

    For any string with length > 200, submitting a transaction with that
    description is rejected.

    **Validates: Requirements 1.5**
    """

    @given(description=text(min_size=201))
    @settings(max_examples=100)
    def test_long_description_is_rejected(self, description: str) -> None:
        """Submitting a transaction with description > 200 chars returns Err."""
        service, category_id = _create_in_memory_service()

        txn_input = TransactionInput(
            date=None,
            amount="100.00",
            category_id=category_id,
            type="expense",
            description=description,
        )

        result = service.add_transaction(txn_input)

        assert isinstance(result, Err), (
            f"Expected Err for description of length {len(description)}, got Ok"
        )
        assert "200" in result.error, (
            f"Expected error message to mention 200 char limit, got: {result.error}"
        )


# Feature: monthly-finance-tracker, Property 5: Transaction sort order
class TestTransactionSortOrder:
    """Property 5: Transaction sort order.

    **Validates: Requirements 2.2**

    Transactions in monthly summary are sorted by date descending.
    """

    @given(
        transactions=st.lists(
            st.builds(
                lambda day, amount, txn_type, desc: Transaction(
                    id=None,
                    date=date(2025, 1, day),
                    amount=amount,
                    category_id=1,
                    type=txn_type,
                    description=desc,
                ),
                day=st.integers(min_value=1, max_value=28),
                amount=st.decimals(
                    min_value=Decimal("0.01"),
                    max_value=Decimal("99999.99"),
                    places=2,
                    allow_nan=False,
                    allow_infinity=False,
                ),
                txn_type=st.sampled_from(["income", "expense"]),
                desc=st.text(
                    alphabet=st.characters(whitelist_categories=("L", "N", "Z")),
                    min_size=0,
                    max_size=50,
                ),
            ),
            min_size=2,
            max_size=20,
        ),
    )
    @settings(max_examples=100)
    def test_monthly_summary_transactions_sorted_by_date_descending(
        self, seeded_db, transactions
    ):
        """For any set of transactions within a month, retrieving them via the
        monthly summary should return them sorted by date in descending order
        (most recent first).

        **Validates: Requirements 2.2**
        """
        # Insert all generated transactions into the database
        for txn in transactions:
            seeded_db.execute(
                """INSERT INTO transactions (date, amount, category_id, type, description)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    txn.date.isoformat(),
                    str(txn.amount),
                    txn.category_id,
                    txn.type,
                    txn.description,
                ),
            )
        seeded_db.commit()

        # Set up the repository and service using the seeded database
        db_manager = MagicMock()
        db_manager.get_connection.return_value = seeded_db

        transaction_repo = TransactionRepository(db_manager)
        category_repo = CategoryRepository(db_manager)

        summary_service = SummaryService(transaction_repo, category_repo)

        # Get the monthly summary
        summary = summary_service.get_monthly_summary(2025, 1)

        # Verify transactions are sorted by date descending
        dates_list = [txn.date for txn in summary.transactions]
        for i in range(len(dates_list) - 1):
            assert dates_list[i] >= dates_list[i + 1], (
                f"Transactions not sorted by date descending: "
                f"{dates_list[i]} should be >= {dates_list[i + 1]} "
                f"(at positions {i} and {i + 1})"
            )

        # Clean up inserted transactions for hypothesis test isolation
        seeded_db.execute("DELETE FROM transactions")
        seeded_db.commit()


# Feature: monthly-finance-tracker, Property 9: Transaction edit round-trip
class TestTransactionEditRoundTrip:
    """Property 9: Transaction edit round-trip.

    For any existing transaction and valid new field values, editing and
    retrieving returns the new values.

    **Validates: Requirements 4.1**
    """

    @given(
        initial_date=dates(),
        initial_amount=valid_amounts,
        initial_category_id=valid_category_ids,
        initial_type=valid_types,
        initial_description=valid_descriptions,
        edit_date=dates(),
        edit_amount=valid_amounts,
        edit_category_id=valid_category_ids,
        edit_type=valid_types,
        edit_description=valid_descriptions,
    )
    @settings(max_examples=100)
    def test_edit_transaction_round_trip(
        self,
        initial_date,
        initial_amount,
        initial_category_id,
        initial_type,
        initial_description,
        edit_date,
        edit_amount,
        edit_category_id,
        edit_type,
        edit_description,
    ):
        """After editing a transaction with valid values, retrieving it returns the new values.

        **Validates: Requirements 4.1**
        """
        # Create a fresh in-memory service for each example
        db_manager = _create_in_memory_db()
        try:
            category_repo = CategoryRepository(db_manager)
            transaction_repo = TransactionRepository(db_manager)
            service = TransactionService(transaction_repo, category_repo)

            # Build and add the initial transaction
            initial_input = TransactionInput(
                date=FormatUtils.format_date(initial_date),
                amount=str(initial_amount),
                category_id=initial_category_id,
                type=initial_type,
                description=initial_description,
            )

            add_result = service.add_transaction(initial_input)
            assert isinstance(add_result, Ok), (
                f"Failed to add initial transaction: {add_result.error}"
            )
            txn_id = add_result.value.id

            # Build edit input with new valid values
            edit_input = TransactionInput(
                date=FormatUtils.format_date(edit_date),
                amount=str(edit_amount),
                category_id=edit_category_id,
                type=edit_type,
                description=edit_description,
            )

            # Edit the transaction
            edit_result = service.edit_transaction(txn_id, edit_input)
            assert isinstance(edit_result, Ok), (
                f"Failed to edit transaction: {edit_result.error}"
            )

            # Verify the returned transaction has the new values
            edited_txn = edit_result.value

            assert edited_txn.date == edit_date, (
                f"Date mismatch: expected {edit_date}, got {edited_txn.date}"
            )
            assert edited_txn.amount == edit_amount, (
                f"Amount mismatch: expected {edit_amount}, got {edited_txn.amount}"
            )
            assert edited_txn.category_id == edit_category_id, (
                f"Category mismatch: expected {edit_category_id}, got {edited_txn.category_id}"
            )
            assert edited_txn.type == edit_type, (
                f"Type mismatch: expected {edit_type}, got {edited_txn.type}"
            )
            assert edited_txn.description == edit_description, (
                f"Description mismatch: expected {edit_description!r}, got {edited_txn.description!r}"
            )
        finally:
            db_manager.close()


# --- Strategies for Property 10 ---

# Non-numeric strings that should be rejected as amounts
invalid_amount_strings = one_of(
    text(
        alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ!@#$%^&*()_+=[]{}|;:'\"<>?/\\",
        min_size=1,
        max_size=20,
    ),
    just("abc"),
    just("twelve"),
    just("1.2.3"),
    just("--5"),
    just(""),
    just("NaN"),
    just("inf"),
    just("1,2,3"),
    just("not a number"),
)


# Feature: monthly-finance-tracker, Property 10: Invalid edit preserves original
class TestInvalidEditPreservesOriginal:
    """Property 10: Invalid edit preserves original.

    For any existing transaction, editing with invalid amount (non-numeric strings)
    or missing category_id (None) leaves stored transaction unchanged.

    **Validates: Requirements 4.2**
    """

    @given(
        invalid_amount=invalid_amount_strings,
        desc=valid_descriptions,
    )
    @settings(max_examples=100)
    def test_invalid_amount_edit_preserves_original(self, invalid_amount, desc):
        """Editing with an invalid amount preserves the original transaction values."""
        db_manager = _create_in_memory_db()
        try:
            category_repo = CategoryRepository(db_manager)
            transaction_repo = TransactionRepository(db_manager)
            service = TransactionService(transaction_repo, category_repo)

            category_ids = _get_category_ids(category_repo)
            category_id = category_ids[0]

            # Add a valid transaction first
            valid_input = TransactionInput(
                date="15/01/2025",
                amount="100.50",
                category_id=category_id,
                type="expense",
                description="Original description",
            )
            add_result = service.add_transaction(valid_input)
            assert isinstance(add_result, Ok), (
                f"Failed to add transaction: {add_result.error}"
            )
            txn_id = add_result.value.id

            # Store expected original values
            original_date = date(2025, 1, 15)
            original_amount = Decimal("100.50")
            original_category_id = category_id
            original_type = "expense"
            original_description = "Original description"

            # Attempt to edit with invalid amount
            invalid_input = TransactionInput(
                date="20/01/2025",
                amount=invalid_amount,
                category_id=category_id,
                type="income",
                description=desc,
            )
            edit_result = service.edit_transaction(txn_id, invalid_input)

            # Edit should be rejected
            assert edit_result.is_error, (
                f"Edit with invalid amount '{invalid_amount}' should have been rejected"
            )

            # Retrieve and verify original values are preserved
            transactions = transaction_repo.find_by_month(2025, 1)
            stored = next((t for t in transactions if t.id == txn_id), None)
            assert stored is not None, "Transaction should still exist"
            assert stored.date == original_date
            assert stored.amount == original_amount
            assert stored.category_id == original_category_id
            assert stored.type == original_type
            assert stored.description == original_description
        finally:
            db_manager.close()

    @given(
        desc=valid_descriptions,
    )
    @settings(max_examples=100)
    def test_none_category_edit_preserves_original(self, desc):
        """Editing with None category_id preserves the original transaction values."""
        db_manager = _create_in_memory_db()
        try:
            category_repo = CategoryRepository(db_manager)
            transaction_repo = TransactionRepository(db_manager)
            service = TransactionService(transaction_repo, category_repo)

            category_ids = _get_category_ids(category_repo)
            category_id = category_ids[0]

            # Add a valid transaction first
            valid_input = TransactionInput(
                date="10/02/2025",
                amount="250.00",
                category_id=category_id,
                type="income",
                description="Original income",
            )
            add_result = service.add_transaction(valid_input)
            assert isinstance(add_result, Ok), (
                f"Failed to add transaction: {add_result.error}"
            )
            txn_id = add_result.value.id

            # Store expected original values
            original_date = date(2025, 2, 10)
            original_amount = Decimal("250.00")
            original_category_id = category_id
            original_type = "income"
            original_description = "Original income"

            # Attempt to edit with None category_id
            invalid_input = TransactionInput(
                date="15/02/2025",
                amount="300.00",
                category_id=None,
                type="expense",
                description=desc,
            )
            edit_result = service.edit_transaction(txn_id, invalid_input)

            # Edit should be rejected
            assert edit_result.is_error, (
                "Edit with None category_id should have been rejected"
            )

            # Retrieve and verify original values are preserved
            transactions = transaction_repo.find_by_month(2025, 2)
            stored = next((t for t in transactions if t.id == txn_id), None)
            assert stored is not None, "Transaction should still exist"
            assert stored.date == original_date
            assert stored.amount == original_amount
            assert stored.category_id == original_category_id
            assert stored.type == original_type
            assert stored.description == original_description
        finally:
            db_manager.close()


# Feature: monthly-finance-tracker, Property 11: Transaction deletion updates summary
class TestTransactionDeletionUpdatesSummary:
    """Property 11: Transaction deletion updates summary.

    **Validates: Requirements 4.5**

    After deleting a transaction, monthly summary totals are recalculated
    without it and it no longer appears in the list.
    """

    @given(
        transactions=st.lists(
            st.tuples(
                st.integers(min_value=1, max_value=28),
                st.decimals(
                    min_value=Decimal("0.01"),
                    max_value=Decimal("99999.99"),
                    places=2,
                    allow_nan=False,
                    allow_infinity=False,
                ),
                st.sampled_from(["income", "expense"]),
                st.text(
                    alphabet="abcdefghijklmnopqrstuvwxyz0123456789 ",
                    min_size=0,
                    max_size=50,
                ),
            ),
            min_size=2,
            max_size=15,
        ),
        delete_index=st.integers(min_value=0, max_value=100),
    )
    @settings(max_examples=100)
    def test_deletion_recalculates_summary_without_deleted_transaction(
        self, transactions, delete_index
    ):
        """After deleting a transaction, monthly summary totals are recalculated
        without it and it no longer appears in the list.

        **Validates: Requirements 4.5**
        """
        # Create a fresh in-memory database for each example
        db_manager = _create_in_memory_db()
        try:
            category_repo = CategoryRepository(db_manager)
            transaction_repo = TransactionRepository(db_manager)
            summary_service = SummaryService(transaction_repo, category_repo)

            # Get a valid category_id
            category_ids = _get_category_ids(category_repo)
            category_id = category_ids[0]

            # Constrain delete_index to valid range
            delete_index = delete_index % len(transactions)

            # Build and insert all transactions
            inserted_ids = []
            built_transactions = []
            for day, amount, txn_type, desc in transactions:
                txn = Transaction(
                    id=None,
                    date=date(2025, 1, day),
                    amount=amount,
                    category_id=category_id,
                    type=txn_type,
                    description=desc,
                )
                txn_id = transaction_repo.insert(txn)
                inserted_ids.append(txn_id)
                built_transactions.append(txn)

            # Identify the transaction to delete
            deleted_id = inserted_ids[delete_index]

            # Delete the transaction
            transaction_repo.delete(deleted_id)

            # Get the monthly summary after deletion
            summary = summary_service.get_monthly_summary(2025, 1)

            # Compute expected totals without the deleted transaction
            remaining_transactions = [
                t for i, t in enumerate(built_transactions) if i != delete_index
            ]
            expected_income = sum(
                (t.amount for t in remaining_transactions if t.type == "income"),
                Decimal("0"),
            )
            expected_expenses = sum(
                (t.amount for t in remaining_transactions if t.type == "expense"),
                Decimal("0"),
            )
            expected_balance = expected_income - expected_expenses

            # Verify totals are recalculated without the deleted transaction
            assert summary.total_income == expected_income, (
                f"Expected total_income={expected_income}, got {summary.total_income}"
            )
            assert summary.total_expenses == expected_expenses, (
                f"Expected total_expenses={expected_expenses}, got {summary.total_expenses}"
            )
            assert summary.net_balance == expected_balance, (
                f"Expected net_balance={expected_balance}, got {summary.net_balance}"
            )

            # Verify the deleted transaction no longer appears in the list
            summary_ids = [t.id for t in summary.transactions]
            assert deleted_id not in summary_ids, (
                f"Deleted transaction ID {deleted_id} still appears in summary"
            )

            # Verify the count of remaining transactions
            assert len(summary.transactions) == len(remaining_transactions), (
                f"Expected {len(remaining_transactions)} transactions in summary, "
                f"got {len(summary.transactions)}"
            )
        finally:
            db_manager.close()


# Feature: monthly-finance-tracker, Property 5: Transaction sort order
class TestTransactionSortOrder:
    """Property 5: Transaction sort order.

    For any set of transactions within a month, retrieving them via the monthly
    summary should return them sorted by date in descending order (most recent first).

    **Validates: Requirements 2.2**
    """

    @given(
        transactions=st.lists(
            st.builds(
                lambda day, amount, txn_type, desc: Transaction(
                    id=None,
                    date=date(2025, 1, day),
                    amount=amount,
                    category_id=1,
                    type=txn_type,
                    description=desc,
                ),
                day=st.integers(min_value=1, max_value=28),
                amount=st.decimals(
                    min_value=Decimal("0.01"),
                    max_value=Decimal("99999.99"),
                    places=2,
                    allow_nan=False,
                    allow_infinity=False,
                ),
                txn_type=st.sampled_from(["income", "expense"]),
                desc=st.text(
                    alphabet=st.characters(whitelist_categories=("L", "N", "Z")),
                    min_size=0,
                    max_size=50,
                ),
            ),
            min_size=2,
            max_size=20,
        ),
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.function_scoped_fixture])
    def test_monthly_summary_transactions_sorted_by_date_descending(
        self, seeded_db, transactions
    ):
        """For any set of transactions within a month, the monthly summary
        returns them sorted by date descending (most recent first).

        **Validates: Requirements 2.2**
        """
        # Insert all generated transactions into the database
        for txn in transactions:
            seeded_db.execute(
                """INSERT INTO transactions (date, amount, category_id, type, description)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    txn.date.isoformat(),
                    str(txn.amount),
                    txn.category_id,
                    txn.type,
                    txn.description,
                ),
            )
        seeded_db.commit()

        # Set up the repository and service using the seeded database
        db_manager = MagicMock()
        db_manager.get_connection.return_value = seeded_db

        transaction_repo = TransactionRepository(db_manager)
        category_repo = CategoryRepository(db_manager)
        summary_service = SummaryService(transaction_repo, category_repo)

        # Get the monthly summary
        summary = summary_service.get_monthly_summary(2025, 1)

        # Verify transactions are sorted by date descending
        dates_list = [txn.date for txn in summary.transactions]
        for i in range(len(dates_list) - 1):
            assert dates_list[i] >= dates_list[i + 1], (
                f"Transactions not sorted by date descending: "
                f"{dates_list[i]} should be >= {dates_list[i + 1]} "
                f"(at positions {i} and {i + 1})"
            )

        # Clean up inserted transactions for hypothesis test isolation
        seeded_db.execute("DELETE FROM transactions")
        seeded_db.commit()


# Feature: monthly-finance-tracker, Property 2: Invalid amount rejection
class TestInvalidAmountRejection:
    """Property 2: Invalid amount rejection.

    For any non-numeric, zero, negative, or >999,999,999.99 string,
    parse_amount returns error and no transaction is created.

    **Validates: Requirements 1.3**
    """

    @given(value=text(min_size=1).filter(lambda s: any(c.isalpha() for c in s)))
    @settings(max_examples=100)
    def test_non_numeric_strings_are_rejected(self, value: str) -> None:
        """Non-numeric strings (containing letters) are rejected by parse_amount."""
        result = FormatUtils.parse_amount(value)
        assert isinstance(result, Err), (
            f"Expected Err for non-numeric input '{value}', got Ok({result.value})"
        )

    @given(value=sampled_from(["0", "0,00", "0.00", "0,0", "0.0", "00", "000,00"]))
    @settings(max_examples=100)
    def test_zero_amounts_are_rejected(self, value: str) -> None:
        """Zero amounts in various formats are rejected by parse_amount."""
        result = FormatUtils.parse_amount(value)
        assert isinstance(result, Err), (
            f"Expected Err for zero amount '{value}', got Ok({result.value})"
        )

    @given(
        value=one_of(
            st.integers(min_value=1, max_value=999999).map(lambda x: f"-{x}"),
            st.integers(min_value=1, max_value=99).map(lambda x: f"-{x},50"),
            st.integers(min_value=1, max_value=99).map(lambda x: f"-{x}.50"),
            just("-1"),
            just("-100,50"),
            just("-0,01"),
        )
    )
    @settings(max_examples=100)
    def test_negative_amounts_are_rejected(self, value: str) -> None:
        """Negative amounts are rejected by parse_amount."""
        result = FormatUtils.parse_amount(value)
        assert isinstance(result, Err), (
            f"Expected Err for negative amount '{value}', got Ok({result.value})"
        )

    @given(
        value=one_of(
            # Values exceeding 999,999,999.99 with period decimal
            st.floats(
                min_value=1000000000.0,
                max_value=9999999999.0,
                allow_nan=False,
                allow_infinity=False,
            ).map(lambda x: f"{x:.2f}"),
            # Values exceeding max with comma decimal
            st.integers(min_value=1000000000, max_value=9999999999).map(
                lambda x: f"{x},00"
            ),
            # Plain integers exceeding max
            st.integers(min_value=1000000000, max_value=9999999999).map(str),
        )
    )
    @settings(max_examples=100)
    def test_amounts_exceeding_max_are_rejected(self, value: str) -> None:
        """Amounts exceeding 999,999,999.99 are rejected by parse_amount."""
        result = FormatUtils.parse_amount(value)
        assert isinstance(result, Err), (
            f"Expected Err for amount exceeding max '{value}', got Ok({result.value})"
        )
