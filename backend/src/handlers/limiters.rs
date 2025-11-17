use axum::{
    extract::{Path, State},
    Json,
};

use crate::error::Result;
use crate::models::{
    CreateLimiterRequest, LimiterResponse, LimiterStats, UpdateLimiterRequest,
};
use crate::services::limiter::LimiterService;
use crate::AppState;

pub async fn create_limiter(
    State(state): State<AppState>,
    Json(payload): Json<CreateLimiterRequest>,
) -> Result<Json<LimiterResponse>> {
    let service = LimiterService::new(state.db.clone());
    let limiter = service.create_limiter(payload).await?;
    Ok(Json(limiter.into()))
}

pub async fn get_limiter(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> Result<Json<LimiterResponse>> {
    let service = LimiterService::new(state.db.clone());
    let limiter = service.get_limiter(&id).await?;
    Ok(Json(limiter.into()))
}

pub async fn list_limiters(State(state): State<AppState>) -> Result<Json<Vec<LimiterResponse>>> {
    let service = LimiterService::new(state.db.clone());
    let limiters = service.list_limiters().await?;
    let responses: Vec<LimiterResponse> = limiters.into_iter().map(|l| l.into()).collect();
    Ok(Json(responses))
}

pub async fn update_limiter(
    State(state): State<AppState>,
    Path(id): Path<String>,
    Json(payload): Json<UpdateLimiterRequest>,
) -> Result<Json<LimiterResponse>> {
    let service = LimiterService::new(state.db.clone());
    let limiter = service.update_limiter(&id, payload).await?;
    Ok(Json(limiter.into()))
}

pub async fn delete_limiter(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> Result<Json<()>> {
    let service = LimiterService::new(state.db.clone());
    service.delete_limiter(&id).await?;
    Ok(Json(()))
}

pub async fn get_limiter_stats(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> Result<Json<LimiterStats>> {
    let service = LimiterService::new(state.db.clone());
    let stats = service.get_limiter_stats(&id).await?;
    Ok(Json(stats))
}
