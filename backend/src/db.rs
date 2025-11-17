use crate::error::{AppError, Result};
use crate::models::{Limiter, PeriodType, UpdateLimiterRequest, UsageRecord};
use chrono::{DateTime, Utc};
use sqlx::{sqlite::SqlitePoolOptions, SqlitePool};
use uuid::Uuid;

pub struct Database {
    pool: SqlitePool,
}

impl Database {
    pub async fn new(database_url: &str) -> Result<Self> {
        let pool = SqlitePoolOptions::new()
            .max_connections(5)
            .connect(database_url)
            .await?;

        Ok(Database { pool })
    }

    pub async fn run_migrations(&self) -> Result<()> {
        sqlx::migrate!("./migrations").run(&self.pool).await?;
        Ok(())
    }

    // Limiter operations
    pub async fn create_limiter(
        &self,
        name: String,
        budget_limit: f64,
        period_type: PeriodType,
        base_url: String,
    ) -> Result<Limiter> {
        let id = Uuid::new_v4().to_string();
        let limiter_code = Self::generate_limiter_code();
        let now = Utc::now();

        let limiter = sqlx::query_as::<_, Limiter>(
            r#"
            INSERT INTO limiters (id, name, limiter_code, base_url, budget_limit, period_type, is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
            RETURNING *
            "#,
        )
        .bind(&id)
        .bind(&name)
        .bind(&limiter_code)
        .bind(&base_url)
        .bind(budget_limit)
        .bind(&period_type)
        .bind(now)
        .bind(now)
        .fetch_one(&self.pool)
        .await?;

        Ok(limiter)
    }

    pub async fn get_limiter(&self, id: &str) -> Result<Limiter> {
        let limiter = sqlx::query_as::<_, Limiter>(
            "SELECT * FROM limiters WHERE id = ?"
        )
        .bind(id)
        .fetch_optional(&self.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("Limiter not found".to_string()))?;

        Ok(limiter)
    }

    pub async fn get_limiter_by_code(&self, limiter_code: &str) -> Result<Limiter> {
        let limiter = sqlx::query_as::<_, Limiter>(
            "SELECT * FROM limiters WHERE limiter_code = ?"
        )
        .bind(limiter_code)
        .fetch_optional(&self.pool)
        .await?
        .ok_or_else(|| AppError::NotFound("Limiter not found".to_string()))?;

        Ok(limiter)
    }

    pub async fn list_limiters(&self) -> Result<Vec<Limiter>> {
        let limiters = sqlx::query_as::<_, Limiter>(
            "SELECT * FROM limiters ORDER BY created_at DESC"
        )
        .fetch_all(&self.pool)
        .await?;

        Ok(limiters)
    }

    pub async fn update_limiter(&self, id: &str, update: UpdateLimiterRequest) -> Result<Limiter> {
        let mut limiter = self.get_limiter(id).await?;

        if let Some(name) = update.name {
            limiter.name = name;
        }
        if let Some(budget_limit) = update.budget_limit {
            limiter.budget_limit = budget_limit;
        }
        if let Some(period_type) = update.period_type {
            limiter.period_type = period_type;
        }
        if let Some(base_url) = update.base_url {
            limiter.base_url = base_url;
        }
        if let Some(is_active) = update.is_active {
            limiter.is_active = is_active;
        }

        let now = Utc::now();
        let updated_limiter = sqlx::query_as::<_, Limiter>(
            r#"
            UPDATE limiters
            SET name = ?, budget_limit = ?, period_type = ?, base_url = ?, is_active = ?, updated_at = ?
            WHERE id = ?
            RETURNING *
            "#,
        )
        .bind(&limiter.name)
        .bind(limiter.budget_limit)
        .bind(&limiter.period_type)
        .bind(&limiter.base_url)
        .bind(limiter.is_active)
        .bind(now)
        .bind(id)
        .fetch_one(&self.pool)
        .await?;

        Ok(updated_limiter)
    }

    pub async fn delete_limiter(&self, id: &str) -> Result<()> {
        let result = sqlx::query("DELETE FROM limiters WHERE id = ?")
            .bind(id)
            .execute(&self.pool)
            .await?;

        if result.rows_affected() == 0 {
            return Err(AppError::NotFound("Limiter not found".to_string()));
        }

        Ok(())
    }

    // Usage record operations
    pub async fn record_usage(
        &self,
        user_id: String,
        model: String,
        prompt_tokens: i32,
        completion_tokens: i32,
        total_tokens: i32,
        cost: f64,
    ) -> Result<UsageRecord> {
        let timestamp = Utc::now();

        let record = sqlx::query_as::<_, UsageRecord>(
            r#"
            INSERT INTO usage_records (user_id, model, prompt_tokens, completion_tokens, total_tokens, cost, timestamp, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            RETURNING *
            "#,
        )
        .bind(&user_id)
        .bind(&model)
        .bind(prompt_tokens)
        .bind(completion_tokens)
        .bind(total_tokens)
        .bind(cost)
        .bind(timestamp)
        .bind(timestamp)
        .fetch_one(&self.pool)
        .await?;

        Ok(record)
    }

    pub async fn get_usage_in_period(
        &self,
        limiter_code: &str,
        period_start: DateTime<Utc>,
    ) -> Result<f64> {
        let result: (f64,) = sqlx::query_as(
            "SELECT COALESCE(SUM(cost), 0.0) FROM usage_records WHERE user_id = ? AND timestamp >= ?"
        )
        .bind(limiter_code)
        .bind(period_start)
        .fetch_one(&self.pool)
        .await?;

        Ok(result.0)
    }

    pub async fn get_request_count_in_period(
        &self,
        limiter_code: &str,
        period_start: DateTime<Utc>,
    ) -> Result<i64> {
        let result: (i64,) = sqlx::query_as(
            "SELECT COUNT(*) FROM usage_records WHERE user_id = ? AND timestamp >= ?"
        )
        .bind(limiter_code)
        .bind(period_start)
        .fetch_one(&self.pool)
        .await?;

        Ok(result.0)
    }

    pub async fn get_user_stats(&self, user_id: &str) -> Result<Vec<(String, i64, i64, f64)>> {
        let stats = sqlx::query_as(
            r#"
            SELECT
                user_id,
                COUNT(*) as total_requests,
                COALESCE(SUM(total_tokens), 0) as total_tokens,
                COALESCE(SUM(cost), 0.0) as total_cost
            FROM usage_records
            WHERE user_id = ?
            GROUP BY user_id
            "#,
        )
        .bind(user_id)
        .fetch_all(&self.pool)
        .await?;

        Ok(stats)
    }

    pub async fn get_all_user_stats(&self) -> Result<Vec<(String, i64, i64, f64)>> {
        let stats = sqlx::query_as(
            r#"
            SELECT
                user_id,
                COUNT(*) as total_requests,
                COALESCE(SUM(total_tokens), 0) as total_tokens,
                COALESCE(SUM(cost), 0.0) as total_cost
            FROM usage_records
            GROUP BY user_id
            ORDER BY total_cost DESC
            "#,
        )
        .fetch_all(&self.pool)
        .await?;

        Ok(stats)
    }

    fn generate_limiter_code() -> String {
        use rand::Rng;
        const CHARSET: &[u8] = b"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
        let mut rng = rand::thread_rng();

        (0..16)
            .map(|_| {
                let idx = rng.gen_range(0..CHARSET.len());
                CHARSET[idx] as char
            })
            .collect()
    }
}
