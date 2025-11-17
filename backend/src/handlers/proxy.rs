use axum::{
    body::Body,
    extract::{Path, Request, State},
    http::{header, HeaderMap, StatusCode},
    response::{IntoResponse, Response},
    Json,
};
use serde_json::{json, Value};

use crate::error::{AppError, Result};
use crate::services::proxy::ProxyService;
use crate::AppState;

pub async fn proxy_request(
    State(state): State<AppState>,
    Path((limiter_code, path)): Path<(String, String)>,
    headers: HeaderMap,
    req: Request,
) -> Result<Response> {
    let service = ProxyService::new(state.db.clone(), state.config.clone());

    // Extract request body
    let body_bytes = axum::body::to_bytes(req.into_body(), usize::MAX)
        .await
        .map_err(|e| AppError::BadRequest(format!("Failed to read request body: {}", e)))?;

    let body: Value = if body_bytes.is_empty() {
        json!({})
    } else {
        serde_json::from_slice(&body_bytes)
            .map_err(|e| AppError::BadRequest(format!("Invalid JSON: {}", e)))?
    };

    // Extract API key from Authorization header
    let api_key = headers
        .get(header::AUTHORIZATION)
        .and_then(|h| h.to_str().ok())
        .and_then(|s| s.strip_prefix("Bearer "))
        .ok_or_else(|| AppError::Auth("Missing or invalid API key".to_string()))?
        .to_string();

    // Process the proxy request
    let response = service
        .proxy_request(&limiter_code, &path, api_key, body)
        .await?;

    Ok(Json(response).into_response())
}
