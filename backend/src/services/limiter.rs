use std::sync::Arc;

use chrono::{DateTime, Datelike, Duration, Timelike, Utc};

use crate::db::Database;
use crate::error::Result;
use crate::models::{
    CreateLimiterRequest, Limiter, LimiterStats, PeriodType, UpdateLimiterRequest,
};

pub struct LimiterService {
    db: Arc<Database>,
}

impl LimiterService {
    pub fn new(db: Arc<Database>) -> Self {
        Self { db }
    }

    pub async fn create_limiter(&self, req: CreateLimiterRequest) -> Result<Limiter> {
        let base_url = req
            .base_url
            .unwrap_or_else(|| "https://api.openai.com".to_string());

        self.db
            .create_limiter(req.name, req.budget_limit, req.period_type, base_url)
            .await
    }

    pub async fn get_limiter(&self, id: &str) -> Result<Limiter> {
        self.db.get_limiter(id).await
    }

    pub async fn list_limiters(&self) -> Result<Vec<Limiter>> {
        self.db.list_limiters().await
    }

    pub async fn update_limiter(&self, id: &str, req: UpdateLimiterRequest) -> Result<Limiter> {
        self.db.update_limiter(id, req).await
    }

    pub async fn delete_limiter(&self, id: &str) -> Result<()> {
        self.db.delete_limiter(id).await
    }

    pub async fn get_limiter_stats(&self, id: &str) -> Result<LimiterStats> {
        let limiter = self.db.get_limiter(id).await?;
        let (period_start, period_end) = Self::calculate_period(&limiter.period_type);

        let current_spend = self
            .db
            .get_usage_in_period(&limiter.limiter_code, period_start)
            .await?;

        let total_requests = self
            .db
            .get_request_count_in_period(&limiter.limiter_code, period_start)
            .await?;

        let remaining_budget = (limiter.budget_limit - current_spend).max(0.0);
        let usage_percentage = if limiter.budget_limit > 0.0 {
            (current_spend / limiter.budget_limit * 100.0).min(100.0)
        } else {
            0.0
        };

        Ok(LimiterStats {
            limiter_id: limiter.id,
            limiter_name: limiter.name,
            period_type: limiter.period_type,
            budget_limit: limiter.budget_limit,
            current_spend,
            remaining_budget,
            usage_percentage,
            period_start,
            period_end,
            total_requests,
            is_active: limiter.is_active,
        })
    }

    pub fn calculate_period(period_type: &PeriodType) -> (DateTime<Utc>, DateTime<Utc>) {
        let now = Utc::now();

        match period_type {
            PeriodType::Minute => {
                let start = now
                    .with_second(0)
                    .unwrap()
                    .with_nanosecond(0)
                    .unwrap();
                let end = start + Duration::minutes(1);
                (start, end)
            }
            PeriodType::Hour => {
                let start = now
                    .with_minute(0)
                    .unwrap()
                    .with_second(0)
                    .unwrap()
                    .with_nanosecond(0)
                    .unwrap();
                let end = start + Duration::hours(1);
                (start, end)
            }
            PeriodType::Day => {
                let start = now
                    .with_hour(0)
                    .unwrap()
                    .with_minute(0)
                    .unwrap()
                    .with_second(0)
                    .unwrap()
                    .with_nanosecond(0)
                    .unwrap();
                let end = start + Duration::days(1);
                (start, end)
            }
            PeriodType::Week => {
                let start = now
                    .with_hour(0)
                    .unwrap()
                    .with_minute(0)
                    .unwrap()
                    .with_second(0)
                    .unwrap()
                    .with_nanosecond(0)
                    .unwrap();
                let days_since_monday = now.weekday().num_days_from_monday() as i64;
                let start = start - Duration::days(days_since_monday);
                let end = start + Duration::weeks(1);
                (start, end)
            }
            PeriodType::Month => {
                let start = now
                    .with_day(1)
                    .unwrap()
                    .with_hour(0)
                    .unwrap()
                    .with_minute(0)
                    .unwrap()
                    .with_second(0)
                    .unwrap()
                    .with_nanosecond(0)
                    .unwrap();
                let end = if now.month() == 12 {
                    start
                        .with_year(now.year() + 1)
                        .unwrap()
                        .with_month(1)
                        .unwrap()
                } else {
                    start.with_month(now.month() + 1).unwrap()
                };
                (start, end)
            }
            PeriodType::Year => {
                let start = now
                    .with_month(1)
                    .unwrap()
                    .with_day(1)
                    .unwrap()
                    .with_hour(0)
                    .unwrap()
                    .with_minute(0)
                    .unwrap()
                    .with_second(0)
                    .unwrap()
                    .with_nanosecond(0)
                    .unwrap();
                let end = start.with_year(now.year() + 1).unwrap();
                (start, end)
            }
        }
    }
}
