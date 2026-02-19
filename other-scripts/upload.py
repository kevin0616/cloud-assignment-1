import requests
import os
from dotenv import load_dotenv

load_dotenv()

host = os.getenv("OPENSEARCH_URL")

region = 'us-east-1'
service = 'es'
file_path = './opensearch_data.json'

url = f'{host}/_bulk'
headers = {"Content-Type": "application/x-ndjson"}

with open(file_path, 'rb') as f:
    response = requests.post(url, auth=(os.getenv("USERNAME"), os.getenv("PASSWORD")), data=f, headers=headers)

print(response.status_code)
print(response.text)