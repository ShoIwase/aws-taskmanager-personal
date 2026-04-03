import json
import os
import boto3
from decimal import Decimal
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.event_sources import APIGatewayRestResolver
from aws_lambda_powertools.logging import correlation_paths
from aws_lambda_powertools.utilities.typing import LambdaContext
from pydantic import BaseModel, ValidationError
from typing import Optional, List
import jwt
from jwt import PyJWTError
import uuid
import time

# Initialize AWS services
dynamodb = boto3.resource('dynamodb')
cognito_client = boto3.client('cognito-idp')

# Environment variables
USERS_TABLE = os.environ['USERS_TABLE']
TASKS_TABLE = os.environ['TASKS_TABLE']
WORKSPACES_TABLE = os.environ['WORKSPACES_TABLE']
COGNITO_USER_POOL_ID = os.environ['COGNITO_USER_POOL_ID']

# Initialize Powertools
logger = Logger()
tracer = Tracer()
app = APIGatewayRestResolver()

# Pydantic models
class TaskCreate(BaseModel):
    title: str
    description: Optional[str] = None
    priority: Optional[str] = "medium"
    dueDate: Optional[int] = None
    tags: Optional[List[str]] = []

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    dueDate: Optional[int] = None
    tags: Optional[List[str]] = None

class WorkspaceCreate(BaseModel):
    name: str
    description: Optional[str] = None

# Helper functions
def get_user_id_from_token(token: str) -> str:
    """Extract user ID from JWT token"""
    try:
        # Decode without verification for user ID extraction
        # In production, verify with Cognito public keys
        payload = jwt.decode(token, options={"verify_signature": False})
        return payload['sub']
    except PyJWTError:
        raise ValueError("Invalid token")

def get_current_user(event) -> str:
    """Get current user from Authorization header"""
    auth_header = event.get('headers', {}).get('Authorization', '')
    if not auth_header.startswith('Bearer '):
        raise ValueError("Missing or invalid Authorization header")

    token = auth_header.replace('Bearer ', '')
    return get_user_id_from_token(token)

# API Handlers
@app.get("/workspaces")
@tracer.capture_method
def get_workspaces():
    """Get all workspaces for current user"""
    try:
        user_id = get_current_user(app.current_event)

        table = dynamodb.Table(WORKSPACES_TABLE)
        response = table.query(
            IndexName='UserIdIndex',
            KeyConditionExpression=boto3.dynamodb.conditions.Key('userId').eq(user_id)
        )

        return {
            "statusCode": 200,
            "body": json.dumps({
                "workspaces": response['Items']
            }, default=str)
        }
    except Exception as e:
        logger.error(str(e))
        return {
            "statusCode": 500,
            "body": json.dumps({"error": "Internal server error"})
        }

@app.post("/workspaces/<workspace_id>/tasks")
@tracer.capture_method
def create_task(workspace_id: str):
    """Create a new task in workspace"""
    try:
        user_id = get_current_user(app.current_event)

        # Verify workspace ownership
        workspaces_table = dynamodb.Table(WORKSPACES_TABLE)
        workspace = workspaces_table.get_item(Key={'workspaceId': workspace_id})
        if 'Item' not in workspace or workspace['Item']['userId'] != user_id:
            return {
                "statusCode": 403,
                "body": json.dumps({"error": "Workspace not found or access denied"})
            }

        # Parse request body
        body = json.loads(app.current_event.get('body', '{}'))
        task_data = TaskCreate(**body)

        # Generate task ID
        task_id = str(uuid.uuid4())

        # Prepare task item
        task_item = {
            'workspaceId': workspace_id,
            'taskId': task_id,
            'userId': user_id,
            'title': task_data.title,
            'description': task_data.description,
            'status': 'todo',
            'priority': task_data.priority,
            'dueDate': task_data.dueDate,
            'tags': task_data.tags,
            'createdAt': int(time.time()),
            'updatedAt': int(time.time())
        }

        # Save to DynamoDB
        tasks_table = dynamodb.Table(TASKS_TABLE)
        tasks_table.put_item(Item=task_item)

        return {
            "statusCode": 201,
            "body": json.dumps(task_item, default=str)
        }
    except ValidationError as e:
        return {
            "statusCode": 400,
            "body": json.dumps({"error": "Invalid request data", "details": str(e)})
        }
    except Exception as e:
        logger.error(str(e))
        return {
            "statusCode": 500,
            "body": json.dumps({"error": "Internal server error"})
        }

@app.put("/workspaces/<workspace_id>/tasks/<task_id>")
@tracer.capture_method
def update_task(workspace_id: str, task_id: str):
    """Update a task"""
    try:
        user_id = get_current_user(app.current_event)

        # Parse request body
        body = json.loads(app.current_event.get('body', '{}'))
        update_data = TaskUpdate(**body)

        # Prepare update expression
        update_expression = "SET updatedAt = :updatedAt"
        expression_attribute_values = {':updatedAt': int(time.time())}
        expression_attribute_names = {}

        if update_data.title is not None:
            update_expression += ", #title = :title"
            expression_attribute_values[':title'] = update_data.title
            expression_attribute_names['#title'] = 'title'

        if update_data.description is not None:
            update_expression += ", description = :description"
            expression_attribute_values[':description'] = update_data.description

        if update_data.status is not None:
            update_expression += ", #status = :status"
            expression_attribute_values[':status'] = update_data.status
            expression_attribute_names['#status'] = 'status'

        if update_data.priority is not None:
            update_expression += ", priority = :priority"
            expression_attribute_values[':priority'] = update_data.priority

        if update_data.dueDate is not None:
            update_expression += ", dueDate = :dueDate"
            expression_attribute_values[':dueDate'] = update_data.dueDate

        if update_data.tags is not None:
            update_expression += ", tags = :tags"
            expression_attribute_values[':tags'] = update_data.tags

        # Update in DynamoDB
        tasks_table = dynamodb.Table(TASKS_TABLE)
        response = tasks_table.update_item(
            Key={'workspaceId': workspace_id, 'taskId': task_id},
            UpdateExpression=update_expression,
            ExpressionAttributeValues=expression_attribute_values,
            ExpressionAttributeNames=expression_attribute_names if expression_attribute_names else None,
            ReturnValues="ALL_NEW"
        )

        return {
            "statusCode": 200,
            "body": json.dumps(response['Attributes'], default=str)
        }
    except ValidationError as e:
        return {
            "statusCode": 400,
            "body": json.dumps({"error": "Invalid request data", "details": str(e)})
        }
    except Exception as e:
        logger.error(str(e))
        return {
            "statusCode": 500,
            "body": json.dumps({"error": "Internal server error"})
        }

# Lambda handler
@logger.inject_lambda_context(correlation_id_path=correlation_paths.API_GATEWAY_REST)
@tracer.capture_lambda_handler
def handler(event: dict, context: LambdaContext) -> dict:
    """Main Lambda handler"""
    return app.resolve(event, context)