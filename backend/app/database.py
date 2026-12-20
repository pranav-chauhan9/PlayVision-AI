
from motor.motor_asyncio import AsyncIOMotorClient
from app.core.config import settings

client = None
db = None

async def connect_db():
    global client, db

    try:
        print("Connecting to MongoDB Atlas...")

        client = AsyncIOMotorClient(
            settings.mongodb_uri,
            serverSelectionTimeoutMS=10000
        )

        await client.admin.command("ping")

        db = client[settings.database_name]

        print("SUCCESS: MongoDB Atlas connected!")
        print("Database:", settings.database_name)

    except Exception as e:
        print("MongoDB connection error:", repr(e))

        if client:
            client.close()

        client = None
        db = None


async def close_db():
    global client

    if client:
        client.close()
        client = None

