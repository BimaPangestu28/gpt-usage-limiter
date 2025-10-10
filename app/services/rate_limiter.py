"""
Rate limiting logic dengan multiple strategies.

Implements rate limiting based on:
- Requests per minute/day
- Tokens per minute/day
- Budget limits per period (for limiters)
"""
import logging
from datetime import datetime, timedelta
from typing import Optional

from app.models import LimiterConfig, PeriodType, RateLimitConfig, RateLimitStatus, UsageRecord
from app.services.pricing import pricing_manager
from app.services.storage import StorageInterface

# Constants
SECONDS_PER_MINUTE = 60
SECONDS_PER_DAY = 86400
RETRY_AFTER_MINUTE = 60
RETRY_AFTER_HOUR = 3600

# Setup logging
logger = logging.getLogger(__name__)


class RateLimiter:
    """
    Rate limiter dengan multiple strategies.

    Supports rate limiting based on:
    - Request count per minute
    - Token usage per minute
    - Request count per day
    - Token usage per day
    """

    def __init__(self, storage: StorageInterface, config: RateLimitConfig):
        """
        Initialize rate limiter.

        Args:
            storage: Storage backend untuk tracking usage
            config: Rate limit configuration
        """
        self.storage = storage
        self.config = config
        logger.info(
            f"Rate limiter initialized with limits: "
            f"{config.requests_per_minute} req/min, "
            f"{config.tokens_per_minute} tokens/min"
        )

    async def check_limit(
        self, user_id: str, estimated_tokens: int = 0
    ) -> RateLimitStatus:
        """
        Check apakah request diperbolehkan berdasarkan rate limits.

        Args:
            user_id: User identifier
            estimated_tokens: Estimated tokens untuk request ini

        Returns:
            RateLimitStatus indicating whether request is allowed
        """
        # Check requests per minute
        requests_this_minute = await self.storage.get_usage_count(
            user_id, SECONDS_PER_MINUTE
        )

        if requests_this_minute >= self.config.requests_per_minute:
            logger.warning(
                f"Rate limit exceeded for {user_id}: "
                f"{requests_this_minute}/{self.config.requests_per_minute} req/min"
            )
            return self._create_denied_status(
                reason=(
                    f"Rate limit exceeded: {requests_this_minute}/"
                    f"{self.config.requests_per_minute} requests per minute"
                ),
                retry_after=RETRY_AFTER_MINUTE,
                current_usage={
                    "requests_this_minute": requests_this_minute,
                    "tokens_this_minute": await self.storage.get_token_count(
                        user_id, SECONDS_PER_MINUTE
                    ),
                },
            )

        # Check tokens per minute
        tokens_this_minute = await self.storage.get_token_count(
            user_id, SECONDS_PER_MINUTE
        )

        if tokens_this_minute + estimated_tokens > self.config.tokens_per_minute:
            logger.warning(
                f"Token limit exceeded for {user_id}: "
                f"{tokens_this_minute + estimated_tokens}/"
                f"{self.config.tokens_per_minute} tokens/min"
            )
            return self._create_denied_status(
                reason=(
                    f"Token limit exceeded: "
                    f"{tokens_this_minute + estimated_tokens}/"
                    f"{self.config.tokens_per_minute} tokens per minute"
                ),
                retry_after=RETRY_AFTER_MINUTE,
                current_usage={
                    "requests_this_minute": requests_this_minute,
                    "tokens_this_minute": tokens_this_minute,
                },
            )

        # Check requests per day
        requests_today = await self.storage.get_usage_count(
            user_id, SECONDS_PER_DAY
        )

        if requests_today >= self.config.requests_per_day:
            logger.warning(
                f"Daily request limit exceeded for {user_id}: "
                f"{requests_today}/{self.config.requests_per_day} req/day"
            )
            return self._create_denied_status(
                reason=(
                    f"Daily request limit exceeded: {requests_today}/"
                    f"{self.config.requests_per_day} requests per day"
                ),
                retry_after=RETRY_AFTER_HOUR,
                current_usage={
                    "requests_today": requests_today,
                    "tokens_today": await self.storage.get_token_count(
                        user_id, SECONDS_PER_DAY
                    ),
                },
            )

        # Check tokens per day
        tokens_today = await self.storage.get_token_count(user_id, SECONDS_PER_DAY)

        if tokens_today + estimated_tokens > self.config.tokens_per_day:
            logger.warning(
                f"Daily token limit exceeded for {user_id}: "
                f"{tokens_today + estimated_tokens}/"
                f"{self.config.tokens_per_day} tokens/day"
            )
            return self._create_denied_status(
                reason=(
                    f"Daily token limit exceeded: "
                    f"{tokens_today + estimated_tokens}/"
                    f"{self.config.tokens_per_day} tokens per day"
                ),
                retry_after=RETRY_AFTER_HOUR,
                current_usage={
                    "requests_today": requests_today,
                    "tokens_today": tokens_today,
                },
            )

        # All checks passed - allow request
        logger.debug(f"Rate limit check passed for {user_id}")
        return RateLimitStatus(
            allowed=True,
            current_usage={
                "requests_this_minute": requests_this_minute,
                "tokens_this_minute": tokens_this_minute,
                "requests_today": requests_today,
                "tokens_today": tokens_today,
            },
            limits={
                "requests_per_minute": self.config.requests_per_minute,
                "tokens_per_minute": self.config.tokens_per_minute,
                "requests_per_day": self.config.requests_per_day,
                "tokens_per_day": self.config.tokens_per_day,
            },
        )

    def _create_denied_status(
        self, reason: str, retry_after: int, current_usage: dict
    ) -> RateLimitStatus:
        """
        Create a rate limit denied status.

        Args:
            reason: Human-readable denial reason
            retry_after: Seconds to wait before retry
            current_usage: Current usage metrics

        Returns:
            RateLimitStatus dengan allowed=False
        """
        return RateLimitStatus(
            allowed=False,
            reason=reason,
            retry_after=retry_after,
            current_usage=current_usage,
            limits={
                "requests_per_minute": self.config.requests_per_minute,
                "tokens_per_minute": self.config.tokens_per_minute,
                "requests_per_day": self.config.requests_per_day,
                "tokens_per_day": self.config.tokens_per_day,
            },
        )

    async def record_usage(
        self,
        user_id: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        base_url: str = "https://api.openai.com",
    ) -> None:
        """
        Record actual usage dari response.

        Args:
            user_id: User identifier
            model: Model name used
            prompt_tokens: Number of prompt tokens
            completion_tokens: Number of completion tokens
            base_url: API base URL untuk detect provider (OpenAI/Azure)
        """
        total_tokens = prompt_tokens + completion_tokens

        # Calculate cost using pricing manager
        provider = pricing_manager.detect_provider(base_url)
        cost = pricing_manager.calculate_cost(
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            provider=provider,
        )

        # Create usage record
        record = UsageRecord(
            timestamp=datetime.now(),
            user_id=user_id,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            cost=cost,
        )

        # Store record
        await self.storage.record_usage(user_id, record)

        logger.info(
            f"Usage recorded for {user_id}: model={model}, "
            f"tokens={total_tokens}, cost=${cost:.6f}"
        )

    def _get_period_start(self, period_type: PeriodType) -> datetime:
        """
        Calculate period start datetime based on period type.

        Args:
            period_type: Type of period (minute, hour, day, week, month, year)

        Returns:
            Datetime representing start of current period
        """
        now = datetime.now()

        if period_type == PeriodType.MINUTE:
            return now.replace(second=0, microsecond=0)

        elif period_type == PeriodType.HOUR:
            return now.replace(minute=0, second=0, microsecond=0)

        elif period_type == PeriodType.DAY:
            return now.replace(hour=0, minute=0, second=0, microsecond=0)

        elif period_type == PeriodType.WEEK:
            # Start of week (Monday)
            days_since_monday = now.weekday()
            start_of_week = now - timedelta(days=days_since_monday)
            return start_of_week.replace(hour=0, minute=0, second=0, microsecond=0)

        elif period_type == PeriodType.MONTH:
            return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        elif period_type == PeriodType.YEAR:
            return now.replace(
                month=1, day=1, hour=0, minute=0, second=0, microsecond=0
            )

        else:
            raise ValueError(f"Unknown period type: {period_type}")

    async def check_budget_limit(
        self, limiter_config: LimiterConfig
    ) -> RateLimitStatus:
        """
        Check apakah limiter masih dalam budget limit untuk period saat ini.

        Args:
            limiter_config: LimiterConfig untuk check

        Returns:
            RateLimitStatus indicating whether request is allowed
        """
        if not limiter_config.is_active:
            return RateLimitStatus(
                allowed=False,
                reason="Limiter is not active",
                retry_after=None,
                current_usage={},
                limits={},
            )

        # Calculate period start
        period_start = self._get_period_start(limiter_config.period_type)

        # Get current spending untuk period ini
        current_spend = await self.storage.get_cost_for_period(
            limiter_config.limiter_code, period_start
        )

        # Check if budget exceeded
        if current_spend >= limiter_config.budget_limit:
            remaining = 0.0
            percentage = 100.0

            # Calculate retry_after based on period type
            period_end = self._get_period_end(period_start, limiter_config.period_type)
            retry_after = int((period_end - datetime.now()).total_seconds())

            logger.warning(
                f"Budget limit exceeded for limiter {limiter_config.name}: "
                f"${current_spend:.4f}/${limiter_config.budget_limit:.4f}"
            )

            # Get period_type as string (handle both enum and string)
            period_type_str = (
                limiter_config.period_type.value
                if isinstance(limiter_config.period_type, PeriodType)
                else limiter_config.period_type
            )

            return RateLimitStatus(
                allowed=False,
                reason=(
                    f"Budget limit exceeded: ${current_spend:.4f}/"
                    f"${limiter_config.budget_limit:.4f} per "
                    f"{period_type_str}"
                ),
                retry_after=retry_after,
                current_usage={
                    "current_spend": current_spend,
                    "budget_limit": limiter_config.budget_limit,
                    "remaining_budget": remaining,
                    "usage_percentage": percentage,
                },
                limits={
                    "budget_limit": limiter_config.budget_limit,
                    "period_type": period_type_str,
                },
            )

        # Budget check passed
        remaining = limiter_config.budget_limit - current_spend
        percentage = (current_spend / limiter_config.budget_limit) * 100

        logger.debug(
            f"Budget check passed for limiter {limiter_config.name}: "
            f"${current_spend:.4f}/${limiter_config.budget_limit:.4f} "
            f"({percentage:.1f}% used)"
        )

        # Get period_type as string (handle both enum and string)
        period_type_str = (
            limiter_config.period_type.value
            if isinstance(limiter_config.period_type, PeriodType)
            else limiter_config.period_type
        )

        return RateLimitStatus(
            allowed=True,
            current_usage={
                "current_spend": current_spend,
                "budget_limit": limiter_config.budget_limit,
                "remaining_budget": remaining,
                "usage_percentage": percentage,
            },
            limits={
                "budget_limit": limiter_config.budget_limit,
                "period_type": period_type_str,
            },
        )

    def _get_period_end(self, period_start: datetime, period_type: PeriodType) -> datetime:
        """
        Calculate period end datetime.

        Args:
            period_start: Start of period
            period_type: Type of period

        Returns:
            Datetime representing end of period
        """
        if period_type == PeriodType.MINUTE:
            return period_start + timedelta(minutes=1)

        elif period_type == PeriodType.HOUR:
            return period_start + timedelta(hours=1)

        elif period_type == PeriodType.DAY:
            return period_start + timedelta(days=1)

        elif period_type == PeriodType.WEEK:
            return period_start + timedelta(weeks=1)

        elif period_type == PeriodType.MONTH:
            # Add one month (handle edge cases)
            if period_start.month == 12:
                return period_start.replace(
                    year=period_start.year + 1, month=1
                )
            else:
                return period_start.replace(month=period_start.month + 1)

        elif period_type == PeriodType.YEAR:
            return period_start.replace(year=period_start.year + 1)

        else:
            raise ValueError(f"Unknown period type: {period_type}")
