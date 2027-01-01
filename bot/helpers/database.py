"""MongoDB persistence for users, YouTube OAuth credentials and upload history."""
from datetime import datetime, timezone
import re

import motor.motor_asyncio
from ..config import Config


class Database:
    def __init__(self, uri, database_name):
        if not uri:
            raise RuntimeError("DB_URL must contain your MongoDB Atlas connection string.")
        self._client = motor.motor_asyncio.AsyncIOMotorClient(
            uri, serverSelectionTimeoutMS=10000, connectTimeoutMS=10000
        )
        self.db = self._client[database_name]
        self.col = self.db.user
        self.credentials = self.db.youtube_credentials
        self.uploads = self.db.upload_history

    def new_user(self, user_id):
        return {"_id": int(user_id), "file_id": None, "caption": None,
                "created_at": datetime.now(timezone.utc)}

    async def ensure_indexes(self):
        await self.credentials.create_index([("user_id", 1), ("account_name", 1)], unique=True)
        await self.credentials.create_index("updated_at")
        await self.uploads.create_index([("user_id", 1), ("created_at", -1)])
        await self.uploads.create_index("video_id")

    async def add_user(self, user_id):
        await self.col.update_one(
            {"_id": int(user_id)}, {"$setOnInsert": {"file_id": None, "caption": None, "created_at": datetime.now(timezone.utc)}}, upsert=True
        )

    async def is_user_exist(self, user_id):
        return await self.col.find_one({"_id": int(user_id)}, {"_id": 1}) is not None

    async def total_users_count(self):
        return await self.col.count_documents({})

    async def get_all_users(self):
        return self.col.find({})

    async def delete_user(self, user_id):
        uid = int(user_id)
        await self.col.delete_many({"_id": uid})
        await self.credentials.delete_many({"user_id": uid})

    async def set_thumbnail(self, user_id, file_id):
        await self.add_user(user_id)
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"file_id": file_id}})

    async def get_thumbnail(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)}) or {}
        return user.get("file_id")

    async def set_caption(self, user_id, caption):
        await self.add_user(user_id)
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"caption": caption}})

    async def get_caption(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)}) or {}
        return user.get("caption")

    async def save_credentials(self, user_id, encrypted_credentials, account_name="default", channel_id=None, channel_title=None):
        uid = int(user_id)
        account_name = re.sub(r"[^a-z0-9_-]", "", str(account_name or "default").strip().lower())[:32] or "default"
        await self.credentials.update_one(
            {"user_id": uid, "account_name": account_name},
            {"$set": {"encrypted_credentials": encrypted_credentials,
                      "account_name": account_name, "channel_id": channel_id, "channel_title": channel_title,
                      "updated_at": datetime.now(timezone.utc)},
             "$setOnInsert": {"created_at": datetime.now(timezone.utc)}},
            upsert=True,
        )
        await self.add_user(uid)
        active = await self.get_active_account(uid)
        active_exists = await self.credentials.find_one(
            {"user_id": uid, "account_name": active}, {"_id": 1}
        )
        if not active_exists:
            await self.col.update_one({"_id": uid}, {"$set": {"active_account": account_name}})

    async def get_active_account(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)}, {"active_account": 1}) or {}
        return user.get("active_account", "default")

    async def get_credentials(self, user_id, account_name=None):
        name = re.sub(r"[^a-z0-9_-]", "", str(account_name or await self.get_active_account(user_id)).strip().lower())[:32]
        return await self.credentials.find_one({"user_id": int(user_id), "account_name": name})

    async def list_accounts(self, user_id):
        cursor = self.credentials.find({"user_id": int(user_id)}, {"account_name": 1, "channel_title": 1, "updated_at": 1})
        return await cursor.to_list(length=20)

    async def set_active_account(self, user_id, account_name):
        account_name = re.sub(r"[^a-z0-9_-]", "", str(account_name).strip().lower())[:32]
        exists = await self.credentials.find_one({"user_id": int(user_id), "account_name": account_name}, {"_id": 1})
        if not exists:
            return False
        await self.add_user(user_id)
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"active_account": account_name}})
        return True

    async def delete_credentials(self, user_id, account_name=None):
        query = {"user_id": int(user_id)}
        if account_name:
            query["account_name"] = re.sub(r"[^a-z0-9_-]", "", str(account_name).strip().lower())[:32]
        await self.credentials.delete_many(query)
        remaining = await self.credentials.find_one({"user_id": int(user_id)}, {"account_name": 1})
        if remaining:
            await self.col.update_one({"_id": int(user_id)}, {"$set": {"active_account": remaining.get("account_name", "default")}})
        else:
            await self.col.update_one({"_id": int(user_id)}, {"$unset": {"active_account": ""}})

    async def add_upload(self, user_id, title, video_id, status="success", error=None):
        record = {"user_id": int(user_id), "title": title, "video_id": video_id,
                  "status": status, "error": error,
                  "created_at": datetime.now(timezone.utc)}
        result = await self.uploads.insert_one(record)
        return str(result.inserted_id)

    async def recent_uploads(self, user_id, limit=10):
        cursor = self.uploads.find({"user_id": int(user_id)}).sort("created_at", -1).limit(limit)
        return await cursor.to_list(length=limit)

    async def daily_upload_count(self, user_id=None):
        now = datetime.now(timezone.utc)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        query = {"status": "success", "created_at": {"$gte": start}}
        if user_id is not None:
            query["user_id"] = int(user_id)
        return await self.uploads.count_documents(query)


db = Database(Config.DB_URL, Config.DB_NAME)
