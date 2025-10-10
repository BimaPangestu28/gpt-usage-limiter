"""
Storage layer untuk tracking usage data.

Supports multiple storage backends: SQLite (default), In-Memory, dan Redis.
"""
import logging
import secrets
import sqlite3
import uuid
from abc import ABC, abstractmethod
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Dict, List, Optional

import aiosqlite

from app.models import (
    LimiterConfig,
    LimiterUsageStats,
    PeriodType,
    UsageRecord,
    UserStats,
)

# Constants
DEFAULT_DB_PATH = "usage_data.db"
DATA_RETENTION_DAYS = 7
SECONDS_PER_MINUTE = 60
SECONDS_PER_DAY = 86400

# Setup logging
logger = logging.getLogger(__name__)


class StorageInterface(ABC):
    """
    Abstract base class untuk storage implementations.

    All storage backends harus implement methods ini untuk ensure consistency.
    """

    @abstractmethod
    async def record_usage(self, user_id: str, record: UsageRecord) -> None:
        """
        Record single usage event.

        Args:
            user_id: User atau API key identifier
            record: UsageRecord instance dengan usage data
        """
        pass

    @abstractmethod
    async def get_usage_count(self, user_id: str, window_seconds: int) -> int:
        """
        Get number of requests dalam time window.

        Args:
            user_id: User identifier
            window_seconds: Time window dalam seconds

        Returns:
            Number of requests dalam window
        """
        pass

    @abstractmethod
    async def get_token_count(self, user_id: str, window_seconds: int) -> int:
        """
        Get total tokens used dalam time window.

        Args:
            user_id: User identifier
            window_seconds: Time window dalam seconds

        Returns:
            Total tokens used dalam window
        """
        pass

    @abstractmethod
    async def get_user_stats(self, user_id: str) -> UserStats:
        """
        Get aggregated statistics untuk user.

        Args:
            user_id: User identifier

        Returns:
            UserStats instance dengan usage statistics
        """
        pass

    @abstractmethod
    async def get_all_stats(self) -> List[UserStats]:
        """
        Get statistics untuk all users.

        Returns:
            List of UserStats untuk all users
        """
        pass

    # Limiter Config Management Methods

    @abstractmethod
    async def create_limiter(self, config: LimiterConfig) -> LimiterConfig:
        """
        Create new limiter configuration.

        Args:
            config: LimiterConfig instance

        Returns:
            Created LimiterConfig dengan generated ID dan API key
        """
        pass

    @abstractmethod
    async def get_limiter_by_code(self, limiter_code: str) -> LimiterConfig | None:
        """
        Get limiter config by limiter code.

        Args:
            limiter_code: Limiter URL code

        Returns:
            LimiterConfig if found, None otherwise
        """
        pass

    @abstractmethod
    async def get_limiter_by_id(self, limiter_id: str) -> LimiterConfig | None:
        """
        Get limiter config by ID.

        Args:
            limiter_id: Limiter ID

        Returns:
            LimiterConfig if found, None otherwise
        """
        pass

    @abstractmethod
    async def get_all_limiters(self) -> List[LimiterConfig]:
        """
        Get all limiter configurations.

        Returns:
            List of all LimiterConfigs
        """
        pass

    @abstractmethod
    async def update_limiter(
        self, limiter_id: str, updates: dict
    ) -> LimiterConfig | None:
        """
        Update limiter configuration.

        Args:
            limiter_id: Limiter ID
            updates: Dict dengan fields to update

        Returns:
            Updated LimiterConfig if found, None otherwise
        """
        pass

    @abstractmethod
    async def delete_limiter(self, limiter_id: str) -> bool:
        """
        Delete limiter configuration.

        Args:
            limiter_id: Limiter ID

        Returns:
            True if deleted, False if not found
        """
        pass

    @abstractmethod
    async def get_cost_for_period(
        self, limiter_id: str, period_start: datetime
    ) -> float:
        """
        Get total cost untuk limiter dalam specific period.

        Args:
            limiter_id: Limiter ID (API key)
            period_start: Start of period

        Returns:
            Total cost dalam USD
        """
        pass


class SQLiteStorage(StorageInterface):
    """
    SQLite-based persistent storage.

    Features:
    - Persistent storage across restarts
    - Fast queries dengan indexes
    - Auto-cleanup old records
    - No external dependencies
    """

    # SQL Queries - Usage Records
    CREATE_TABLE_SQL = """
        CREATE TABLE IF NOT EXISTS usage_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            model TEXT NOT NULL,
            prompt_tokens INTEGER NOT NULL,
            completion_tokens INTEGER NOT NULL,
            total_tokens INTEGER NOT NULL,
            cost REAL NOT NULL,
            timestamp TIMESTAMP NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """

    CREATE_INDEX_USER_TIMESTAMP = """
        CREATE INDEX IF NOT EXISTS idx_user_timestamp
        ON usage_records(user_id, timestamp)
    """

    CREATE_INDEX_TIMESTAMP = """
        CREATE INDEX IF NOT EXISTS idx_timestamp
        ON usage_records(timestamp)
    """

    # SQL Queries - Limiters
    CREATE_LIMITERS_TABLE_SQL = """
        CREATE TABLE IF NOT EXISTS limiters (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            limiter_code TEXT UNIQUE NOT NULL,
            base_url TEXT NOT NULL DEFAULT 'https://api.openai.com',
            budget_limit REAL NOT NULL,
            period_type TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP NOT NULL,
            updated_at TIMESTAMP NOT NULL
        )
    """

    CREATE_INDEX_LIMITER_CODE = """
        CREATE INDEX IF NOT EXISTS idx_limiter_code
        ON limiters(limiter_code)
    """

    CREATE_INDEX_IS_ACTIVE = """
        CREATE INDEX IF NOT EXISTS idx_is_active
        ON limiters(is_active)
    """

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        """
        Initialize SQLite storage.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self._init_database()
        logger.info(f"SQLite storage initialized: {db_path}")

    def _init_database(self) -> None:
        """Initialize database schema dan indexes."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()

                # Create usage_records table
                cursor.execute(self.CREATE_TABLE_SQL)
                cursor.execute(self.CREATE_INDEX_USER_TIMESTAMP)
                cursor.execute(self.CREATE_INDEX_TIMESTAMP)

                # Create limiters table
                cursor.execute(self.CREATE_LIMITERS_TABLE_SQL)
                cursor.execute(self.CREATE_INDEX_LIMITER_CODE)
                cursor.execute(self.CREATE_INDEX_IS_ACTIVE)

                conn.commit()
                logger.debug("Database schema initialized successfully")

        except sqlite3.Error as e:
            logger.error(f"Failed to initialize database: {e}")
            raise

    async def record_usage(self, user_id: str, record: UsageRecord) -> None:
        """Record usage event ke database."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute(
                    """
                    INSERT INTO usage_records
                    (user_id, model, prompt_tokens, completion_tokens,
                     total_tokens, cost, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        record.model,
                        record.prompt_tokens,
                        record.completion_tokens,
                        record.total_tokens,
                        record.cost,
                        record.timestamp,
                    ),
                )
                await db.commit()

                # Cleanup old records untuk manage database size
                await self._cleanup_old_records(db)

                logger.debug(
                    f"Recorded usage for user {user_id}: "
                    f"{record.total_tokens} tokens, ${record.cost:.6f}"
                )

        except aiosqlite.Error as e:
            logger.error(f"Failed to record usage: {e}")
            raise

    async def _cleanup_old_records(self, db: aiosqlite.Connection) -> None:
        """Delete records older than retention period."""
        cutoff = datetime.now() - timedelta(days=DATA_RETENTION_DAYS)

        try:
            cursor = await db.execute(
                "DELETE FROM usage_records WHERE timestamp < ?", (cutoff,)
            )
            deleted_count = cursor.rowcount
            await db.commit()

            if deleted_count > 0:
                logger.info(f"Cleaned up {deleted_count} old records")

        except aiosqlite.Error as e:
            logger.warning(f"Failed to cleanup old records: {e}")

    async def get_usage_count(self, user_id: str, window_seconds: int) -> int:
        """Get number of requests dalam time window."""
        cutoff = datetime.now() - timedelta(seconds=window_seconds)

        try:
            async with aiosqlite.connect(self.db_path) as db:
                async with db.execute(
                    """
                    SELECT COUNT(*) FROM usage_records
                    WHERE user_id = ? AND timestamp > ?
                    """,
                    (user_id, cutoff),
                ) as cursor:
                    result = await cursor.fetchone()
                    return result[0] if result else 0

        except aiosqlite.Error as e:
            logger.error(f"Failed to get usage count: {e}")
            return 0

    async def get_token_count(self, user_id: str, window_seconds: int) -> int:
        """Get total tokens dalam time window."""
        cutoff = datetime.now() - timedelta(seconds=window_seconds)

        try:
            async with aiosqlite.connect(self.db_path) as db:
                async with db.execute(
                    """
                    SELECT COALESCE(SUM(total_tokens), 0) FROM usage_records
                    WHERE user_id = ? AND timestamp > ?
                    """,
                    (user_id, cutoff),
                ) as cursor:
                    result = await cursor.fetchone()
                    return result[0] if result else 0

        except aiosqlite.Error as e:
            logger.error(f"Failed to get token count: {e}")
            return 0

    async def get_user_stats(self, user_id: str) -> UserStats:
        """Get aggregated statistics untuk user."""
        now = datetime.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        minute_start = now - timedelta(seconds=SECONDS_PER_MINUTE)

        try:
            async with aiosqlite.connect(self.db_path) as db:
                # Get all-time stats
                async with db.execute(
                    """
                    SELECT
                        COUNT(*) as total_requests,
                        COALESCE(SUM(total_tokens), 0) as total_tokens,
                        COALESCE(SUM(cost), 0) as total_cost,
                        MAX(timestamp) as last_request
                    FROM usage_records
                    WHERE user_id = ?
                    """,
                    (user_id,),
                ) as cursor:
                    all_time = await cursor.fetchone()

                # Get today's stats
                async with db.execute(
                    """
                    SELECT
                        COUNT(*) as requests_today,
                        COALESCE(SUM(total_tokens), 0) as tokens_today
                    FROM usage_records
                    WHERE user_id = ? AND timestamp > ?
                    """,
                    (user_id, today_start),
                ) as cursor:
                    today = await cursor.fetchone()

                # Get this minute's stats
                async with db.execute(
                    """
                    SELECT
                        COUNT(*) as requests_this_minute,
                        COALESCE(SUM(total_tokens), 0) as tokens_this_minute
                    FROM usage_records
                    WHERE user_id = ? AND timestamp > ?
                    """,
                    (user_id, minute_start),
                ) as cursor:
                    this_minute = await cursor.fetchone()

            return UserStats(
                user_id=user_id,
                total_requests=all_time[0] if all_time else 0,
                total_tokens=all_time[1] if all_time else 0,
                total_cost=all_time[2] if all_time else 0.0,
                requests_today=today[0] if today else 0,
                tokens_today=today[1] if today else 0,
                requests_this_minute=this_minute[0] if this_minute else 0,
                tokens_this_minute=this_minute[1] if this_minute else 0,
                last_request=(
                    datetime.fromisoformat(all_time[3])
                    if all_time and all_time[3]
                    else None
                ),
            )

        except aiosqlite.Error as e:
            logger.error(f"Failed to get user stats for {user_id}: {e}")
            # Return empty stats on error
            return UserStats(
                user_id=user_id,
                total_requests=0,
                total_tokens=0,
                total_cost=0.0,
                requests_today=0,
                tokens_today=0,
                requests_this_minute=0,
                tokens_this_minute=0,
            )

    async def get_all_stats(self) -> List[UserStats]:
        """Get statistics untuk all users."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                async with db.execute(
                    "SELECT DISTINCT user_id FROM usage_records"
                ) as cursor:
                    users = await cursor.fetchall()

            return [await self.get_user_stats(user[0]) for user in users]

        except aiosqlite.Error as e:
            logger.error(f"Failed to get all stats: {e}")
            return []

    # Limiter Management Methods

    async def create_limiter(self, config: LimiterConfig) -> LimiterConfig:
        """Create new limiter configuration."""
        now = datetime.now()

        # Generate ID and limiter code if not provided
        limiter_id = config.id or str(uuid.uuid4())
        limiter_code = config.limiter_code or secrets.token_urlsafe(12)

        try:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute(
                    """
                    INSERT INTO limiters
                    (id, name, limiter_code, base_url, budget_limit, period_type, is_active, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        limiter_id,
                        config.name,
                        limiter_code,
                        config.base_url,
                        config.budget_limit,
                        config.period_type.value if isinstance(config.period_type, PeriodType) else config.period_type,
                        1 if config.is_active else 0,
                        now,
                        now,
                    ),
                )
                await db.commit()

            logger.info(f"Created limiter: {config.name} ({limiter_id})")

            return LimiterConfig(
                id=limiter_id,
                name=config.name,
                limiter_code=limiter_code,
                base_url=config.base_url,
                budget_limit=config.budget_limit,
                period_type=config.period_type,
                is_active=config.is_active,
                created_at=now,
                updated_at=now,
            )

        except aiosqlite.Error as e:
            logger.error(f"Failed to create limiter: {e}")
            raise

    async def get_limiter_by_code(self, limiter_code: str) -> Optional[LimiterConfig]:
        """Get limiter config by limiter code."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                async with db.execute(
                    """
                    SELECT id, name, limiter_code, base_url, budget_limit, period_type, is_active, created_at, updated_at
                    FROM limiters
                    WHERE limiter_code = ?
                    """,
                    (limiter_code,),
                ) as cursor:
                    row = await cursor.fetchone()

                    if not row:
                        return None

                    return LimiterConfig(
                        id=row[0],
                        name=row[1],
                        limiter_code=row[2],
                        base_url=row[3],
                        budget_limit=row[4],
                        period_type=PeriodType(row[5]),
                        is_active=bool(row[6]),
                        created_at=datetime.fromisoformat(row[7]),
                        updated_at=datetime.fromisoformat(row[8]),
                    )

        except aiosqlite.Error as e:
            logger.error(f"Failed to get limiter by code: {e}")
            return None

    async def get_limiter_by_id(self, limiter_id: str) -> Optional[LimiterConfig]:
        """Get limiter config by ID."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                async with db.execute(
                    """
                    SELECT id, name, limiter_code, base_url, budget_limit, period_type, is_active, created_at, updated_at
                    FROM limiters
                    WHERE id = ?
                    """,
                    (limiter_id,),
                ) as cursor:
                    row = await cursor.fetchone()

                    if not row:
                        return None

                    return LimiterConfig(
                        id=row[0],
                        name=row[1],
                        limiter_code=row[2],
                        base_url=row[3],
                        budget_limit=row[4],
                        period_type=PeriodType(row[5]),
                        is_active=bool(row[6]),
                        created_at=datetime.fromisoformat(row[7]),
                        updated_at=datetime.fromisoformat(row[8]),
                    )

        except aiosqlite.Error as e:
            logger.error(f"Failed to get limiter by ID: {e}")
            return None

    async def get_all_limiters(self) -> List[LimiterConfig]:
        """Get all limiter configurations."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                async with db.execute(
                    """
                    SELECT id, name, limiter_code, base_url, budget_limit, period_type, is_active, created_at, updated_at
                    FROM limiters
                    ORDER BY created_at DESC
                    """
                ) as cursor:
                    rows = await cursor.fetchall()

                    return [
                        LimiterConfig(
                            id=row[0],
                            name=row[1],
                            limiter_code=row[2],
                            base_url=row[3],
                            budget_limit=row[4],
                            period_type=PeriodType(row[5]),
                            is_active=bool(row[6]),
                            created_at=datetime.fromisoformat(row[7]),
                            updated_at=datetime.fromisoformat(row[8]),
                        )
                        for row in rows
                    ]

        except aiosqlite.Error as e:
            logger.error(f"Failed to get all limiters: {e}")
            return []

    async def update_limiter(
        self, limiter_id: str, updates: dict
    ) -> Optional[LimiterConfig]:
        """Update limiter configuration."""
        try:
            # Build UPDATE query dynamically based on provided fields
            update_fields = []
            update_values = []

            if "name" in updates:
                update_fields.append("name = ?")
                update_values.append(updates["name"])

            if "budget_limit" in updates:
                update_fields.append("budget_limit = ?")
                update_values.append(updates["budget_limit"])

            if "period_type" in updates:
                update_fields.append("period_type = ?")
                period_val = updates["period_type"]
                update_values.append(period_val.value if isinstance(period_val, PeriodType) else period_val)

            if "is_active" in updates:
                update_fields.append("is_active = ?")
                update_values.append(1 if updates["is_active"] else 0)

            if not update_fields:
                # No updates provided, just return current config
                return await self.get_limiter_by_id(limiter_id)

            # Add updated_at
            update_fields.append("updated_at = ?")
            update_values.append(datetime.now())

            # Add limiter_id for WHERE clause
            update_values.append(limiter_id)

            async with aiosqlite.connect(self.db_path) as db:
                await db.execute(
                    f"""
                    UPDATE limiters
                    SET {", ".join(update_fields)}
                    WHERE id = ?
                    """,
                    update_values,
                )
                await db.commit()

            logger.info(f"Updated limiter: {limiter_id}")
            return await self.get_limiter_by_id(limiter_id)

        except aiosqlite.Error as e:
            logger.error(f"Failed to update limiter: {e}")
            return None

    async def delete_limiter(self, limiter_id: str) -> bool:
        """Delete limiter configuration."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                cursor = await db.execute(
                    "DELETE FROM limiters WHERE id = ?", (limiter_id,)
                )
                await db.commit()

                deleted = cursor.rowcount > 0
                if deleted:
                    logger.info(f"Deleted limiter: {limiter_id}")

                return deleted

        except aiosqlite.Error as e:
            logger.error(f"Failed to delete limiter: {e}")
            return False

    async def get_cost_for_period(
        self, limiter_id: str, period_start: datetime
    ) -> float:
        """Get total cost untuk limiter dalam specific period."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                async with db.execute(
                    """
                    SELECT COALESCE(SUM(cost), 0) FROM usage_records
                    WHERE user_id = ? AND timestamp >= ?
                    """,
                    (limiter_id, period_start),
                ) as cursor:
                    result = await cursor.fetchone()
                    return float(result[0]) if result else 0.0

        except aiosqlite.Error as e:
            logger.error(f"Failed to get cost for period: {e}")
            return 0.0


class InMemoryStorage(StorageInterface):
    """
    In-memory storage implementation.

    Features:
    - Fast performance
    - No persistence (data lost on restart)
    - Good untuk development/testing
    """

    def __init__(self):
        """Initialize in-memory storage."""
        self.records: Dict[str, List[UsageRecord]] = defaultdict(list)
        logger.info("In-memory storage initialized")

    async def record_usage(self, user_id: str, record: UsageRecord) -> None:
        """Record usage event in memory."""
        self.records[user_id].append(record)

        # Cleanup old records
        cutoff = datetime.now() - timedelta(days=1)
        self.records[user_id] = [
            r for r in self.records[user_id] if r.timestamp > cutoff
        ]

        logger.debug(f"Recorded usage in memory for user {user_id}")

    async def get_usage_count(self, user_id: str, window_seconds: int) -> int:
        """Get number of requests dalam time window."""
        cutoff = datetime.now() - timedelta(seconds=window_seconds)
        return sum(
            1 for r in self.records.get(user_id, []) if r.timestamp > cutoff
        )

    async def get_token_count(self, user_id: str, window_seconds: int) -> int:
        """Get total tokens dalam time window."""
        cutoff = datetime.now() - timedelta(seconds=window_seconds)
        return sum(
            r.total_tokens
            for r in self.records.get(user_id, [])
            if r.timestamp > cutoff
        )

    async def get_user_stats(self, user_id: str) -> UserStats:
        """Get aggregated statistics untuk user."""
        records = self.records.get(user_id, [])

        if not records:
            return UserStats(
                user_id=user_id,
                total_requests=0,
                total_tokens=0,
                total_cost=0.0,
                requests_today=0,
                tokens_today=0,
                requests_this_minute=0,
                tokens_this_minute=0,
            )

        now = datetime.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        minute_start = now - timedelta(seconds=SECONDS_PER_MINUTE)

        total_requests = len(records)
        total_tokens = sum(r.total_tokens for r in records)
        total_cost = sum(r.cost for r in records)

        requests_today = sum(1 for r in records if r.timestamp > today_start)
        tokens_today = sum(
            r.total_tokens for r in records if r.timestamp > today_start
        )

        requests_this_minute = sum(
            1 for r in records if r.timestamp > minute_start
        )
        tokens_this_minute = sum(
            r.total_tokens for r in records if r.timestamp > minute_start
        )

        return UserStats(
            user_id=user_id,
            total_requests=total_requests,
            total_tokens=total_tokens,
            total_cost=total_cost,
            requests_today=requests_today,
            tokens_today=tokens_today,
            requests_this_minute=requests_this_minute,
            tokens_this_minute=tokens_this_minute,
            last_request=records[-1].timestamp if records else None,
        )

    async def get_all_stats(self) -> List[UserStats]:
        """Get statistics untuk all users."""
        return [
            await self.get_user_stats(user_id) for user_id in self.records.keys()
        ]

    # Limiter methods - not implemented for in-memory storage
    async def create_limiter(self, config: LimiterConfig) -> LimiterConfig:
        """Not implemented for in-memory storage."""
        raise NotImplementedError("Limiter management requires SQLite storage")

    async def get_limiter_by_code(self, limiter_code: str) -> Optional[LimiterConfig]:
        """Not implemented for in-memory storage."""
        return None

    async def get_limiter_by_id(self, limiter_id: str) -> Optional[LimiterConfig]:
        """Not implemented for in-memory storage."""
        return None

    async def get_all_limiters(self) -> List[LimiterConfig]:
        """Not implemented for in-memory storage."""
        return []

    async def update_limiter(
        self, limiter_id: str, updates: dict
    ) -> Optional[LimiterConfig]:
        """Not implemented for in-memory storage."""
        return None

    async def delete_limiter(self, limiter_id: str) -> bool:
        """Not implemented for in-memory storage."""
        return False

    async def get_cost_for_period(
        self, limiter_id: str, period_start: datetime
    ) -> float:
        """Not implemented for in-memory storage."""
        return 0.0


class RedisStorage(StorageInterface):
    """
    Redis-based storage implementation.

    Note: Currently falls back to InMemoryStorage.
    TODO: Implement actual Redis integration.
    """

    def __init__(self, redis_url: str):
        """
        Initialize Redis storage.

        Args:
            redis_url: Redis connection URL
        """
        self.redis_url = redis_url
        self._fallback = InMemoryStorage()
        logger.warning(
            "Redis storage not yet implemented, using in-memory fallback"
        )

    async def record_usage(self, user_id: str, record: UsageRecord) -> None:
        """Record usage (delegated to fallback)."""
        return await self._fallback.record_usage(user_id, record)

    async def get_usage_count(self, user_id: str, window_seconds: int) -> int:
        """Get usage count (delegated to fallback)."""
        return await self._fallback.get_usage_count(user_id, window_seconds)

    async def get_token_count(self, user_id: str, window_seconds: int) -> int:
        """Get token count (delegated to fallback)."""
        return await self._fallback.get_token_count(user_id, window_seconds)

    async def get_user_stats(self, user_id: str) -> UserStats:
        """Get user stats (delegated to fallback)."""
        return await self._fallback.get_user_stats(user_id)

    async def get_all_stats(self) -> List[UserStats]:
        """Get all stats (delegated to fallback)."""
        return await self._fallback.get_all_stats()

    # Limiter methods (delegated to fallback)
    async def create_limiter(self, config: LimiterConfig) -> LimiterConfig:
        """Delegate to fallback."""
        return await self._fallback.create_limiter(config)

    async def get_limiter_by_code(self, limiter_code: str) -> Optional[LimiterConfig]:
        """Delegate to fallback."""
        return await self._fallback.get_limiter_by_code(limiter_code)

    async def get_limiter_by_id(self, limiter_id: str) -> Optional[LimiterConfig]:
        """Delegate to fallback."""
        return await self._fallback.get_limiter_by_id(limiter_id)

    async def get_all_limiters(self) -> List[LimiterConfig]:
        """Delegate to fallback."""
        return await self._fallback.get_all_limiters()

    async def update_limiter(
        self, limiter_id: str, updates: dict
    ) -> Optional[LimiterConfig]:
        """Delegate to fallback."""
        return await self._fallback.update_limiter(limiter_id, updates)

    async def delete_limiter(self, limiter_id: str) -> bool:
        """Delegate to fallback."""
        return await self._fallback.delete_limiter(limiter_id)

    async def get_cost_for_period(
        self, limiter_id: str, period_start: datetime
    ) -> float:
        """Delegate to fallback."""
        return await self._fallback.get_cost_for_period(limiter_id, period_start)
