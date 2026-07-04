from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
import os

load_dotenv()
mongo_uri = os.getenv("MONGO_URI")
# print(mongo_uri)

client = AsyncIOMotorClient(mongo_uri)  # this is make the connection b/w mongodb with fastapi
db = client['motor_fastapi']            # this is create a db
user_collection = db['user_table']      # this is create collection(table)

user_auth = db['user_auth_table']
chat_collection = db['chat_collection']
msg_collection = db["msg_collection"]