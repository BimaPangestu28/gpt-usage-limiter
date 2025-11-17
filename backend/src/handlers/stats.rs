use axum::{
    extract::{Path, State},
    Json,
};

use crate::error::Result;
use crate::models::UserStats;
use crate::services::stats::StatsService;
use crate::AppState;

pub async fn get_all_stats(State(state): State<AppState>) -> Result<Json<Vec<UserStats>>> {
    let service = StatsService::new(state.db.clone());
    let stats = service.get_all_stats().await?;
    Ok(Json(stats))
}

pub async fn get_user_stats(
    State(state): State<AppState>,
    Path(user_id): Path<String>,
) -> Result<Json<UserStats>> {
    let service = StatsService::new(state.db.clone());
    let stats = service.get_user_stats(&user_id).await?;
    Ok(Json(stats))
}
