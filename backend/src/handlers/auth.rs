use axum::{extract::State, http::StatusCode, Extension, Json};
use bcrypt::{hash, verify, DEFAULT_COST};
use chrono::Utc;
use jsonwebtoken::{encode, EncodingKey, Header};
use serde_json::{json, Value};

use crate::error::{AppError, Result};
use crate::models::{Claims, LoginRequest, LoginResponse};
use crate::AppState;

pub async fn login(
    State(state): State<AppState>,
    Json(payload): Json<LoginRequest>,
) -> Result<Json<LoginResponse>> {
    // Verify credentials
    if payload.username != state.config.admin_username {
        return Err(AppError::Auth("Invalid credentials".to_string()));
    }

    // For simplicity, we're comparing plain text passwords here
    // In production, you'd want to hash the password in the config as well
    if payload.password != state.config.admin_password {
        return Err(AppError::Auth("Invalid credentials".to_string()));
    }

    // Generate JWT token
    let expiration = Utc::now()
        .checked_add_signed(chrono::Duration::hours(state.config.jwt_expire_hours))
        .expect("valid timestamp")
        .timestamp();

    let claims = Claims {
        sub: payload.username.clone(),
        exp: expiration,
    };

    let token = encode(
        &Header::default(),
        &claims,
        &EncodingKey::from_secret(state.config.jwt_secret.as_bytes()),
    )
    .map_err(|e| AppError::Internal(format!("Failed to generate token: {}", e)))?;

    Ok(Json(LoginResponse {
        token,
        username: payload.username,
    }))
}

pub async fn logout() -> Result<Json<Value>> {
    Ok(Json(json!({
        "message": "Logged out successfully"
    })))
}

pub async fn me(Extension(username): Extension<String>) -> Result<Json<Value>> {
    Ok(Json(json!({
        "username": username
    })))
}
