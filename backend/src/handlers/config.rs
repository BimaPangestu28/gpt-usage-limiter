use axum::{extract::State, Json};
use serde_json::{json, Value};

use crate::error::Result;
use crate::AppState;

pub async fn get_config(State(state): State<AppState>) -> Result<Json<Value>> {
    Ok(Json(json!({
        "rate_limit": {
            "requests_per_minute": 60,
            "tokens_per_minute": 90000,
            "requests_per_day": 1000,
            "tokens_per_day": 2000000
        }
    })))
}

pub async fn update_config(
    State(state): State<AppState>,
    Json(config): Json<Value>,
) -> Result<Json<Value>> {
    // In a real implementation, you'd persist this to a database or config file
    Ok(Json(json!({
        "message": "Configuration updated successfully",
        "config": config
    })))
}
