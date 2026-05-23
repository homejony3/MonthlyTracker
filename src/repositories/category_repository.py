"""Repository for category CRUD operations."""

from src.models.category import Category
from src.repositories.database_manager import DatabaseManager


class CategoryRepository:
    """CRUD operations for categories."""

    def __init__(self, db_manager: DatabaseManager):
        self._db_manager = db_manager

    def insert(self, name: str) -> int:
        """Insert a category, return its ID."""
        conn = self._db_manager.get_connection()
        cursor = conn.execute(
            "INSERT INTO categories (name, is_default) VALUES (?, 0)",
            (name,),
        )
        conn.commit()
        return cursor.lastrowid  # type: ignore[return-value]

    def delete(self, category_id: int) -> None:
        """Delete a category by ID."""
        conn = self._db_manager.get_connection()
        conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
        conn.commit()

    def find_all(self) -> list[Category]:
        """Return all categories sorted alphabetically."""
        conn = self._db_manager.get_connection()
        rows = conn.execute(
            "SELECT id, name, is_default FROM categories ORDER BY name COLLATE NOCASE"
        ).fetchall()
        return [
            Category(id=row["id"], name=row["name"], is_default=bool(row["is_default"]))
            for row in rows
        ]

    def find_by_name(self, name: str) -> Category | None:
        """Case-insensitive lookup by name."""
        conn = self._db_manager.get_connection()
        row = conn.execute(
            "SELECT id, name, is_default FROM categories WHERE name = ? COLLATE NOCASE",
            (name,),
        ).fetchone()
        if row is None:
            return None
        return Category(id=row["id"], name=row["name"], is_default=bool(row["is_default"]))

    def find_other_category(self) -> Category:
        """Return the 'Other' fallback category."""
        conn = self._db_manager.get_connection()
        row = conn.execute(
            "SELECT id, name, is_default FROM categories WHERE name = ? COLLATE NOCASE",
            ("Other",),
        ).fetchone()
        assert row is not None, "'Other' category must exist in the database"
        return Category(id=row["id"], name=row["name"], is_default=bool(row["is_default"]))
