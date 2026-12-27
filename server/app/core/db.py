import certifi
from pymongo import AsyncMongoClient
from app.core.config import MONGODB_DB_NAME, MONGODB_URI

client = None
db = None


async def connect_to_mongo():
    """Open the PyMongo AsyncMongoClient and initialize collection indexes."""
    global client, db
    if not MONGODB_URI:
        return None

    if client is None:
        if MONGODB_URI.startswith("mongodb+srv://") or "tls=true" in MONGODB_URI.lower():
            new_client = AsyncMongoClient(
                MONGODB_URI,
                serverSelectionTimeoutMS=10000,
                tlsCAFile=certifi.where(),
            )
        else:
            new_client = AsyncMongoClient(MONGODB_URI, serverSelectionTimeoutMS=10000)

        try:
            new_db = new_client[MONGODB_DB_NAME]
            await ensure_indexes(new_db)
            client = new_client
            db = new_db
        except Exception:
            await new_client.close()
            raise

    return db


async def close_mongo_connection():
    """Close the active AsyncMongoClient when the FastAPI app shuts down."""
    global client, db
    if client is not None:
        await client.close()
    client = None
    db = None


def get_db_instance():
    """Return the currently connected MongoDB database object, if any."""
    return db


async def ensure_indexes(database):
    """Create all unique and query-performance indexes across collections."""
    await database["users"].create_index([("email", 1)], unique=True)
    await database["users"].create_index([("organizationId", 1), ("role", 1)])

    await database["organizations"].create_index([("slug", 1)], unique=True)

    await database["documents"].create_index(
        [("organizationId", 1), ("status", 1), ("createdAt", -1)]
    )
    await database["documents"].create_index(
        [("organizationId", 1), ("parentDocId", 1), ("version", -1)]
    )
    await database["documents"].create_index(
        [("organizationId", 1), ("sha256Hash", 1)]
    )

    await database["documentChunks"].create_index(
        [("organizationId", 1), ("documentId", 1), ("chunkIndex", 1)]
    )

    await database["aiTasks"].create_index(
        [("organizationId", 1), ("documentId", 1), ("status", 1)]
    )

    await database["findings"].create_index(
        [("organizationId", 1), ("documentId", 1), ("reviewStatus", 1)]
    )

    await database["conversations"].create_index(
        [("organizationId", 1), ("userId", 1), ("updatedAt", -1)]
    )

    await database["auditLogs"].create_index(
        [("organizationId", 1), ("timestamp", -1)]
    )
