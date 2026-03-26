import os
from dotenv import load_dotenv
load_dotenv()
print(f"ALLOWED_USER_ID from os.getenv: {os.getenv('ALLOWED_USER_ID')}")
