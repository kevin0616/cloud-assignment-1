import boto3
import json
import datetime
import re
import os
from dotenv import load_dotenv

load_dotenv()
EMAIL_REGEX = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
ALLOWED_COUSINES = ['chinese', 'japanese', 'italian', 'french', 'greek']


def validate_booking(slots):
    # 1. Validate Location
    if slots.get('Location') and slots['Location'].get('value'):
        user_city = slots['Location']['value']['interpretedValue'].lower()
        if user_city != 'manhattan':
            return {
                'isValid': False,
                'violatedSlot': 'Location',
                'message': "Sorry, we only have restaurants in Manhattan."
            }

    # 2. Validate Date
    booking_date = None
    if slots.get('DiningDate') and slots['DiningDate'].get('value'):
        booking_date_str = slots['DiningDate']['value']['interpretedValue']
        booking_date = datetime.datetime.strptime(booking_date_str, '%Y-%m-%d').date()
        if booking_date < datetime.date.today():
            return {
                'isValid': False,
                'violatedSlot': 'DiningDate',
                'message': 'You cannot book for a past date. Please pick a future date.'
            }
    
    # 2. Validate Time
    if slots.get('DiningTime') and slots['DiningTime'].get('value'):
        booking_time_str = slots['DiningTime']['value']['interpretedValue']
        booking_time = datetime.datetime.strptime(booking_time_str, '%H:%M').time()
        
        hour, minute = map(int, booking_time_str.split(':'))

        if hour < 0 or hour > 23 or minute < 0 or minute > 59:
            return {
                'isValid': False,
                'violatedSlot': 'DiningTime',
                'message': 'Please enter a valid time in 24-hour format (HH:MM).'
            }

        if booking_date == datetime.date.today():
            current_time = datetime.datetime.now().time()
            if booking_time <= current_time:
                return {
                    'isValid': False,
                    'violatedSlot': 'DiningTime',
                    'message': 'That time has already passed today. Please pick a later time.'
                }

    # 3. Validate Guest Count
    if slots.get('NumberOfPeople') and slots['NumberOfPeople'].get('value'):
        count = int(slots['NumberOfPeople']['value']['interpretedValue'])
        if count <= 0 or count > 15:
            return {
                'isValid': False,
                'violatedSlot': 'NumberOfPeople',
                'message': 'We can only enter 1 to 15 guests. How many people are in your party?'
            }
    
    # 4. Validate Cousine Type
    if slots.get('Cuisine') and slots['Cuisine'].get('value'):
        cuisine = slots['Cuisine']['value']['interpretedValue'].lower()
        if cuisine not in ALLOWED_COUSINES:
            return {
                'isValid': False,
                'violatedSlot': 'Cuisine',
                'message': f"Sorry, we only have {', '.join(ALLOWED_COUSINES).title()} restaurants. Which one would you like?"
            }

    # 5. Validate Email 
    if slots.get('Email') and slots['Email'].get('value'):
        email = slots['Email']['value']['interpretedValue']
        if not re.match(EMAIL_REGEX, email):
            return {
                'isValid': False,
                'violatedSlot': 'Email',
                'message': 'That is not a valid email address. Could you provide it again?'
            }

    return {'isValid': True}


def lambda_handler(event, context):
    intent_name = event['sessionState']['intent']['name']
    source = event['invocationSource']
    slots = event['sessionState']['intent']['slots']
    
    if intent_name == "GreetingIntent":
        return close_intent(intent_name, "Hi there, how can I help?")
    
    if intent_name == "ThankYouIntent":
        return close_intent(intent_name, "You're welcome! Have a great day.")

    if intent_name == "DiningSuggestionsIntent":
        if source == 'DialogCodeHook':
            validation_result = validate_booking(slots)
        
            if not validation_result['isValid']:
                return {
                    "sessionState": {
                        "dialogAction": {
                            "slotToElicit": validation_result['violatedSlot'],
                            "type": "ElicitSlot"
                        },
                        "intent": {"name": intent_name, "slots": slots}
                    },
                    "messages": [{"contentType": "PlainText", "content": validation_result['message']}]
                }

            return {
                "sessionState": {
                    "dialogAction": {"type": "Delegate"},
                    "intent": {"name": intent_name, "slots": slots}
                }
            }

        if source == 'FulfillmentCodeHook':
            try:
                reservation_data = {
                    "Location": slots['Location']['value']['interpretedValue'],
                    "Cuisine": slots['Cuisine']['value']['interpretedValue'],
                    "DiningDate": slots['DiningDate']['value']['interpretedValue'],
                    "DiningTime": slots['DiningTime']['value']['interpretedValue'],
                    "NumberOfPeople": slots['NumberOfPeople']['value']['interpretedValue'],
                    "Email": slots['Email']['value']['interpretedValue']
                }
                
                sqs = boto3.client('sqs')
                sqs.send_message(
                    QueueUrl=os.getenv("SQS_URL"),
                    MessageBody=json.dumps(reservation_data)
                )
                
                return close_intent(intent_name, "You're all set. Expect my suggestions shortly via email!")
            
            except Exception as e:
                print(f"Error: {e}")
                return close_intent(intent_name, "Sorry, I had trouble saving your request.")

    return {
        "sessionState": {
            "dialogAction": {"type": "Delegate"},
            "intent": {"name": intent_name, "slots": slots}
        }
    }

def close_intent(intent_name, message_text):
    return {
        "sessionState": {
            "dialogAction": {"type": "Close"},
            "intent": {"name": intent_name, "state": "Fulfilled"}
        },
        "messages": [{"contentType": "PlainText", "content": message_text}]
    }