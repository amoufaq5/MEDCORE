"""Set up MongoDB indexes for MedCore collections."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pymongo import ASCENDING, DESCENDING


async def setup_indexes():
    from backend.app.data.database import get_mongo_db, close_mongo

    db = get_mongo_db()
    indexes_created = 0

    # pharma_documents collection
    collection = db.pharma_documents
    await collection.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    await collection.create_index([("document_type", ASCENDING), ("status", ASCENDING)])
    await collection.create_index("document_id", unique=True)
    indexes_created += 3
    print(f"  pharma_documents: 3 indexes")

    # clinical_sessions collection
    collection = db.clinical_sessions
    await collection.create_index([("patient_id", ASCENDING), ("created_at", DESCENDING)])
    await collection.create_index("session_id", unique=True)
    # TTL index — auto-delete sessions after 30 days
    await collection.create_index("created_at", expireAfterSeconds=30 * 24 * 3600)
    indexes_created += 3
    print(f"  clinical_sessions: 3 indexes (including TTL)")

    # drug_interaction_cache collection
    collection = db.drug_interaction_cache
    await collection.create_index([("drug_a", ASCENDING), ("drug_b", ASCENDING)])
    # TTL index — cache expires after 7 days
    await collection.create_index("cached_at", expireAfterSeconds=7 * 24 * 3600)
    indexes_created += 2
    print(f"  drug_interaction_cache: 2 indexes (including TTL)")

    await close_mongo()
    print(f"\nCreated {indexes_created} indexes on 3 collections")


if __name__ == "__main__":
    asyncio.run(setup_indexes())
