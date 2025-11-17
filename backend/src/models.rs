use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use sqlx::FromRow;
use uuid::Uuid;

#[derive(Debug, Clone, Serialize, Deserialize, sqlx::Type)]
#[sqlx(type_name = "text", rename_all = "lowercase")]
pub enum PeriodType {
    Minute,
    Hour,
    Day,
    Week,
    Month,
    Year,
}

impl std::fmt::Display for PeriodType {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            PeriodType::Minute => write!(f, "minute"),
            PeriodType::Hour => write!(f, "hour"),
            PeriodType::Day => write!(f, "day"),
            PeriodType::Week => write!(f, "week"),
            PeriodType::Month => write!(f, "month"),
            PeriodType::Year => write!(f, "year"),
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, FromRow)]
pub struct Limiter {
    pub id: String,
    pub name: String,
    pub limiter_code: String,
    pub base_url: String,
    pub budget_limit: f64,
    pub period_type: PeriodType,
    pub is_active: bool,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct CreateLimiterRequest {
    pub name: String,
    pub budget_limit: f64,
    pub period_type: PeriodType,
    pub base_url: Option<String>,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct UpdateLimiterRequest {
    pub name: Option<String>,
    pub budget_limit: Option<f64>,
    pub period_type: Option<PeriodType>,
    pub base_url: Option<String>,
    pub is_active: Option<bool>,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct LimiterResponse {
    pub id: String,
    pub name: String,
    pub limiter_code: String,
    pub base_url: String,
    pub budget_limit: f64,
    pub period_type: PeriodType,
    pub is_active: bool,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
}

impl From<Limiter> for LimiterResponse {
    fn from(limiter: Limiter) -> Self {
        LimiterResponse {
            id: limiter.id,
            name: limiter.name,
            limiter_code: limiter.limiter_code,
            base_url: limiter.base_url,
            budget_limit: limiter.budget_limit,
            period_type: limiter.period_type,
            is_active: limiter.is_active,
            created_at: limiter.created_at,
            updated_at: limiter.updated_at,
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, FromRow)]
pub struct UsageRecord {
    pub id: i64,
    pub user_id: String,
    pub model: String,
    pub prompt_tokens: i32,
    pub completion_tokens: i32,
    pub total_tokens: i32,
    pub cost: f64,
    pub timestamp: DateTime<Utc>,
    pub created_at: DateTime<Utc>,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct LimiterStats {
    pub limiter_id: String,
    pub limiter_name: String,
    pub period_type: PeriodType,
    pub budget_limit: f64,
    pub current_spend: f64,
    pub remaining_budget: f64,
    pub usage_percentage: f64,
    pub period_start: DateTime<Utc>,
    pub period_end: DateTime<Utc>,
    pub total_requests: i64,
    pub is_active: bool,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct UserStats {
    pub user_id: String,
    pub limiter_id: Option<String>,
    pub limiter_name: Option<String>,
    pub total_requests: i64,
    pub total_tokens: i64,
    pub total_cost: f64,
    pub requests_today: i64,
    pub tokens_today: i64,
    pub requests_this_minute: i64,
    pub tokens_this_minute: i64,
    pub last_request: Option<DateTime<Utc>>,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct LoginRequest {
    pub username: String,
    pub password: String,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct LoginResponse {
    pub token: String,
    pub username: String,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct Claims {
    pub sub: String,
    pub exp: i64,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct ModelPricing {
    pub prompt: f64,
    pub completion: f64,
}
