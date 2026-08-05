"""A/B Title Testing module for ContentForge.

Tracks title performance across multiple variants and determines
statistically significant winners to optimize click-through rates.
"""

from __future__ import annotations

import math
import sqlite3
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from core.logger import get_logger

logger = get_logger("ab_testing")

DEFAULT_DB_PATH = Path(__file__).parent.parent / "ab_testing.db"


class ABTestingManager:
    """Manages A/B tests for video title variants."""

    MIN_IMPRESSIONS = 100
    SIGNIFICANCE_LEVEL = 0.05

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = str(db_path or DEFAULT_DB_PATH)
        self.logger = logger
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _init_db(self) -> None:
        """Initialize A/B testing database tables."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.executescript("""
                CREATE TABLE IF NOT EXISTS ab_tests (
                    test_id TEXT PRIMARY KEY,
                    video_id TEXT,
                    description TEXT,
                    test_duration_days INTEGER DEFAULT 7,
                    status TEXT DEFAULT 'active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    ended_at TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS ab_variants (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    test_id TEXT,
                    title TEXT,
                    impressions INTEGER DEFAULT 0,
                    clicks INTEGER DEFAULT 0,
                    ctr REAL DEFAULT 0.0,
                    FOREIGN KEY (test_id) REFERENCES ab_tests(test_id)
                );

                CREATE INDEX IF NOT EXISTS idx_variants_test_id
                    ON ab_variants(test_id);
            """)
            conn.commit()
            self.logger.debug("A/B testing database initialized at %s", self.db_path)
        finally:
            conn.close()

    def create_test(
        self,
        video_id: str,
        titles: list[str],
        description: str | None = None,
        test_duration_days: int = 7,
    ) -> str:
        """Create a new A/B test with multiple title variants.

        Args:
            video_id: The video identifier.
            titles: List of title variants to test (minimum 2).
            description: Optional description for the test.
            test_duration_days: How long the test should run.

        Returns:
            The generated test_id.

        Raises:
            ValueError: If fewer than 2 titles are provided.
        """
        if len(titles) < 2:
            raise ValueError("At least 2 title variants are required")

        test_id = f"ab_{uuid.uuid4().hex[:12]}"
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO ab_tests (test_id, video_id, description, test_duration_days)
                VALUES (?, ?, ?, ?)
                """,
                (test_id, video_id, description, test_duration_days),
            )
            for title in titles:
                cursor.execute(
                    """
                    INSERT INTO ab_variants (test_id, title)
                    VALUES (?, ?)
                    """,
                    (test_id, str(title)),
                )
            conn.commit()
            self.logger.info(
                "Created A/B test %s with %d variants", test_id, len(titles)
            )
            return test_id
        finally:
            conn.close()

    def record_impression(
        self, test_id: str, title_variant: str, clicked: bool = False
    ) -> bool:
        """Record an impression for a title variant.

        Args:
            test_id: The test identifier.
            title_variant: The title text that was shown.
            clicked: Whether the title was clicked.

        Returns:
            True if recorded successfully, False if test not found.
        """
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT status FROM ab_tests WHERE test_id = ?", (test_id,)
            )
            row = cursor.fetchone()
            if not row:
                self.logger.warning("Test not found: %s", test_id)
                return False
            if row[0] != "active":
                self.logger.debug("Test %s is not active, skipping", test_id)
                return False

            cursor.execute(
                """
                UPDATE ab_variants
                SET impressions = impressions + 1,
                    clicks = clicks + ?,
                    ctr = CASE
                        WHEN impressions + 1 > 0
                        THEN (clicks + ?) * 100.0 / (impressions + 1)
                        ELSE 0.0
                    END
                WHERE test_id = ? AND title = ?
                """,
                (1 if clicked else 0, 1 if clicked else 0, test_id, title_variant),
            )
            conn.commit()
            updated = cursor.rowcount > 0
            if updated:
                self.logger.debug(
                    "Recorded impression for test %s variant '%s' (clicked=%s)",
                    test_id,
                    title_variant,
                    clicked,
                )
            return updated
        finally:
            conn.close()

    def get_test_results(self, test_id: str) -> dict | None:
        """Get current results for a test.

        Args:
            test_id: The test identifier.

        Returns:
            Dictionary with test info and variant performance, or None.
        """
        conn = self._get_connection()
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM ab_tests WHERE test_id = ?", (test_id,))
            test = cursor.fetchone()
            if not test:
                return None

            test_dict = dict(test)
            cursor.execute(
                "SELECT * FROM ab_variants WHERE test_id = ?", (test_id,)
            )
            variants = [dict(r) for r in cursor.fetchall()]
            test_dict["variants"] = variants
            test_dict["variant_count"] = len(variants)
            return test_dict
        finally:
            conn.close()

    def get_winner(self, test_id: str) -> dict | None:
        """Determine the winning title based on CTR.

        Rules:
        - Must have minimum MIN_IMPRESSIONS per variant.
        - Must reach statistical significance (p < SIGNIFICANCE_LEVEL).
        - Select variant with highest CTR.

        Args:
            test_id: The test identifier.

        Returns:
            Dictionary with winner info, or None if no winner yet.
        """
        results = self.get_test_results(test_id)
        if not results or results["status"] != "active":
            return None

        variants = results["variants"]
        if len(variants) < 2:
            return None

        for v in variants:
            if v["impressions"] < self.MIN_IMPRESSIONS:
                return None

        best = max(variants, key=lambda v: v["ctr"])
        others = [v for v in variants if v["id"] != best["id"]]

        min_p = 1.0
        for other in others:
            p = self._calculate_significance(best, other)
            if p < min_p:
                min_p = p

        if min_p >= self.SIGNIFICANCE_LEVEL:
            return None

        return {
            "test_id": test_id,
            "winner_title": best["title"],
            "winner_ctr": round(best["ctr"], 2),
            "confidence": round(1.0 - min_p, 4),
            "all_variants": [
                {
                    "title": v["title"],
                    "impressions": v["impressions"],
                    "clicks": v["clicks"],
                    "ctr": round(v["ctr"], 2),
                }
                for v in variants
            ],
        }

    def get_all_tests(self, status: str | None = None) -> list[dict]:
        """Get all tests, optionally filtered by status.

        Args:
            status: Filter by status ('active', 'completed', 'cancelled').

        Returns:
            List of test dictionaries.
        """
        conn = self._get_connection()
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            if status:
                cursor.execute(
                    "SELECT * FROM ab_tests WHERE status = ? ORDER BY created_at DESC",
                    (status,),
                )
            else:
                cursor.execute(
                    "SELECT * FROM ab_tests ORDER BY created_at DESC"
                )
            return [dict(r) for r in cursor.fetchall()]
        finally:
            conn.close()

    def end_test(self, test_id: str) -> dict | None:
        """End a test and return final results.

        Args:
            test_id: The test identifier.

        Returns:
            Final results dictionary, or None if test not found.
        """
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT status FROM ab_tests WHERE test_id = ?", (test_id,)
            )
            row = cursor.fetchone()
            if not row:
                return None
            if row[0] != "active":
                return None

            cursor.execute(
                """
                UPDATE ab_tests
                SET status = 'completed', ended_at = CURRENT_TIMESTAMP
                WHERE test_id = ?
                """,
                (test_id,),
            )
            conn.commit()
            self.logger.info("Ended A/B test: %s", test_id)
        finally:
            conn.close()

        return self.get_test_results(test_id)

    def suggest_titles(self, topic: str, count: int = 5) -> list[str]:
        """Suggest title variants for A/B testing.

        Generates titles using proven patterns from successful tests:
        question, number, how-to, emotional, curiosity.

        Args:
            topic: The video topic.
            count: Number of title variants to generate.

        Returns:
            List of suggested title strings.
        """
        topic_clean = topic.strip().rstrip("?!.")

        templates = [
            f"Bagaimana Cara {topic_clean}? Rahasia yang Jarang Diketahui",
            f"5 Fakta {topic_clean} yang Akan Mengejutkan Anda",
            f"{topic_clean}: Panduan Lengkap dari Nol untuk Pemula",
            f"Jangan Lakukan {topic_clean} Sebelum Tonton Ini!",
            f"{topic_clean} dalam 5 Menit - Cepat dan Mudah!",
            f"Kenapa {topic_clean} Begitu Viral? Ternyata Begini...",
            f"Tutorial {topic_clean}: Dari Zero to Hero dalam Sehari",
            f"Momen {topic_clean} yang Bikin Merinding!",
            f"{topic_clean} Edition: Tips yang Tidak Pernah Diajarkan",
            f"Semua Orang Salah Paham tentang {topic_clean}!",
            f"Rahasia {topic_clean} yang Profesional Tidak Ingin Anda Tahu",
            f"{topic_clean}? Simak Penjelasannya di Sini!",
        ]

        selected = []
        for i, t in enumerate(templates):
            if len(selected) >= count:
                break
            if t not in selected:
                selected.append(t)

        while len(selected) < count:
            selected.append(f"{topic_clean} - Bagian {len(selected) + 1}")

        return selected[:count]

    @staticmethod
    def _calculate_significance(variant_a: dict, variant_b: dict) -> float:
        """Calculate statistical significance between two variants using z-test for proportions.

        Args:
            variant_a: Dict with 'impressions' and 'clicks'.
            variant_b: Dict with 'impressions' and 'clicks'.

        Returns:
            p-value (0-1, lower is more significant).
        """
        n_a = variant_a["impressions"]
        n_b = variant_b["impressions"]
        x_a = variant_a["clicks"]
        x_b = variant_b["clicks"]

        if n_a == 0 or n_b == 0:
            return 1.0

        p_a = x_a / n_a
        p_b = x_b / n_b

        p_pool = (x_a + x_b) / (n_a + n_b)

        if p_pool == 0 or p_pool == 1:
            if p_a == p_b:
                return 1.0
            return 0.0

        se = math.sqrt(p_pool * (1 - p_pool) * (1 / n_a + 1 / n_b))

        if se == 0:
            return 1.0

        z = (p_a - p_b) / se

        return ABTestingManager._two_tailed_p_value(z)

    @staticmethod
    def _two_tailed_p_value(z: float) -> float:
        """Approximate two-tailed p-value from z-score using normal CDF approximation."""
        abs_z = abs(z)
        p = ABTestingManager._normal_cdf(-abs_z)
        return 2.0 * p

    @staticmethod
    def _normal_cdf(x: float) -> float:
        """Approximate the standard normal cumulative distribution function."""
        return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))
