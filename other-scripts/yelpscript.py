import requests
import boto3
import json
import time
from decimal import Decimal
import os
from dotenv import load_dotenv

load_dotenv()

CUISINES = ['Chinese ', 'Japanese ', 'Italian ', 'French ', 'Greek ']
DYNAMO_TABLE = 'yelp-restaurants'
OPENSEARCH_FILE = 'opensearch_data.json'

dynamodb = boto3.resource('dynamodb', region_name='us-east-1')
table = dynamodb.Table(DYNAMO_TABLE)


def scrape_yelp():
    os_bulk_data = []
    seen_ids = set()
    
    for cuisine in CUISINES:
        print(f"Scraping {cuisine}...")
        for offset in range(0, 200, 50):
            url = f"https://api.yelp.com/v3/businesses/search?location=Manhattan&term={cuisine}restaurants&limit=50&offset={offset}"
            headers = {'Authorization': f'Bearer {os.getenv("YELP_API_KEY")}'}
            
            try:
                response = requests.get(url, headers=headers).json()
            except Exception as e:
                print(f"Request failed: {e}")
                continue
            
            for biz in response.get('businesses', []):
                biz_id = biz['id']
                if biz_id in seen_ids:
                    continue
                
                address = ", ".join(biz['location'].get('display_address', []))
                
                item = {
                    'Business ID': biz_id,
                    'Name': biz['name'],
                    'Address': address if address else "N/A",
                    'Coordinates': json.loads(json.dumps(biz['coordinates']), parse_float=Decimal),
                    'NumberOfReviews': biz.get('review_count', 0),
                    'Rating': Decimal(str(biz.get('rating', 0))),
                    'ZipCode': biz['location'].get('zip_code', "00000"),
                    'Cuisine': cuisine,
                    'insertedAtTimestamp': str(time.time())
                }
                
                try:
                    table.put_item(Item=item)
                    seen_ids.add(biz_id)
                    
                    action = {"index": {"_index": "restaurants", "_id": biz_id}}
                    os_item = {
                        "BusinessID": biz_id,
                        "Cuisine": cuisine,
                    }
                    os_bulk_data.append(json.dumps(action))
                    os_bulk_data.append(json.dumps(os_item))
                except Exception as e:
                    print(f"Failed to insert {biz_id}: {e}")

            time.sleep(0.1)

    with open(OPENSEARCH_FILE, 'w', encoding='utf-8') as f:
        for line in os_bulk_data:
            f.write(line + '\n')
    
    print(f"\nTotal unique restaurants: {len(seen_ids)}")
    print(f"OpenSearch Json: {OPENSEARCH_FILE}")

if __name__ == "__main__":
    scrape_yelp()
                