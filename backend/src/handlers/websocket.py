import json
import os
import boto3
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext
import time

# Initialize AWS services
dynamodb = boto3.resource('dynamodb')
apigateway = boto3.client('apigatewaymanagementapi',
    endpoint_url=f"https://{os.environ['WEBSOCKET_API_ID']}.execute-api.{os.environ['AWS_REGION']}.amazonaws.com/prod")

# Environment variables
CONNECTIONS_TABLE = os.environ['CONNECTIONS_TABLE']

# Initialize Powertools
logger = Logger()
tracer = Tracer()

def get_user_id_from_token(token: str) -> str:
    """Extract user ID from JWT token"""
    import jwt
    try:
        payload = jwt.decode(token, options={"verify_signature": False})
        return payload['sub']
    except:
        return None

@tracer.capture_method
def handle_connect(event, context):
    """Handle WebSocket connect"""
    connection_id = event['requestContext']['connectionId']
    user_id = None

    # Extract user ID from query parameters or headers if available
    query_params = event.get('queryStringParameters', {})
    if 'token' in query_params:
        user_id = get_user_id_from_token(query_params['token'])

    # Store connection
    table = dynamodb.Table(CONNECTIONS_TABLE)
    table.put_item(Item={
        'connectionId': connection_id,
        'userId': user_id,
        'connectedAt': int(time.time()),
        'ttl': int(time.time()) + 86400  # 24 hours
    })

    return {
        'statusCode': 200,
        'body': json.dumps({'message': 'Connected'})
    }

@tracer.capture_method
def handle_disconnect(event, context):
    """Handle WebSocket disconnect"""
    connection_id = event['requestContext']['connectionId']

    # Remove connection
    table = dynamodb.Table(CONNECTIONS_TABLE)
    table.delete_item(Key={'connectionId': connection_id})

    return {
        'statusCode': 200,
        'body': json.dumps({'message': 'Disconnected'})
    }

@tracer.capture_method
def handle_message(event, context):
    """Handle WebSocket message"""
    connection_id = event['requestContext']['connectionId']
    body = json.loads(event.get('body', '{}'))
    action = body.get('action')

    # Get user connections for broadcasting
    table = dynamodb.Table(CONNECTIONS_TABLE)
    user_connections = table.query(
        IndexName='UserIdIndex',
        KeyConditionExpression=boto3.dynamodb.conditions.Key('userId').eq(body.get('userId'))
    )

    # Broadcast to user's connections
    for conn in user_connections['Items']:
        try:
            apigateway.post_to_connection(
                ConnectionId=conn['connectionId'],
                Data=json.dumps({
                    'action': action,
                    'data': body.get('data', {}),
                    'timestamp': int(time.time())
                })
            )
        except apigateway.exceptions.GoneException:
            # Connection is gone, clean up
            table.delete_item(Key={'connectionId': conn['connectionId']})

    return {
        'statusCode': 200,
        'body': json.dumps({'message': 'Message processed'})
    }

@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: dict, context: LambdaContext) -> dict:
    """Main WebSocket handler"""
    route_key = event['requestContext']['routeKey']

    if route_key == '$connect':
        return handle_connect(event, context)
    elif route_key == '$disconnect':
        return handle_disconnect(event, context)
    elif route_key == '$default':
        return handle_message(event, context)
    else:
        return {
            'statusCode': 400,
            'body': json.dumps({'error': 'Unknown route'})
        }