mod config;
mod db;
mod error;
mod handlers;
mod middleware;
mod models;
mod services;

use axum::{
    routing::{delete, get, post, put},
    Router,
};
use std::sync::Arc;
use tower_http::cors::{Any, CorsLayer};
use tower_http::trace::TraceLayer;
use tracing_subscriber::{layer::SubscriberExt, util::SubscriberInitExt};

use crate::config::Config;
use crate::db::Database;

#[derive(Clone)]
pub struct AppState {
    pub db: Arc<Database>,
    pub config: Arc<Config>,
}

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    // Initialize tracing
    tracing_subscriber::registry()
        .with(
            tracing_subscriber::EnvFilter::try_from_default_env()
                .unwrap_or_else(|_| "gpt_usage_limiter=debug,tower_http=debug".into()),
        )
        .with(tracing_subscriber::fmt::layer())
        .init();

    // Load configuration
    dotenvy::dotenv().ok();
    let config = Arc::new(Config::from_env()?);

    // Initialize database
    let db = Arc::new(Database::new(&config.database_url).await?);
    db.run_migrations().await?;

    // Create app state
    let state = AppState {
        db: db.clone(),
        config: config.clone(),
    };

    // Configure CORS
    let cors = CorsLayer::new()
        .allow_origin(Any)
        .allow_methods(Any)
        .allow_headers(Any);

    // Build API routes
    let api_routes = Router::new()
        // Authentication
        .route("/auth/login", post(handlers::auth::login))
        .route("/auth/logout", post(handlers::auth::logout))
        .route("/auth/me", get(handlers::auth::me))
        // Limiters
        .route("/limiters", post(handlers::limiters::create_limiter))
        .route("/limiters", get(handlers::limiters::list_limiters))
        .route("/limiters/:id", get(handlers::limiters::get_limiter))
        .route("/limiters/:id", put(handlers::limiters::update_limiter))
        .route("/limiters/:id", delete(handlers::limiters::delete_limiter))
        .route(
            "/limiters/:id/stats",
            get(handlers::limiters::get_limiter_stats),
        )
        // Statistics
        .route("/stats", get(handlers::stats::get_all_stats))
        .route("/stats/:user_id", get(handlers::stats::get_user_stats))
        // Pricing
        .route("/pricing", get(handlers::pricing::get_all_pricing))
        .route("/pricing/:model", get(handlers::pricing::get_model_pricing))
        .route("/pricing/:model", post(handlers::pricing::update_pricing))
        // Config
        .route("/config", get(handlers::config::get_config))
        .route("/config", post(handlers::config::update_config))
        .layer(axum::middleware::from_fn_with_state(
            state.clone(),
            middleware::auth::auth_middleware,
        ));

    // Build application router
    let app = Router::new()
        .route("/health", get(handlers::health::health_check))
        // Proxy endpoint - catch-all for OpenAI requests
        .route("/v1/:limiter_code/*path",
            post(handlers::proxy::proxy_request)
            .get(handlers::proxy::proxy_request)
            .put(handlers::proxy::proxy_request)
            .delete(handlers::proxy::proxy_request)
            .patch(handlers::proxy::proxy_request)
        )
        .nest("/api", api_routes)
        .layer(cors)
        .layer(TraceLayer::new_for_http())
        .with_state(state);

    // Start server
    let addr = format!("{}:{}", config.host, config.port);
    let listener = tokio::net::TcpListener::bind(&addr).await?;
    tracing::info!("Server listening on {}", addr);

    axum::serve(listener, app).await?;

    Ok(())
}
