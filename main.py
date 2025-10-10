"""
GPT Usage Limiter - Application Entry Point.

Clean, production-ready proxy server untuk OpenAI API dengan rate limiting.
"""
import json
import logging
from datetime import datetime, timedelta

import httpx
import uvicorn
from fastapi import Cookie, Depends, FastAPI, Form, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from itsdangerous import BadSignature, SignatureExpired, TimestampSigner
from passlib.context import CryptContext

# Application imports
from app.core import settings
from app.models import (
    LimiterConfig,
    LimiterCreateRequest,
    LimiterUpdateRequest,
    RateLimitConfig,
)
from app.services import (
    InMemoryStorage,
    RateLimiter,
    RedisStorage,
    SQLiteStorage,
    pricing_manager,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Initialize storage based on configuration
if settings.storage_type == "sqlite":
    storage = SQLiteStorage(settings.sqlite_db_path)
    logger.info(f"💾 Using SQLite storage: {settings.sqlite_db_path}")
elif settings.storage_type == "redis":
    storage = RedisStorage(settings.redis_url)
    logger.info(f"💾 Using Redis storage: {settings.redis_url}")
else:
    storage = InMemoryStorage()
    logger.warning("💾 Using In-Memory storage (data lost on restart)")

# Create rate limit configuration
rate_limit_config = RateLimitConfig(
    requests_per_minute=settings.rate_limit_requests_per_minute,
    tokens_per_minute=settings.rate_limit_tokens_per_minute,
    requests_per_day=settings.rate_limit_requests_per_day,
    tokens_per_day=settings.rate_limit_tokens_per_day,
)

# Initialize rate limiter
rate_limiter = RateLimiter(storage, rate_limit_config)

# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Transparent proxy server untuk OpenAI API dengan rate limiting",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Startup event - seed initial data
@app.on_event("startup")
async def startup_event():
    """Initialize application with seed data on startup."""
    logger.info("🌱 Checking for seed data initialization...")

    # Check if we already have limiters
    existing_limiters = await storage.get_all_limiters()

    if len(existing_limiters) == 0:
        logger.info("📝 No limiters found. Creating demo limiters...")

        # Create demo limiters
        demo_limiters = [
            {
                "name": "Demo - Free Tier ($5/day)",
                "budget_limit": 5.0,
                "period_type": "day",
                "base_url": "https://api.openai.com",
                "description": "Free tier with $5 daily limit"
            },
            {
                "name": "Demo - Pro Tier ($50/month)",
                "budget_limit": 50.0,
                "period_type": "month",
                "base_url": "https://api.openai.com",
                "description": "Pro tier with $50 monthly limit"
            },
            {
                "name": "Demo - Testing ($1/hour)",
                "budget_limit": 1.0,
                "period_type": "hour",
                "base_url": "https://api.openai.com",
                "description": "Hourly limit for testing"
            }
        ]

        for demo in demo_limiters:
            try:
                limiter_config = LimiterConfig(
                    name=demo["name"],
                    budget_limit=demo["budget_limit"],
                    period_type=demo["period_type"],
                    base_url=demo["base_url"],
                    is_active=True,
                )
                created = await storage.create_limiter(limiter_config)
                logger.info(f"✅ Created demo limiter: {created.name}")
            except Exception as e:
                logger.error(f"❌ Failed to create demo limiter {demo['name']}: {e}")
    else:
        logger.info(f"✅ Found {len(existing_limiters)} existing limiter(s). Skipping seed.")

    logger.info("🎉 Startup initialization complete!")


# Exception handler for authentication redirects
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions, redirect to login for 401."""
    if exc.status_code == 401 and request.url.path not in ["/login", "/api/auth/login"]:
        if "application/json" not in request.headers.get("accept", ""):
            return RedirectResponse(url="/login", status_code=302)

    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )


# Authentication setup
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
signer = TimestampSigner(settings.session_secret_key)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against hash."""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Hash password."""
    return pwd_context.hash(password)


def create_session_token(username: str) -> str:
    """Create signed session token."""
    return signer.sign(username).decode()


def verify_session_token(token: str, max_age: int = None) -> str | None:
    """Verify and extract username from session token."""
    try:
        if max_age is None:
            max_age = settings.session_expire_minutes * 60
        username = signer.unsign(token, max_age=max_age).decode()
        return username
    except (BadSignature, SignatureExpired):
        return None


async def get_current_user(session: str | None = Cookie(default=None)) -> str:
    """Dependency to get current authenticated user."""
    if not session:
        raise HTTPException(
            status_code=401,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    username = verify_session_token(session)
    if not username:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired session",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return username


# Utility functions
def extract_api_key(request: Request) -> str | None:
    """
    Extract API key dari Authorization header.

    Args:
        request: FastAPI request object

    Returns:
        API key string or None if not found
    """
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:]  # Remove "Bearer " prefix
    return None


def extract_user_id(request: Request) -> str:
    """
    Extract user identifier dari request.

    Priority:
    1. Full API key from Authorization header
    2. Client IP address

    Args:
        request: FastAPI request object

    Returns:
        User identifier string
    """
    api_key = extract_api_key(request)
    if api_key:
        return api_key

    # Fallback to IP address
    client_ip = request.client.host if request.client else "unknown"
    return f"ip_{client_ip}"


async def estimate_tokens(body: dict) -> int:
    """
    Estimate number of tokens dari request body.

    Simple heuristic: ~4 characters per token.

    Args:
        body: Request body dictionary

    Returns:
        Estimated token count
    """
    if "messages" in body:
        total_chars = sum(len(msg.get("content", "")) for msg in body["messages"])
        return total_chars // 4

    if "prompt" in body:
        return len(body["prompt"]) // 4

    return 0


# Authentication Routes
@app.get("/login", response_class=HTMLResponse)
async def login_page(session: str | None = Cookie(default=None)):
    """Serve login page."""
    if session and verify_session_token(session):
        return RedirectResponse(url="/", status_code=302)

    try:
        with open("static/login.html", "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    except FileNotFoundError:
        return HTMLResponse(content="<h1>Login page not found</h1>", status_code=404)


@app.post("/api/auth/login")
async def login(username: str = Form(...), password: str = Form(...)):
    """Handle login request."""
    if username != settings.admin_username or password != settings.admin_password:
        raise HTTPException(status_code=401, detail="Invalid username or password")

    session_token = create_session_token(username)

    response = JSONResponse(content={"message": "Login successful"})
    response.set_cookie(
        key="session",
        value=session_token,
        httponly=True,
        max_age=settings.session_expire_minutes * 60,
        samesite="lax",
    )

    logger.info(f"User {username} logged in")
    return response


@app.post("/api/auth/logout")
async def logout():
    """Handle logout request."""
    response = JSONResponse(content={"message": "Logout successful"})
    response.delete_cookie("session")
    return response


# API Routes
@app.get("/", response_class=HTMLResponse)
async def serve_dashboard(current_user: str = Depends(get_current_user)):
    """Serve management UI dashboard (protected)."""
    try:
        with open("static/index.html", "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    except FileNotFoundError:
        logger.error("Dashboard HTML not found")
        return HTMLResponse(
            content="<h1>Dashboard not found</h1>",
            status_code=404,
        )


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": settings.app_name,
        "version": settings.app_version,
    }


@app.get("/api/stats")
async def get_all_stats(current_user: str = Depends(get_current_user)):
    """Get statistics untuk all users (protected)."""
    stats = await storage.get_all_stats()
    return {"stats": [stat.model_dump() for stat in stats]}


@app.get("/api/stats/{user_id}")
async def get_user_stats(user_id: str, current_user: str = Depends(get_current_user)):
    """Get statistics untuk specific user (protected)."""
    stats = await storage.get_user_stats(user_id)
    return stats.model_dump()


@app.get("/api/config")
async def get_config(current_user: str = Depends(get_current_user)):
    """Get current rate limit configuration (protected)."""
    return rate_limit_config.model_dump()


@app.post("/api/config")
async def update_config(config: RateLimitConfig, current_user: str = Depends(get_current_user)):
    """Update rate limit configuration (protected)."""
    global rate_limit_config, rate_limiter

    rate_limit_config = config
    rate_limiter = RateLimiter(storage, rate_limit_config)

    logger.info(f"Rate limit configuration updated: {config}")
    return {"message": "Configuration updated", "config": config.model_dump()}


# Limiter Management Endpoints


@app.post("/api/limiters")
async def create_limiter(request: LimiterCreateRequest, current_user: str = Depends(get_current_user)):
    """Create new limiter dengan unique API key dan budget limit (protected)."""
    try:
        limiter_config = LimiterConfig(
            name=request.name,
            budget_limit=request.budget_limit,
            period_type=request.period_type,
            base_url=request.base_url,
            is_active=True,
        )

        created_limiter = await storage.create_limiter(limiter_config)
        logger.info(f"Limiter created: {created_limiter.name} ({created_limiter.id})")

        return {
            "message": "Limiter created successfully",
            "limiter": created_limiter.model_dump(),
        }

    except Exception as e:
        logger.error(f"Failed to create limiter: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create limiter: {str(e)}")


@app.get("/api/limiters")
async def get_all_limiters(current_user: str = Depends(get_current_user)):
    """Get all limiter configurations (protected)."""
    limiters = await storage.get_all_limiters()
    return {"limiters": [limiter.model_dump() for limiter in limiters]}


@app.get("/api/limiters/{limiter_id}")
async def get_limiter(limiter_id: str, current_user: str = Depends(get_current_user)):
    """Get specific limiter configuration by ID (protected)."""
    limiter = await storage.get_limiter_by_id(limiter_id)

    if not limiter:
        raise HTTPException(status_code=404, detail="Limiter not found")

    return limiter.model_dump()


@app.put("/api/limiters/{limiter_id}")
async def update_limiter(limiter_id: str, request: LimiterUpdateRequest, current_user: str = Depends(get_current_user)):
    """Update limiter configuration (protected)."""
    # Build updates dict from request
    updates = {}
    if request.name is not None:
        updates["name"] = request.name
    if request.budget_limit is not None:
        updates["budget_limit"] = request.budget_limit
    if request.period_type is not None:
        updates["period_type"] = request.period_type
    if request.is_active is not None:
        updates["is_active"] = request.is_active

    updated_limiter = await storage.update_limiter(limiter_id, updates)

    if not updated_limiter:
        raise HTTPException(status_code=404, detail="Limiter not found")

    logger.info(f"Limiter updated: {updated_limiter.name} ({limiter_id})")
    return {
        "message": "Limiter updated successfully",
        "limiter": updated_limiter.model_dump(),
    }


@app.delete("/api/limiters/{limiter_id}")
async def delete_limiter(limiter_id: str, current_user: str = Depends(get_current_user)):
    """Delete limiter configuration (protected)."""
    deleted = await storage.delete_limiter(limiter_id)

    if not deleted:
        raise HTTPException(status_code=404, detail="Limiter not found")

    logger.info(f"Limiter deleted: {limiter_id}")
    return {"message": "Limiter deleted successfully"}


@app.get("/api/limiters/{limiter_id}/stats")
async def get_limiter_stats(limiter_id: str, current_user: str = Depends(get_current_user)):
    """Get usage statistics untuk specific limiter (protected)."""
    limiter = await storage.get_limiter_by_id(limiter_id)

    if not limiter:
        raise HTTPException(status_code=404, detail="Limiter not found")

    # Calculate period start
    period_start = rate_limiter._get_period_start(limiter.period_type)
    period_end = rate_limiter._get_period_end(period_start, limiter.period_type)

    # Get current spending
    current_spend = await storage.get_cost_for_period(limiter.limiter_code, period_start)

    # Calculate stats
    remaining_budget = max(0, limiter.budget_limit - current_spend)
    usage_percentage = (current_spend / limiter.budget_limit * 100) if limiter.budget_limit > 0 else 0

    # Get request count for period
    # Note: We'll use the limiter's code as user_id
    from datetime import datetime
    seconds_in_period = int((period_end - period_start).total_seconds())
    total_requests = await storage.get_usage_count(limiter.limiter_code, seconds_in_period)

    # Import PeriodType for type checking
    from app.models import PeriodType

    return {
        "limiter_id": limiter.id,
        "limiter_name": limiter.name,
        "period_type": limiter.period_type.value if isinstance(limiter.period_type, PeriodType) else limiter.period_type,
        "budget_limit": limiter.budget_limit,
        "current_spend": current_spend,
        "remaining_budget": remaining_budget,
        "usage_percentage": usage_percentage,
        "period_start": period_start.isoformat(),
        "period_end": period_end.isoformat(),
        "total_requests": total_requests,
        "is_active": limiter.is_active,
    }


# Pricing Endpoints


@app.get("/api/pricing")
async def get_all_pricing():
    """Get pricing untuk all models."""
    models = pricing_manager.list_all_models()
    return {"pricing": models}


@app.get("/api/pricing/{model}")
async def get_model_pricing(model: str, provider: str = "openai"):
    """Get pricing untuk specific model."""
    pricing = pricing_manager.get_model_pricing(model, provider)
    return {
        "model": model,
        "provider": provider,
        "pricing": pricing,
    }


@app.post("/api/pricing/{model}")
async def update_model_pricing(
    model: str, prompt_price: float, completion_price: float
):
    """Update pricing untuk specific model."""
    pricing_manager.update_model_pricing(model, prompt_price, completion_price)
    logger.info(f"Pricing updated for {model}")
    return {
        "message": "Pricing updated",
        "model": model,
        "pricing": {"prompt": prompt_price, "completion": completion_price},
    }


@app.api_route("/v1/{limiter_code}/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy_to_openai(limiter_code: str, path: str, request: Request):
    """
    Proxy endpoint untuk OpenAI API dengan budget limiting.

    Flow:
    1. Extract limiter code from URL path
    2. Check if limiter exists and is active
    3. Check budget limits for this limiter
    4. Forward request ke OpenAI with user's own API key
    5. Record usage statistics
    6. Return response

    Args:
        limiter_code: Unique limiter code from URL
        path: API endpoint path
        request: FastAPI request object

    Returns:
        JSONResponse dengan OpenAI response or error
    """
    # Get limiter config by code from URL
    limiter_config = await storage.get_limiter_by_code(limiter_code)

    if not limiter_config:
        raise HTTPException(
            status_code=404,
            detail=f"Limiter not found: {limiter_code}"
        )

    # Parse request body
    body = None
    if request.method in ["POST", "PUT", "PATCH"]:
        try:
            body = await request.json()
        except json.JSONDecodeError:
            body = {}

    # Check budget limits for this limiter
    logger.debug(f"Using limiter: {limiter_config.name} ({limiter_config.id})")
    limit_status = await rate_limiter.check_budget_limit(limiter_config)

    if not limit_status.allowed:
        logger.warning(f"Budget limit exceeded for {limiter_config.name}: {limit_status.reason}")
        return JSONResponse(
            status_code=429,
            content={
                "error": {
                    "message": limit_status.reason,
                    "type": "rate_limit_error",
                    "code": "rate_limit_exceeded",
                    "retry_after": limit_status.retry_after,
                    "current_usage": limit_status.current_usage,
                    "limits": limit_status.limits,
                }
            },
            headers={
                "Retry-After": str(limit_status.retry_after),
                "X-RateLimit-Limit-Requests": str(
                    limit_status.limits.get("requests_per_minute", 0)
                ),
                "X-RateLimit-Remaining-Requests": str(
                    limit_status.limits.get("requests_per_minute", 0)
                    - limit_status.current_usage.get("requests_this_minute", 0)
                ),
            },
        )

    # Forward request ke OpenAI (or Azure OpenAI) using limiter's base_url
    target_url = f"{limiter_config.base_url}/v1/{path}"

    # Prepare headers - use user's own API key from Authorization header
    headers = dict(request.headers)
    headers.pop("host", None)  # Remove host header

    # Verify user provided their own OpenAI API key
    if "authorization" not in headers and "Authorization" not in headers:
        raise HTTPException(
            status_code=401,
            detail="Authorization header with OpenAI API key is required"
        )

    async with httpx.AsyncClient(timeout=120.0) as client:
        try:
            # Forward request based on method
            if request.method == "GET":
                response = await client.get(
                    target_url, headers=headers, params=request.query_params
                )
            else:
                response = await client.request(
                    method=request.method,
                    url=target_url,
                    headers=headers,
                    content=await request.body(),
                    params=request.query_params,
                )

            # Parse response untuk extract usage
            try:
                response_data = response.json()

                # Record usage statistics jika ada
                if "usage" in response_data:
                    usage = response_data["usage"]
                    model = body.get("model", "unknown") if body else "unknown"

                    # Record usage with limiter_code as user_id
                    await rate_limiter.record_usage(
                        user_id=limiter_config.limiter_code,
                        model=model,
                        prompt_tokens=usage.get("prompt_tokens", 0),
                        completion_tokens=usage.get("completion_tokens", 0),
                        base_url=limiter_config.base_url,
                    )

                # Filter response headers - remove problematic ones
                response_headers = {
                    k: v for k, v in response.headers.items()
                    if k.lower() not in ['content-length', 'content-encoding', 'transfer-encoding']
                }

                # Return response
                return JSONResponse(
                    content=response_data,
                    status_code=response.status_code,
                    headers=response_headers,
                )

            except json.JSONDecodeError:
                # Non-JSON response, return as-is
                # Filter response headers for non-JSON responses too
                response_headers = {
                    k: v for k, v in response.headers.items()
                    if k.lower() not in ['content-length', 'content-encoding', 'transfer-encoding']
                }

                return Response(
                    content=response.content,
                    status_code=response.status_code,
                    headers=response_headers,
                )

        except httpx.HTTPError as e:
            logger.error(f"Error forwarding request to OpenAI: {e}")
            raise HTTPException(
                status_code=502, detail=f"Error forwarding request: {str(e)}"
            )


def main():
    """Run the application."""
    logger.info(
        f"""
    🚀 {settings.app_name} v{settings.app_version} starting...

    📊 Dashboard: http://{settings.host}:{settings.port}/
    🔌 Proxy URL: http://{settings.host}:{settings.port}/v1
    📈 Stats API: http://{settings.host}:{settings.port}/api/stats

    Rate Limits:
    - {rate_limit_config.requests_per_minute} requests/minute
    - {rate_limit_config.tokens_per_minute} tokens/minute
    - {rate_limit_config.requests_per_day} requests/day
    - {rate_limit_config.tokens_per_day} tokens/day
    """
    )

    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        log_level="info",
    )


if __name__ == "__main__":
    main()
