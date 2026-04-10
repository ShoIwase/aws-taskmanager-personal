"""
TaskManager REST API Lambda Handler

Security notes:
- Auth endpoints (signup/login/refresh/forgot-password) are open (API Gateway Auth: NONE).
- All other endpoints are protected by API Gateway's Cognito Authorizer.
  The JWT is verified by API Gateway before the Lambda is invoked.
  We extract the user sub from requestContext.authorizer.claims — never decode
  an unverified JWT inside a protected Lambda.
- Input validation is done via Pydantic models in each route module.
- DynamoDB operations use parameterised expressions (no injection risk).
"""
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.event_handler import APIGatewayRestResolver
from aws_lambda_powertools.logging import correlation_paths
from aws_lambda_powertools.utilities.typing import LambdaContext

from handlers.routes import (
    auth,
    workspaces,
    members,
    categories,
    tags,
    tasks,
    comments,
    notifications,
    settings,
)

logger = Logger()
tracer = Tracer()
app    = APIGatewayRestResolver()

app.include_router(auth.router)
app.include_router(workspaces.router)
app.include_router(members.router)
app.include_router(categories.router)
app.include_router(tags.router)
app.include_router(tasks.router)
app.include_router(comments.router)
app.include_router(notifications.router)
app.include_router(settings.router)


@logger.inject_lambda_context(correlation_id_path=correlation_paths.API_GATEWAY_REST)
@tracer.capture_lambda_handler
def handler(event: dict, context: LambdaContext) -> dict:
    return app.resolve(event, context)
