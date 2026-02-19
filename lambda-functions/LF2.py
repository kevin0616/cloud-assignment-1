import boto3
import json
import random
import urllib.request
import base64
import os
from dotenv import load_dotenv

load_dotenv()

from boto3.dynamodb.conditions import Key

def lambda_handler(event, context):
    sqs = boto3.client('sqs')
    queue_url = os.getenv('SQS_URL')
    
    messages = sqs.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=1)
    if 'Messages' not in messages:
        print("No message. Queue Empty")
        return
    
    receipt_handle = messages['Messages'][0]['ReceiptHandle']
    body = json.loads(messages['Messages'][0]['Body'])
    cuisine = body['Cuisine'].capitalize() + ' '
    number_of_people = body['NumberOfPeople']
    dining_date = body['DiningDate']
    dining_time = body['DiningTime']
    email_address = body['Email']

    # opensearch
    host = os.getenv('OPENSEARCH_URL')
    region = 'us-east-1'
    service = 'es'
    username = os.getenv('USERNAME')
    password = os.getenv('PASSWORD')
    url = f"{host}/restaurants/_search"
    
    query = {
        "size": 3,
        "query": {
            "function_score": {
                "query": { "match": { "Cuisine": cuisine } },
                "random_score": {},
                "boost_mode": "replace"
            }
        }
    }

    payload = json.dumps(query).encode('utf-8')

    auth_str = f"{username}:{password}"
    encoded_auth = base64.b64encode(auth_str.encode('ascii')).decode('ascii')
    
    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'Basic {encoded_auth}'
    }

    req = urllib.request.Request(url, data=payload, headers=headers, method='POST')
    
    ids = []
    try:
        with urllib.request.urlopen(req) as response:
            res_body = json.loads(response.read().decode('utf-8'))
            hits = res_body.get('hits', {}).get('hits', [])
            ids = [hit['_source']['BusinessID'] for hit in hits]
    except Exception as e:
        print(f"OpenSearch Error: {e}")

    if not ids:
        print(f"No restaurants found for {cuisine}")
        sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=receipt_handle)
        return

    dynamodb = boto3.resource('dynamodb')
    table = dynamodb.Table('yelp-restaurants')
    
    recommendations = []
    for r_id in ids:
        res = table.get_item(Key={'Business ID': r_id})
        if 'Item' in res:
            item = res['Item']
            recommendations.append(f"{item['Name']}, located at {item['Address']}")

    ses = boto3.client('ses')
    message_text = f"Hello! Here are my {cuisine}restaurant suggestions for {number_of_people} people, for {dining_date} at {dining_time}: \n\n" + "\n".join(recommendations) + "\n\nEnjoy your meal!"
    
    ses.send_email(
        Source=os.getenv("SRC_EMAIL"),
        Destination={'ToAddresses': [email_address]},
        Message={
            'Subject': {'Data': 'Your Dining Suggestions'},
            'Body': {'Text': {'Data': message_text}}
        }
    )
    print("Email Sent!")
    sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=receipt_handle)