import os
from dotenv import load_dotenv
from huggingface_hub import InferenceClient

load_dotenv()
client = InferenceClient(token=os.getenv("HF_TOKEN"))

# Test connection
try:
    result = client.text_classification("This is a test message")
    print("✅ Authentication successful!")
except Exception as e:
    print(f"❌ Authentication failed: {e}")