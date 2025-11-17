use std::sync::Arc;

use chrono::{Duration, Utc};

use crate::db::Database;
use crate::error::{AppError, Result};
use crate::models::UserStats;

pub struct StatsService {
    db: Arc<Database>,
}

impl StatsService {
    pub fn new(db: Arc<Database>) -> Self {
        Self { db }
    }

    pub async fn get_all_stats(&self) -> Result<Vec<UserStats>> {
        let all_stats = self.db.get_all_user_stats().await?;

        let mut result = Vec::new();
        for (user_id, total_requests, total_tokens, total_cost) in all_stats {
            let stats = UserStats {
                user_id,
                limiter_id: None,
                limiter_name: None,
                total_requests,
                total_tokens,
                total_cost,
                requests_today: 0,
                tokens_today: 0,
                requests_this_minute: 0,
                tokens_this_minute: 0,
                last_request: None,
            };
            result.push(stats);
        }

        Ok(result)
    }

    pub async fn get_user_stats(&self, user_id: &str) -> Result<UserStats> {
        let stats = self.db.get_user_stats(user_id).await?;

        if stats.is_empty() {
            return Err(AppError::NotFound("User stats not found".to_string()));
        }

        let (user_id, total_requests, total_tokens, total_cost) = &stats[0];

        Ok(UserStats {
            user_id: user_id.clone(),
            limiter_id: None,
            limiter_name: None,
            total_requests: *total_requests,
            total_tokens: *total_tokens,
            total_cost: *total_cost,
            requests_today: 0,
            tokens_today: 0,
            requests_this_minute: 0,
            tokens_this_minute: 0,
            last_request: None,
        })
    }
}
