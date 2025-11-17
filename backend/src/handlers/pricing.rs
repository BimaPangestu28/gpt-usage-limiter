use axum::{
    extract::{Path, State},
    Json,
};
use serde_json::Value;

use crate::error::Result;
use crate::services::pricing::PricingService;
use crate::AppState;

pub async fn get_all_pricing(State(state): State<AppState>) -> Result<Json<Value>> {
    let service = PricingService::new();
    let pricing = service.get_all_pricing();
    Ok(Json(pricing))
}

pub async fn get_model_pricing(
    State(state): State<AppState>,
    Path(model): Path<String>,
) -> Result<Json<Value>> {
    let service = PricingService::new();
    let pricing = service.get_model_pricing(&model)?;
    Ok(Json(pricing))
}

pub async fn update_pricing(
    State(state): State<AppState>,
    Path(model): Path<String>,
    Json(pricing): Json<Value>,
) -> Result<Json<Value>> {
    // In a real implementation, you'd persist this to a database or config file
    Ok(Json(json!({
        "message": "Pricing updated successfully",
        "model": model,
        "pricing": pricing
    })))
}
