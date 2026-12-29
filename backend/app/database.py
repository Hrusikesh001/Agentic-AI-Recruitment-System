
import os

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

MONGODB_URI = os.getenv(
    "MONGODB_URI",
    "mongodb://localhost:27017"
)

MONGODB_DATABASE = os.getenv(
    "MONGODB_DATABASE",
    "agentic_recruitment"
)

# Create MongoDB client
client = MongoClient(
    MONGODB_URI,
    serverSelectionTimeoutMS=5000
)

# Select database
database = client[MONGODB_DATABASE]

# Select candidate collection
candidates_collection = database["candidates"]
jobs_collection = database["jobs"]

def check_database_connection():
    client.admin.command("ping")
    return True
