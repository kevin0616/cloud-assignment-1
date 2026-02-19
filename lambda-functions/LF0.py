import boto3
import uuid
import json

lex_client = boto3.client('lexv2-runtime', region_name='us-east-1')

def lambda_handler(event, context):
    # 1. Parse Input
    try:
        if 'body' in event and isinstance(event['body'], str):
            body = json.loads(event['body'])
        else:
            body = event
        user_input = body['messages'][0]['unstructured']['text']
    except Exception as e:
        user_input = None

    if not user_input:
        return {
            'statusCode': 400,
            'body': json.dumps({'error': 'Message missing'})
        }

    # 2. Call Lex
    try:
        response = lex_client.recognize_text(
            botId='EK1DJEF0JO',
            botAliasId='TSTALIASID',
            localeId='en_US',
            sessionId="default-user",
            text=user_input
        )

        bot_messages = response.get('messages', [])
        final_text = bot_messages[0]['content'] if bot_messages else "No response"

        # 3. CONSTRUCT THE RESPONSE (The Fix)
        # The entire response is a dict, but the 'body' MUST be a string
        result_payload = {
            'messages': [
                {
                    'type': 'unstructured',
                    'unstructured': {
                        'text': final_text
                    }
                }
            ]
        }

        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*' # Added for CORS if needed
            },
            'body': json.dumps(result_payload)
        }

    except Exception as e:
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({'error': str(e)})
        }