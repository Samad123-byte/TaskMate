from motor.motor_asyncio import AsyncIOMotorClient
from typing import Optional

class Database:
    client: Optional[AsyncIOMotorClient] = None

# MongoDB Atlas connection string
MONGODB_URL = "mongodb+srv://Samad098:acg4MvKL61e3Gk45@cluster0.x6b2vmd.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0"
DATABASE_NAME = "devnotes"

db = Database()

async def connect_to_mongo():
    """Connect to MongoDB"""
    db.client = AsyncIOMotorClient(MONGODB_URL)
    print("Connected to MongoDB Atlas")

async def close_mongo_connection():
    """Close MongoDB connection"""
    if db.client:
        db.client.close()
        print("Closed MongoDB connection")

def get_database():
    """Get database instance"""
    return db.client[DATABASE_NAME]