use std::sync::Arc;

use reqwest::Client;
use serde_json::{json, Value};

use crate::config::Config;
use crate::db::Database;
use crate::error::{AppError, Result};
use crate::services::limiter::LimiterService;
use crate::services::pricing::PricingService;

pub struct ProxyService {
    db: Arc<Database>,
    config: Arc<Config>,
    client: Client,
}

impl ProxyService {
    pub fn new(db: Arc<Database>, config: Arc<Config>) -> Self {
        Self {
            db,
            config,
            client: Client::new(),
        }
    }

    pub async fn proxy_request(
        &self,
        limiter_code: &str,
        path: &str,
        api_key: String,
        body: Value,
    ) -> Result<Value> {
        // Get limiter configuration
        let limiter = self.db.get_limiter_by_code(limiter_code).await?;

        // Check if limiter is active
        if !limiter.is_active {
            return Err(AppError::BadRequest("Limiter is not active".to_string()));
        }

        // Check budget limit
        let (period_start, _) = LimiterService::calculate_period(&limiter.period_type);
        let current_spend = self
            .db
            .get_usage_in_period(limiter_code, period_start)
            .await?;

        if current_spend >= limiter.budget_limit {
            let remaining_budget = 0.0;
            let usage_percentage = (current_spend / limiter.budget_limit * 100.0).min(100.0);

            return Err(AppError::BudgetExceeded(format!(
                "Budget limit exceeded: ${:.2}/${:.2} per {}. Current usage: {:.1}%",
                current_spend, limiter.budget_limit, limiter.period_type, usage_percentage
            )));
        }

        // Forward request to OpenAI
        let url = format!("{}/v1/{}", limiter.base_url, path);

        let response = self
            .client
            .post(&url)
            .header("Authorization", format!("Bearer {}", api_key))
            .header("Content-Type", "application/json")
            .json(&body)
            .send()
            .await
            .map_err(|e| AppError::Proxy(format!("Failed to forward request: {}", e)))?;

        if !response.status().is_success() {
            let status = response.status();
            let error_text = response
                .text()
                .await
                .unwrap_or_else(|_| "Unknown error".to_string());
            return Err(AppError::Proxy(format!(
                "OpenAI API error ({}): {}",
                status, error_text
            )));
        }

        let response_body: Value = response
            .json()
            .await
            .map_err(|e| AppError::Proxy(format!("Failed to parse response: {}", e)))?;

        // Extract usage information
        if let Some(usage) = response_body.get("usage") {
            let model = body
                .get("model")
                .and_then(|m| m.as_str())
                .unwrap_or("unknown");

            let prompt_tokens = usage
                .get("prompt_tokens")
                .and_then(|t| t.as_i64())
                .unwrap_or(0) as i32;

            let completion_tokens = usage
                .get("completion_tokens")
                .and_then(|t| t.as_i64())
                .unwrap_or(0) as i32;

            let total_tokens = usage
                .get("total_tokens")
                .and_then(|t| t.as_i64())
                .unwrap_or(0) as i32;

            // Calculate cost
            let pricing_service = PricingService::new();
            let cost = pricing_service.calculate_cost(model, prompt_tokens, completion_tokens)?;

            // Record usage
            self.db
                .record_usage(
                    limiter_code.to_string(),
                    model.to_string(),
                    prompt_tokens,
                    completion_tokens,
                    total_tokens,
                    cost,
                )
                .await?;
        }

        Ok(response_body)
    }
}
