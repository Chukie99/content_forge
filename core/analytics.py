"""Analytics dashboard module for ContentForge.

Tracks performance of published content with local SQLite storage.
Provides insights on views, engagement, template effectiveness,
and platform performance.
"""

from __future__ import annotations

import csv
import io
import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from core.logger import get_logger

logger = get_logger("analytics")

DEFAULT_DB_PATH = Path(__file__).parent.parent / "analytics.db"


class AnalyticsManager:
    """Manages analytics data for published content."""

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
        """Initialize analytics database tables."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.executescript("""
                CREATE TABLE IF NOT EXISTS analytics_videos (
                    video_id TEXT PRIMARY KEY,
                    title TEXT,
                    platform TEXT,
                    publish_date TEXT,
                    tags TEXT,
                    template_used TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS analytics_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    video_id TEXT,
                    record_date TEXT,
                    views INTEGER DEFAULT 0,
                    likes INTEGER DEFAULT 0,
                    comments INTEGER DEFAULT 0,
                    shares INTEGER DEFAULT 0,
                    watch_time_minutes REAL DEFAULT 0,
                    subscribers_gained INTEGER DEFAULT 0,
                    FOREIGN KEY (video_id) REFERENCES analytics_videos(video_id)
                );

                CREATE INDEX IF NOT EXISTS idx_metrics_video_id
                    ON analytics_metrics(video_id);
                CREATE INDEX IF NOT EXISTS idx_metrics_record_date
                    ON analytics_metrics(record_date);
                CREATE UNIQUE INDEX IF NOT EXISTS idx_metrics_video_date
                    ON analytics_metrics(video_id, record_date);
            """)
            conn.commit()
            self.logger.debug("Analytics database initialized at %s", self.db_path)
        finally:
            conn.close()

    def add_video_record(
        self,
        video_id: str,
        title: str,
        platform: str,
        publish_date: str,
        tags: list[str] | None = None,
        template_used: str | None = None,
    ) -> bool:
        """Add a new video record.

        Returns True on success, False if the record already exists.
        """
        tags_json = json.dumps(tags or [])
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT OR IGNORE INTO analytics_videos
                    (video_id, title, platform, publish_date, tags, template_used)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (video_id, title, platform, publish_date, tags_json, template_used),
            )
            conn.commit()
            inserted = cursor.rowcount > 0
            if inserted:
                self.logger.info("Added video record: %s", video_id)
            else:
                self.logger.debug("Video record already exists: %s", video_id)
            return inserted
        finally:
            conn.close()

    def update_metrics(
        self,
        video_id: str,
        views: int | None = None,
        likes: int | None = None,
        comments: int | None = None,
        shares: int | None = None,
        watch_time_minutes: float | None = None,
        subscribers_gained: int | None = None,
        record_date: str | None = None,
    ) -> bool:
        """Update video metrics for a given date (defaults to today).

        Uses upsert: inserts a new row or updates the existing one
        for the same video_id + record_date.

        Returns True on success.
        """
        if record_date is None:
            record_date = datetime.now().strftime("%Y-%m-%d")

        conn = self._get_connection()
        try:
            cursor = conn.cursor()

            cursor.execute(
                "SELECT id FROM analytics_metrics WHERE video_id = ? AND record_date = ?",
                (video_id, record_date),
            )
            existing = cursor.fetchone()

            if existing:
                sets = []
                vals = []
                if views is not None:
                    sets.append("views = ?")
                    vals.append(views)
                if likes is not None:
                    sets.append("likes = ?")
                    vals.append(likes)
                if comments is not None:
                    sets.append("comments = ?")
                    vals.append(comments)
                if shares is not None:
                    sets.append("shares = ?")
                    vals.append(shares)
                if watch_time_minutes is not None:
                    sets.append("watch_time_minutes = ?")
                    vals.append(watch_time_minutes)
                if subscribers_gained is not None:
                    sets.append("subscribers_gained = ?")
                    vals.append(subscribers_gained)

                if sets:
                    vals.append(existing[0])
                    cursor.execute(
                        f"UPDATE analytics_metrics SET {', '.join(sets)} WHERE id = ?",
                        vals,
                    )
            else:
                cursor.execute(
                    """
                    INSERT INTO analytics_metrics
                        (video_id, record_date, views, likes, comments, shares,
                         watch_time_minutes, subscribers_gained)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        video_id,
                        record_date,
                        views or 0,
                        likes or 0,
                        comments or 0,
                        shares or 0,
                        watch_time_minutes or 0.0,
                        subscribers_gained or 0,
                    ),
                )

            conn.commit()
            self.logger.debug(
                "Updated metrics for %s on %s", video_id, record_date
            )
            return True
        finally:
            conn.close()

    def get_video_stats(self, video_id: str) -> dict | None:
        """Get all stats for a video including latest metrics."""
        conn = self._get_connection()
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute(
                "SELECT * FROM analytics_videos WHERE video_id = ?",
                (video_id,),
            )
            video = cursor.fetchone()
            if not video:
                return None

            result = dict(video)
            result["tags"] = json.loads(result["tags"] or "[]")

            cursor.execute(
                """
                SELECT * FROM analytics_metrics
                WHERE video_id = ?
                ORDER BY record_date DESC
                LIMIT 1
                """,
                (video_id,),
            )
            latest = cursor.fetchone()
            if latest:
                result["latest_metrics"] = dict(latest)
                views = latest["views"] or 0
                likes = latest["likes"] or 0
                comments = latest["comments"] or 0
                shares = latest["shares"] or 0
                if views > 0:
                    result["engagement_rate"] = round(
                        (likes + comments + shares) / views * 100, 2
                    )
                else:
                    result["engagement_rate"] = 0.0
            else:
                result["latest_metrics"] = None
                result["engagement_rate"] = 0.0

            return result
        finally:
            conn.close()

    def get_all_videos(self, limit: int = 50) -> list[dict]:
        """Get all video records with their latest metrics."""
        conn = self._get_connection()
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT v.*,
                       m.views, m.likes, m.comments, m.shares,
                       m.watch_time_minutes, m.subscribers_gained,
                       m.record_date as last_metrics_date
                FROM analytics_videos v
                LEFT JOIN analytics_metrics m ON v.video_id = m.video_id
                    AND m.record_date = (
                        SELECT MAX(record_date)
                        FROM analytics_metrics
                        WHERE video_id = v.video_id
                    )
                ORDER BY v.created_at DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = [dict(r) for r in cursor.fetchall()]

            for row in rows:
                row["tags"] = json.loads(row["tags"] or "[]")
                views = row["views"] or 0
                likes = row["likes"] or 0
                comments = row["comments"] or 0
                shares = row["shares"] or 0
                if views > 0:
                    row["engagement_rate"] = round(
                        (likes + comments + shares) / views * 100, 2
                    )
                else:
                    row["engagement_rate"] = 0.0

            return rows
        finally:
            conn.close()

    def get_top_performing(self, metric: str = "views", limit: int = 10) -> list[dict]:
        """Get top performing videos sorted by the given metric.

        Valid metrics: views, likes, comments, shares,
                       watch_time_minutes, subscribers_gained, engagement_rate
        """
        valid_metrics = {
            "views", "likes", "comments", "shares",
            "watch_time_minutes", "subscribers_gained", "engagement_rate",
        }
        if metric not in valid_metrics:
            self.logger.warning("Invalid metric '%s', falling back to views", metric)
            metric = "views"

        conn = self._get_connection()
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            if metric == "engagement_rate":
                order_clause = """
                    CASE WHEN m.views > 0
                         THEN (m.likes + m.comments + m.shares) * 100.0 / m.views
                         ELSE 0 END DESC
                """
            else:
                order_clause = f"m.{metric} DESC"

            cursor.execute(
                f"""
                SELECT v.*, m.views, m.likes, m.comments, m.shares,
                       m.watch_time_minutes, m.subscribers_gained,
                       m.record_date as last_metrics_date
                FROM analytics_videos v
                LEFT JOIN analytics_metrics m ON v.video_id = m.video_id
                    AND m.record_date = (
                        SELECT MAX(record_date)
                        FROM analytics_metrics
                        WHERE video_id = v.video_id
                    )
                ORDER BY {order_clause}
                LIMIT ?
                """,
                (limit,),
            )
            rows = [dict(r) for r in cursor.fetchall()]

            for row in rows:
                row["tags"] = json.loads(row["tags"] or "[]")
                views = row["views"] or 0
                likes = row["likes"] or 0
                comments = row["comments"] or 0
                shares = row["shares"] or 0
                if views > 0:
                    row["engagement_rate"] = round(
                        (likes + comments + shares) / views * 100, 2
                    )
                else:
                    row["engagement_rate"] = 0.0

            return rows
        finally:
            conn.close()

    def get_performance_by_template(self) -> dict:
        """Get average performance grouped by template."""
        conn = self._get_connection()
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT v.template_used,
                       COUNT(DISTINCT v.video_id) as video_count,
                       AVG(m.views) as avg_views,
                       AVG(m.likes) as avg_likes,
                       AVG(m.comments) as avg_comments,
                       AVG(m.shares) as avg_shares,
                       AVG(m.watch_time_minutes) as avg_watch_time,
                       AVG(m.subscribers_gained) as avg_subscribers_gained
                FROM analytics_videos v
                LEFT JOIN analytics_metrics m ON v.video_id = m.video_id
                WHERE v.template_used IS NOT NULL AND v.template_used != ''
                GROUP BY v.template_used
                """
            )
            results = {}
            for row in cursor.fetchall():
                template = row["template_used"]
                results[template] = {
                    "video_count": row["video_count"],
                    "avg_views": round(row["avg_views"] or 0, 1),
                    "avg_likes": round(row["avg_likes"] or 0, 1),
                    "avg_comments": round(row["avg_comments"] or 0, 1),
                    "avg_shares": round(row["avg_shares"] or 0, 1),
                    "avg_watch_time": round(row["avg_watch_time"] or 0, 1),
                    "avg_subscribers_gained": round(row["avg_subscribers_gained"] or 0, 1),
                }
            return results
        finally:
            conn.close()

    def get_performance_by_platform(self) -> dict:
        """Get average performance grouped by platform."""
        conn = self._get_connection()
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT v.platform,
                       COUNT(DISTINCT v.video_id) as video_count,
                       AVG(m.views) as avg_views,
                       AVG(m.likes) as avg_likes,
                       AVG(m.comments) as avg_comments,
                       AVG(m.shares) as avg_shares,
                       AVG(m.watch_time_minutes) as avg_watch_time,
                       AVG(m.subscribers_gained) as avg_subscribers_gained
                FROM analytics_videos v
                LEFT JOIN analytics_metrics m ON v.video_id = m.video_id
                GROUP BY v.platform
                """
            )
            results = {}
            for row in cursor.fetchall():
                platform = row["platform"]
                results[platform] = {
                    "video_count": row["video_count"],
                    "avg_views": round(row["avg_views"] or 0, 1),
                    "avg_likes": round(row["avg_likes"] or 0, 1),
                    "avg_comments": round(row["avg_comments"] or 0, 1),
                    "avg_shares": round(row["avg_shares"] or 0, 1),
                    "avg_watch_time": round(row["avg_watch_time"] or 0, 1),
                    "avg_subscribers_gained": round(row["avg_subscribers_gained"] or 0, 1),
                }
            return results
        finally:
            conn.close()

    def get_trend(self, video_id: str, days: int = 30) -> list[dict]:
        """Get daily trend data for a video over the last N days."""
        conn = self._get_connection()
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

            cursor.execute(
                """
                SELECT * FROM analytics_metrics
                WHERE video_id = ? AND record_date >= ?
                ORDER BY record_date ASC
                """,
                (video_id, start_date),
            )
            return [dict(r) for r in cursor.fetchall()]
        finally:
            conn.close()

    def get_summary(self) -> dict:
        """Get overall analytics summary."""
        conn = self._get_connection()
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute("SELECT COUNT(*) as total FROM analytics_videos")
            total_videos = cursor.fetchone()["total"]

            cursor.execute("""
                SELECT SUM(views) as total_views,
                       SUM(likes) as total_likes,
                       SUM(comments) as total_comments,
                       SUM(shares) as total_shares,
                       SUM(watch_time_minutes) as total_watch_time,
                       SUM(subscribers_gained) as total_subscribers
                FROM analytics_metrics
            """)
            totals = cursor.fetchone()

            cursor.execute("""
                SELECT AVG(
                    CASE WHEN views > 0
                         THEN (likes + comments + shares) * 100.0 / views
                         ELSE 0 END
                ) as avg_engagement
                FROM analytics_metrics
            """)
            avg_engagement = cursor.fetchone()["avg_engagement"] or 0.0

            return {
                "total_videos": total_videos,
                "total_views": totals["total_views"] or 0,
                "total_likes": totals["total_likes"] or 0,
                "total_comments": totals["total_comments"] or 0,
                "total_shares": totals["total_shares"] or 0,
                "total_watch_time_minutes": round(totals["total_watch_time"] or 0, 1),
                "total_subscribers_gained": totals["total_subscribers"] or 0,
                "avg_engagement_rate": round(avg_engagement, 2),
            }
        finally:
            conn.close()

    def get_dashboard_data(self) -> dict:
        """Get data for dashboard display."""
        conn = self._get_connection()
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            summary = self.get_summary()

            top_video = None
            top = self.get_top_performing(metric="views", limit=1)
            if top:
                top_video = {
                    "video_id": top[0]["video_id"],
                    "title": top[0]["title"],
                    "views": top[0]["views"] or 0,
                }

            recent_videos = self.get_all_videos(limit=10)

            template_perf = self.get_performance_by_template()
            platform_perf = self.get_performance_by_platform()

            thirty_days_ago = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
            cursor.execute(
                """
                SELECT record_date, SUM(views) as daily_views
                FROM analytics_metrics
                WHERE record_date >= ?
                GROUP BY record_date
                ORDER BY record_date ASC
                """,
                (thirty_days_ago,),
            )
            views_trend = [
                {"date": r["record_date"], "views": r["daily_views"]}
                for r in cursor.fetchall()
            ]

            return {
                "total_videos": summary["total_videos"],
                "total_views": summary["total_views"],
                "total_likes": summary["total_likes"],
                "avg_engagement_rate": summary["avg_engagement_rate"],
                "top_video": top_video,
                "recent_videos": recent_videos,
                "performance_by_template": template_perf,
                "performance_by_platform": platform_perf,
                "views_trend": views_trend,
            }
        finally:
            conn.close()

    def export_pdf(self, output_path: str) -> bool:
        """Export analytics report as PDF.

        Args:
            output_path: File path for the PDF output.

        Returns:
            True on success, False on failure.
        """
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib import colors
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
            from reportlab.lib.units import inch

            doc = SimpleDocTemplate(output_path, pagesize=A4)
            styles = getSampleStyleSheet()
            story = []

            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=24,
                spaceAfter=30
            )
            story.append(Paragraph("ContentForge Analytics Report", title_style))
            story.append(Spacer(1, 12))

            summary = self.get_summary()
            story.append(Paragraph("Summary", styles['Heading2']))

            summary_data = [
                ["Metric", "Value"],
                ["Total Videos", str(summary.get("total_videos", 0))],
                ["Total Views", f"{summary.get('total_views', 0):,}"],
                ["Total Likes", f"{summary.get('total_likes', 0):,}"],
                ["Avg Engagement", f"{summary.get('avg_engagement_rate', 0):.2f}%"],
            ]

            table = Table(summary_data, colWidths=[2 * inch, 2 * inch])
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ]))
            story.append(table)
            story.append(Spacer(1, 20))

            story.append(Paragraph("Top Performing Videos", styles['Heading2']))

            top_videos = self.get_top_performing(metric="views", limit=10)
            if top_videos:
                video_data = [["Title", "Platform", "Views", "Likes", "Engagement"]]
                for v in top_videos:
                    video_data.append([
                        v.get("title", "")[:30],
                        v.get("platform", ""),
                        str(v.get("views", 0)),
                        str(v.get("likes", 0)),
                        f"{v.get('engagement_rate', 0):.1f}%"
                    ])

                video_table = Table(video_data, colWidths=[2.5 * inch, 1 * inch, 1 * inch, 1 * inch, 1 * inch])
                video_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ]))
                story.append(video_table)

            story.append(Spacer(1, 20))

            story.append(Paragraph("Performance by Template", styles['Heading2']))

            template_stats = self.get_performance_by_template()
            if template_stats:
                template_data = [["Template", "Videos", "Avg Views", "Avg Likes"]]
                for template, stats in template_stats.items():
                    template_data.append([
                        template,
                        str(stats.get("video_count", 0)),
                        f"{stats.get('avg_views', 0):,.0f}",
                        f"{stats.get('avg_likes', 0):,.0f}"
                    ])

                template_table = Table(template_data, colWidths=[1.5 * inch, 1 * inch, 1.5 * inch, 1.5 * inch])
                template_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ]))
                story.append(template_table)

            doc.build(story)
            self.logger.info("PDF report exported to %s", output_path)
            return True

        except ImportError:
            self.logger.error("reportlab not installed. Run: pip install reportlab")
            return False
        except Exception as e:
            self.logger.error("PDF export failed: %s", e)
            return False

    def export_report(self, format: str = "json") -> str:
        """Export analytics report.

        Args:
            format: One of 'json', 'csv', 'text', or 'pdf'.

        Returns:
            The exported content as a string, or 'PDF_EXPORT_REQUIRES_PATH' for PDF.
        """
        if format == "json":
            return self._export_json()
        elif format == "csv":
            return self._export_csv()
        elif format == "text":
            return self._export_text()
        elif format == "pdf":
            return "PDF_EXPORT_REQUIRES_PATH"
        else:
            self.logger.warning("Unknown export format '%s', defaulting to json", format)
            return self._export_json()

    def _export_json(self) -> str:
        """Export full report as JSON."""
        data = {
            "exported_at": datetime.now().isoformat(),
            "summary": self.get_summary(),
            "videos": self.get_all_videos(limit=1000),
            "performance_by_template": self.get_performance_by_template(),
            "performance_by_platform": self.get_performance_by_platform(),
        }
        return json.dumps(data, indent=2, ensure_ascii=False)

    def _export_csv(self) -> str:
        """Export video metrics as CSV."""
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "video_id", "title", "platform", "publish_date", "template_used",
            "views", "likes", "comments", "shares",
            "watch_time_minutes", "subscribers_gained", "engagement_rate",
        ])

        videos = self.get_all_videos(limit=10000)
        for v in videos:
            views = v.get("views") or 0
            writer.writerow([
                v.get("video_id", ""),
                v.get("title", ""),
                v.get("platform", ""),
                v.get("publish_date", ""),
                v.get("template_used", ""),
                views,
                v.get("likes") or 0,
                v.get("comments") or 0,
                v.get("shares") or 0,
                v.get("watch_time_minutes") or 0,
                v.get("subscribers_gained") or 0,
                v.get("engagement_rate", 0),
            ])

        return buf.getvalue()

    def _export_text(self) -> str:
        """Export a human-readable text report."""
        summary = self.get_summary()
        lines = [
            "=" * 60,
            "CONTENTFORGE - ANALYTICS REPORT",
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            "=" * 60,
            "",
            "--- SUMMARY ---",
            f"Total Videos: {summary['total_videos']}",
            f"Total Views: {summary['total_views']:,}",
            f"Total Likes: {summary['total_likes']:,}",
            f"Total Comments: {summary['total_comments']:,}",
            f"Total Shares: {summary['total_shares']:,}",
            f"Total Watch Time: {summary['total_watch_time_minutes']:,.1f} min",
            f"Subscribers Gained: {summary['total_subscribers_gained']:,}",
            f"Avg Engagement Rate: {summary['avg_engagement_rate']:.2f}%",
        ]

        template_perf = self.get_performance_by_template()
        if template_perf:
            lines.append("")
            lines.append("--- PERFORMANCE BY TEMPLATE ---")
            for tpl, stats in template_perf.items():
                lines.append(f"  [{tpl}] ({stats['video_count']} videos)")
                lines.append(f"    Views: {stats['avg_views']:,.1f} | Likes: {stats['avg_likes']:,.1f}")
                lines.append(f"    Comments: {stats['avg_comments']:,.1f} | Shares: {stats['avg_shares']:,.1f}")

        platform_perf = self.get_performance_by_platform()
        if platform_perf:
            lines.append("")
            lines.append("--- PERFORMANCE BY PLATFORM ---")
            for plat, stats in platform_perf.items():
                lines.append(f"  [{plat}] ({stats['video_count']} videos)")
                lines.append(f"    Views: {stats['avg_views']:,.1f} | Likes: {stats['avg_likes']:,.1f}")

        top = self.get_top_performing(metric="views", limit=5)
        if top:
            lines.append("")
            lines.append("--- TOP 5 VIDEOS BY VIEWS ---")
            for i, v in enumerate(top, 1):
                lines.append(
                    f"  {i}. {v['title']} ({v['platform']}) - {v.get('views') or 0:,} views"
                )

        lines.append("")
        lines.append("=" * 60)
        return "\n".join(lines)
