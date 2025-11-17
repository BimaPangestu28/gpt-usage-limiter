use serde_json::{json, Value};
use std::collections::HashMap;

use crate::error::{AppError, Result};
use crate::models::ModelPricing;

pub struct PricingService;

impl PricingService {
    pub fn new() -> Self {
        Self
    }

    pub fn get_default_pricing() -> HashMap<String, ModelPricing> {
        let mut pricing = HashMap::new();

        // GPT-4o models
        pricing.insert(
            "gpt-4o".to_string(),
            ModelPricing {
                prompt: 0.005,
                completion: 0.015,
            },
        );
        pricing.insert(
            "gpt-4o-mini".to_string(),
            ModelPricing {
                prompt: 0.00015,
                completion: 0.0006,
            },
        );

        // GPT-4 models
        pricing.insert(
            "gpt-4-turbo".to_string(),
            ModelPricing {
                prompt: 0.01,
                completion: 0.03,
            },
        );
        pricing.insert(
            "gpt-4".to_string(),
            ModelPricing {
                prompt: 0.03,
                completion: 0.06,
            },
        );
        pricing.insert(
            "gpt-4-32k".to_string(),
            ModelPricing {
                prompt: 0.06,
                completion: 0.12,
            },
        );

        // GPT-3.5 models
        pricing.insert(
            "gpt-3.5-turbo".to_string(),
            ModelPricing {
                prompt: 0.0005,
                completion: 0.0015,
            },
        );
        pricing.insert(
            "gpt-3.5-turbo-16k".to_string(),
            ModelPricing {
                prompt: 0.003,
                completion: 0.004,
            },
        );

        pricing
    }

    pub fn get_all_pricing(&self) -> Value {
        let pricing = Self::get_default_pricing();
        json!(pricing)
    }

    pub fn get_model_pricing(&self, model: &str) -> Result<Value> {
        let pricing = Self::get_default_pricing();
        pricing
            .get(model)
            .map(|p| json!(p))
            .ok_or_else(|| AppError::NotFound(format!("Pricing not found for model: {}", model)))
    }

    pub fn calculate_cost(&self, model: &str, prompt_tokens: i32, completion_tokens: i32) -> Result<f64> {
        let pricing = Self::get_default_pricing();
        let model_pricing = pricing
            .get(model)
            .ok_or_else(|| AppError::NotFound(format!("Pricing not found for model: {}", model)))?;

        let prompt_cost = (prompt_tokens as f64 / 1000.0) * model_pricing.prompt;
        let completion_cost = (completion_tokens as f64 / 1000.0) * model_pricing.completion;

        Ok(prompt_cost + completion_cost)
    }
}
