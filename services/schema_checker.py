"""Schema drift detection service for DataDriftMonitor.

Detects structural changes between reference and current dataset schemas:
- Added columns (present in current but not in reference)
- Removed columns (present in reference but not in current)
- Type changes (column dtype changed)
- Nullability changes (column nullability changed)
"""

from __future__ import annotations

from typing import Any


class SchemaChecker:
    """Detects schema changes between reference and current datasets."""

    def detect_changes(
        self,
        ref_columns: list[dict[str, Any]],
        cur_columns: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Detect all schema changes between reference and current columns.

        Args:
            ref_columns: List of column defs from reference dataset.
            cur_columns: List of column defs from current dataset.

        Returns:
            List of change dicts with keys: change_type, column_name,
            ref_value, cur_value, description.
        """
        changes = []

        ref_map = {col["name"]: col for col in ref_columns}
        cur_map = {col["name"]: col for col in cur_columns}

        ref_names = set(ref_map.keys())
        cur_names = set(cur_map.keys())

        # Detect added columns
        added = cur_names - ref_names
        for col_name in sorted(added):
            col = cur_map[col_name]
            changes.append({
                "change_type": "added",
                "column_name": col_name,
                "ref_value": None,
                "cur_value": col.get("dtype", "unknown"),
                "description": (
                    f"Column '{col_name}' was added in current dataset "
                    f"with type '{col.get('dtype', 'unknown')}'"
                ),
            })

        # Detect removed columns
        removed = ref_names - cur_names
        for col_name in sorted(removed):
            col = ref_map[col_name]
            changes.append({
                "change_type": "removed",
                "column_name": col_name,
                "ref_value": col.get("dtype", "unknown"),
                "cur_value": None,
                "description": (
                    f"Column '{col_name}' was removed from current dataset "
                    f"(was type '{col.get('dtype', 'unknown')}')"
                ),
            })

        # Detect type and nullability changes in common columns
        common = ref_names & cur_names
        for col_name in sorted(common):
            ref_col = ref_map[col_name]
            cur_col = cur_map[col_name]

            # Type change
            ref_dtype = ref_col.get("dtype", "unknown")
            cur_dtype = cur_col.get("dtype", "unknown")
            if ref_dtype != cur_dtype:
                changes.append({
                    "change_type": "type_changed",
                    "column_name": col_name,
                    "ref_value": ref_dtype,
                    "cur_value": cur_dtype,
                    "description": (
                        f"Column '{col_name}' type changed from "
                        f"'{ref_dtype}' to '{cur_dtype}'"
                    ),
                })

            # Nullability change
            ref_nullable = ref_col.get("nullable", True)
            cur_nullable = cur_col.get("nullable", True)
            if ref_nullable != cur_nullable:
                changes.append({
                    "change_type": "nullability_changed",
                    "column_name": col_name,
                    "ref_value": str(ref_nullable),
                    "cur_value": str(cur_nullable),
                    "description": (
                        f"Column '{col_name}' nullability changed from "
                        f"{ref_nullable} to {cur_nullable}"
                    ),
                })

        return changes

    def summarize_changes(self, changes: list[dict[str, Any]]) -> str:
        """Generate a human-readable summary of schema changes."""
        if not changes:
            return "No schema changes detected."

        added = [c for c in changes if c["change_type"] == "added"]
        removed = [c for c in changes if c["change_type"] == "removed"]
        type_changed = [c for c in changes if c["change_type"] == "type_changed"]
        null_changed = [c for c in changes if c["change_type"] == "nullability_changed"]

        parts = []
        if added:
            names = ", ".join(c["column_name"] for c in added)
            parts.append(f"Added columns: {names}")
        if removed:
            names = ", ".join(c["column_name"] for c in removed)
            parts.append(f"Removed columns: {names}")
        if type_changed:
            items = [
                f"{c['column_name']} ({c['ref_value']} -> {c['cur_value']})"
                for c in type_changed
            ]
            parts.append(f"Type changes: {', '.join(items)}")
        if null_changed:
            items = [
                f"{c['column_name']} ({c['ref_value']} -> {c['cur_value']})"
                for c in null_changed
            ]
            parts.append(f"Nullability changes: {', '.join(items)}")

        return "; ".join(parts)

    def get_compatibility_score(
        self,
        ref_columns: list[dict[str, Any]],
        cur_columns: list[dict[str, Any]],
    ) -> float:
        """Compute a schema compatibility score (0.0 to 1.0).

        1.0 means identical schemas, lower means more changes.
        """
        changes = self.detect_changes(ref_columns, cur_columns)
        if not changes:
            return 1.0

        ref_count = len(ref_columns)
        cur_count = len(cur_columns)
        total_cols = max(ref_count, cur_count, 1)

        # Weight different change types
        penalty = 0.0
        for change in changes:
            if change["change_type"] == "removed":
                penalty += 1.0 / total_cols
            elif change["change_type"] == "added":
                penalty += 0.5 / total_cols
            elif change["change_type"] == "type_changed":
                penalty += 0.75 / total_cols
            elif change["change_type"] == "nullability_changed":
                penalty += 0.25 / total_cols

        return max(0.0, round(1.0 - penalty, 4))
