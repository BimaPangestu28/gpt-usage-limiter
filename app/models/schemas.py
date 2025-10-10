"""
Data models untuk GPT Usage Limiter.

This module contains Pydantic models untuk data validation dan serialization.
"""
from datetime import datetime
from enum import Enum
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field, field_validator


class PeriodType(str, Enum):
    """
    Enum untuk period types dalam budget limiting.

    Attributes:
        MINUTE: Per-minute budget limit
        HOUR: Per-hour budget limit
        DAY: Per-day budget limit
        WEEK: Per-week budget limit
        MONTH: Per-month budget limit
        YEAR: Per-year budget limit
    """
    MINUTE = "minute"
    HOUR = "hour"
    DAY = "day"
    WEEK = "week"
    MONTH = "month"
    YEAR = "year"


class UsageRecord(BaseModel):
    """
    Record untuk tracking API usage event.

    Attributes:
        timestamp: Waktu request dilakukan
        user_id: Identifier untuk user/API key
        model: Nama model yang digunakan (e.g., 'gpt-4o')
        prompt_tokens: Number of tokens dalam prompt
        completion_tokens: Number of tokens dalam completion
        total_tokens: Total tokens (prompt + completion)
        cost: Estimated cost dalam USD
    """
    timestamp: datetime = Field(description="Timestamp when request was made")
    user_id: str = Field(min_length=1, description="User or API key identifier")
    model: str = Field(min_length=1, description="Model name used for the request")
    prompt_tokens: int = Field(ge=0, description="Number of prompt tokens")
    completion_tokens: int = Field(ge=0, description="Number of completion tokens")
    total_tokens: int = Field(ge=0, description="Total tokens used")
    cost: float = Field(ge=0.0, default=0.0, description="Estimated cost in USD")

    @field_validator('total_tokens')
    @classmethod
    def validate_total_tokens(cls, value: int, info) -> int:
        """Validate that total_tokens matches sum of prompt and completion tokens."""
        data = info.data
        if 'prompt_tokens' in data and 'completion_tokens' in data:
            expected = data['prompt_tokens'] + data['completion_tokens']
            if value != expected:
                raise ValueError(
                    f"total_tokens ({value}) must equal "
                    f"prompt_tokens + completion_tokens ({expected})"
                )
        return value


class RateLimitConfig(BaseModel):
    """
    Configuration untuk rate limiting rules.

    Attributes:
        requests_per_minute: Maximum requests allowed per minute per user
        tokens_per_minute: Maximum tokens allowed per minute per user
        requests_per_day: Maximum requests allowed per day per user
        tokens_per_day: Maximum tokens allowed per day per user
    """
    requests_per_minute: int = Field(
        default=60,
        ge=1,
        description="Maximum requests per minute"
    )
    tokens_per_minute: int = Field(
        default=90000,
        ge=1,
        description="Maximum tokens per minute"
    )
    requests_per_day: int = Field(
        default=1000,
        ge=1,
        description="Maximum requests per day"
    )
    tokens_per_day: int = Field(
        default=2000000,
        ge=1,
        description="Maximum tokens per day"
    )


class UserStats(BaseModel):
    """
    Aggregated statistics untuk specific user.

    Attributes:
        user_id: User identifier
        total_requests: All-time request count
        total_tokens: All-time token usage
        total_cost: All-time cumulative cost
        requests_today: Request count untuk today
        tokens_today: Token usage untuk today
        requests_this_minute: Request count dalam last 60 seconds
        tokens_this_minute: Token usage dalam last 60 seconds
        last_request: Timestamp of most recent request
    """
    user_id: str = Field(min_length=1, description="User identifier")
    total_requests: int = Field(ge=0, description="Total requests all-time")
    total_tokens: int = Field(ge=0, description="Total tokens all-time")
    total_cost: float = Field(ge=0.0, description="Total cost all-time in USD")
    requests_today: int = Field(ge=0, description="Requests today")
    tokens_today: int = Field(ge=0, description="Tokens today")
    requests_this_minute: int = Field(ge=0, description="Requests in last minute")
    tokens_this_minute: int = Field(ge=0, description="Tokens in last minute")
    last_request: Optional[datetime] = Field(
        default=None,
        description="Timestamp of last request"
    )


class RateLimitStatus(BaseModel):
    """
    Result dari rate limit check.

    Attributes:
        allowed: Whether request is allowed (True) or denied (False)
        reason: Human-readable reason jika denied
        retry_after: Seconds to wait before retrying jika denied
        current_usage: Dict dengan current usage metrics
        limits: Dict dengan configured limit values
    """
    allowed: bool = Field(description="Whether the request is allowed")
    reason: Optional[str] = Field(
        default=None,
        description="Reason for denial if not allowed"
    )
    retry_after: Optional[int] = Field(
        default=None,
        ge=0,
        description="Seconds to wait before retry"
    )
    current_usage: Dict[str, Any] = Field(
        default_factory=dict,
        description="Current usage metrics"
    )
    limits: Dict[str, Any] = Field(
        default_factory=dict,
        description="Configured limit values"
    )


class LimiterConfig(BaseModel):
    """
    Configuration untuk individual limiter dengan budget-based limiting.

    Each limiter has unique URL code dan budget limit for specified period.

    Attributes:
        id: Unique identifier (auto-generated)
        name: Human-readable name untuk limiter
        limiter_code: Unique code untuk URL path
        budget_limit: Maximum spend allowed per period (in USD)
        period_type: Type of period (minute, hour, day, week, month, year)
        is_active: Whether limiter is active
        created_at: Timestamp when limiter was created
        updated_at: Timestamp when limiter was last updated
    """
    id: Optional[str] = Field(
        default=None,
        description="Unique identifier (auto-generated)"
    )
    name: str = Field(
        min_length=1,
        max_length=100,
        description="Human-readable name for the limiter"
    )
    limiter_code: Optional[str] = Field(
        default=None,
        min_length=8,
        max_length=32,
        description="Unique code for URL path (auto-generated if not provided)"
    )
    base_url: str = Field(
        default="https://api.openai.com",
        description="OpenAI API base URL (default for OpenAI, custom for Azure)"
    )
    budget_limit: float = Field(
        gt=0.0,
        description="Maximum spend per period in USD"
    )
    period_type: PeriodType = Field(
        default=PeriodType.DAY,
        description="Budget period type"
    )
    is_active: bool = Field(
        default=True,
        description="Whether limiter is active"
    )
    created_at: Optional[datetime] = Field(
        default=None,
        description="Creation timestamp"
    )
    updated_at: Optional[datetime] = Field(
        default=None,
        description="Last update timestamp"
    )

    model_config = {
        "use_enum_values": True
    }


class LimiterCreateRequest(BaseModel):
    """
    Request model untuk creating new limiter.

    Attributes:
        name: Human-readable name
        budget_limit: Maximum spend per period (USD)
        period_type: Budget period type
        base_url: OpenAI API base URL (optional, defaults to OpenAI)
    """
    name: str = Field(
        min_length=1,
        max_length=100,
        description="Limiter name"
    )
    budget_limit: float = Field(
        gt=0.0,
        description="Budget limit in USD"
    )
    period_type: PeriodType = Field(
        default=PeriodType.DAY,
        description="Period type"
    )
    base_url: str = Field(
        default="https://api.openai.com",
        description="OpenAI API base URL"
    )


class LimiterUpdateRequest(BaseModel):
    """
    Request model untuk updating limiter.

    Attributes:
        name: New name (optional)
        budget_limit: New budget limit (optional)
        period_type: New period type (optional)
        is_active: New active status (optional)
    """
    name: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=100,
        description="New limiter name"
    )
    budget_limit: Optional[float] = Field(
        default=None,
        gt=0.0,
        description="New budget limit in USD"
    )
    period_type: Optional[PeriodType] = Field(
        default=None,
        description="New period type"
    )
    is_active: Optional[bool] = Field(
        default=None,
        description="New active status"
    )


class LimiterUsageStats(BaseModel):
    """
    Usage statistics untuk specific limiter.

    Attributes:
        limiter_id: Limiter identifier
        limiter_name: Limiter name
        period_type: Period type
        budget_limit: Budget limit in USD
        current_spend: Current spend in period (USD)
        remaining_budget: Remaining budget (USD)
        usage_percentage: Percentage of budget used
        period_start: Start of current period
        period_end: End of current period
        total_requests: Number of requests in period
        is_active: Whether limiter is active
    """
    limiter_id: str = Field(description="Limiter ID")
    limiter_name: str = Field(description="Limiter name")
    period_type: str = Field(description="Period type")
    budget_limit: float = Field(ge=0.0, description="Budget limit USD")
    current_spend: float = Field(ge=0.0, description="Current spend USD")
    remaining_budget: float = Field(description="Remaining budget USD")
    usage_percentage: float = Field(ge=0.0, le=100.0, description="Usage percentage")
    period_start: datetime = Field(description="Period start time")
    period_end: datetime = Field(description="Period end time")
    total_requests: int = Field(ge=0, description="Requests in period")
    is_active: bool = Field(description="Is limiter active")
