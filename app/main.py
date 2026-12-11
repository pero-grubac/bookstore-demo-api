from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import models  # noqa: F401  (registers all models)
from app.core import cache
from app.core.config import Settings, settings
from app.core.database import DbSession
from app.core.exceptions import AppError, app_error_handler
from app.core.request_limits import DemoRequestLimitsMiddleware
from app.features.auth.router import router as auth_router
from app.features.authors.router import router as authors_router
from app.features.books.router import router as books_router
from app.features.categories.router import router as categories_router
from app.features.customers.router import router as customers_router
from app.features.demo.accounts import DEMO_PASSWORD
from app.features.emails.router import router as emails_router
from app.features.orders.router import router as orders_router
from app.worker import broker_ping

DESCRIPTION = """
A small demo REST API for an online bookstore.

**How to try it:** register via `POST /auth/register` (or use a seeded account),
then click **Authorize** and log in with your email and password.
All endpoints except `/auth` require a token; changing the catalog requires an
admin account.
"""

DEMO_DESCRIPTION = f"""
A small demo REST API for an online bookstore. **This is the public live demo.**

**How to try it:** click **Authorize** and sign in with a demo account:
`demo.customer1@example.com` … `demo.customer5@example.com` (customers) or
`demo.admin@example.com` (admin), password `{DEMO_PASSWORD}`.
Registration is off.

Demo accounts have limits: no password changes, small orders, caps on what
can be created, and admins may delete only what the demo created. A refused
action answers `403` with the reason. **No real e-mail is ever sent:** the
worker records each message, and `GET /emails` shows it. The data resets
every 6 hours.
"""

TAGS_METADATA = [
    {"name": "Auth", "description": "JWT login (and registration outside the demo)."},
    {"name": "Authors", "description": "Book authors."},
    {"name": "Books", "description": "The book catalog (details cached in Redis)."},
    {"name": "Categories", "description": "Book genres / categories."},
    {"name": "Customers", "description": "Customer profiles."},
    {"name": "Orders", "description": "Placing and managing orders."},
    {"name": "E-mails", "description": "E-mails the worker sent (demo outbox)."},
]

# Any port on localhost, for a frontend running on the developer's machine.
LOCALHOST_ORIGIN_REGEX = r"^http://(localhost|127\.0\.0\.1)(:\d+)?$"


def add_cors(app: FastAPI, config: Settings) -> None:
    """Allow browsers to call the API only from the configured origins.

    The frontend sends a Bearer token, never cookies, so credentials stay off.
    """
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.CORS_ORIGINS,
        allow_origin_regex=(
            LOCALHOST_ORIGIN_REGEX if config.ENVIRONMENT == "development" else None
        ),
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        allow_credentials=False,
        max_age=600,
    )


app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    description=DEMO_DESCRIPTION if settings.DEMO_MODE else DESCRIPTION,
    openapi_tags=TAGS_METADATA,
    swagger_ui_parameters={"persistAuthorization": True},
)
app.add_exception_handler(AppError, app_error_handler)
# Added before CORS, so CORS is outermost and 429/413 answers are readable.
app.add_middleware(DemoRequestLimitsMiddleware)
add_cors(app, settings)

for router in (
    auth_router,
    authors_router,
    books_router,
    categories_router,
    customers_router,
    orders_router,
    emails_router,
):
    app.include_router(router)


@app.get("/", include_in_schema=False)
def root(request: Request):
    # An absolute URL, so it shows whether the proxy headers are trusted (https).
    return RedirectResponse(request.url_for("swagger_ui_html"))


@app.get("/health", include_in_schema=False)
def health(db: DbSession, response: Response) -> dict[str, str]:
    """Database, cache and broker status.

    Only the database is essential: without it the answer is 503. Redis down
    means no cache and no e-mails, but the API keeps working ("degraded").
    """
    try:
        db.execute(text("SELECT 1"))
        database = "ok"
    except SQLAlchemyError:
        database = "unavailable"
    checks = {
        "database": database,
        "redis": "ok" if cache.ping() else "unavailable",
        "broker": "ok" if broker_ping() else "unavailable",
    }
    if database != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        overall = "unavailable"
    elif all(value == "ok" for value in checks.values()):
        overall = "ok"
    else:
        overall = "degraded"
    return {"status": overall, **checks}
