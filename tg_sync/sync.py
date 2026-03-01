"""Telegram sync operations for tg-sync."""

import asyncio
import json
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Optional

from telethon import TelegramClient
from telethon.tl.types import Channel as TelethonChannel

from tg_sync.db import (
    ensure_db, upsert_channel, upsert_message,
    get_last_message_date, count_messages_for_channel
)

SESSION_DIR = Path.cwd() / ".session"
SESSION_PATH = SESSION_DIR / "session.session"
CONFIG_PATH = Path.cwd() / "tg_sync" / "config.json"
STATUS_PATH = Path.cwd() / "tg_sync" / "db" / "sync_status.json"


def load_config() -> Optional[dict]:
    """Load API credentials from config."""
    if CONFIG_PATH.exists():
        return json.loads(CONFIG_PATH.read_text())
    return None


def save_config(api_id: int, api_hash: str):
    """Save API credentials to config."""
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps({"api_id": api_id, "api_hash": api_hash}, indent=2))


def update_sync_status(channel_id: int, status: str, progress: float = 0, message: str = ""):
    """Update sync status for a channel."""
    STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
    data = {}
    if STATUS_PATH.exists():
        try:
            data = json.loads(STATUS_PATH.read_text())
        except:
            pass
    data[str(channel_id)] = {
        "status": status,
        "progress": progress,
        "message": message,
        "updated_at": datetime.utcnow().isoformat()
    }
    STATUS_PATH.write_text(json.dumps(data, indent=2))


def get_sync_status(channel_id: int) -> dict:
    """Get sync status for a channel."""
    if not STATUS_PATH.exists():
        return {"status": "idle", "progress": 0}
    try:
        data = json.loads(STATUS_PATH.read_text())
        return data.get(str(channel_id), {"status": "idle", "progress": 0})
    except:
        return {"status": "idle", "progress": 0}


def setup():
    """Setup Telegram session."""
    SESSION_DIR.mkdir(parents=True, exist_ok=True)
    ensure_db()

    config = load_config()
    if config:
        print(f"Found saved config (API ID: {config['api_id']})")
        use_saved = input("Use saved credentials? [Y/n]: ").strip().lower()
        if use_saved in ("", "y", "yes"):
            api_id, api_hash = config["api_id"], config["api_hash"]
        else:
            config = None

    if not config:
        api_id = input("Enter Telegram API ID: ").strip()
        api_hash = input("Enter Telegram API HASH: ").strip()
        if not api_id or not api_hash:
            print("ERROR: API ID and HASH required")
            return
        save_config(int(api_id), api_hash)

    async def login():
        client = TelegramClient(str(SESSION_PATH), int(api_id), api_hash)
        await client.start()
        me = await client.get_me()
        print(f"Logged in as {me.username or me.first_name} (ID: {me.id})")
        await client.disconnect()

    asyncio.run(login())


async def sync_channel(client: TelegramClient, entity, channel_id: int, 
                        start_date: datetime, end_date: datetime) -> int:
    """Sync messages for a single channel."""
    title = entity.title if hasattr(entity, "title") else str(entity.id)
    update_sync_status(channel_id, "syncing", 0, f"Syncing {title}...")
    
    count = 0
    async for msg in client.iter_messages(entity, limit=10000):
        if msg.date < start_date:
            break
        if msg.date > end_date:
            continue
            
        quoted_text = None
        if msg.reply_to and msg.reply_to.reply_to_msg_id:
            try:
                reply = await client.get_messages(entity, ids=msg.reply_to.reply_to_msg_id)
                if reply and reply.text:
                    quoted_text = reply.text
            except:
                pass

        upsert_message(
            channel_id=channel_id,
            message_id=msg.id,
            date=msg.date.isoformat(),
            text=msg.text or "",
            quoted_text=quoted_text,
            media_type=type(msg.media).__name__ if msg.media else None,
            forward_from=getattr(msg.forward, "from_id", None) and 
                          getattr(msg.forward.from_id, "username", None) and 
                          f"@{msg.forward.from_id.username}" or None,
            reply_to_message_id=msg.reply_to.reply_to_msg_id if msg.reply_to else None
        )
        count += 1
        
        if count % 50 == 0:
            update_sync_status(channel_id, "syncing", min(99, count / 10), f"Synced {count} messages...")

    update_sync_status(channel_id, "complete", 100, f"Synced {count} messages")
    return count


def sync_all(recent: bool = False):
    """Sync all channels."""
    if not SESSION_PATH.exists():
        print("ERROR: No session. Run 'tg-sync setup' first.")
        return

    config = load_config()
    if not config:
        print("ERROR: No config. Run 'tg-sync setup' first.")
        return

    ensure_db()

    async def run():
        client = TelegramClient(str(SESSION_PATH), config["api_id"], config["api_hash"])
        await client.start()

        dialogs = await client.get_dialogs()
        entities = [d.entity for d in dialogs if isinstance(d.entity, TelethonChannel) or d.is_group]

        end_date = datetime.now(timezone.utc)
        start_date = end_date - timedelta(days=7) if recent else datetime(2024, 1, 1, tzinfo=timezone.utc)

        for entity in entities:
            if not (isinstance(entity, TelethonChannel) or hasattr(entity, "title")):
                continue
                
            title = entity.title if hasattr(entity, "title") else str(entity.id)
            channel_id = entity.id

            upsert_channel(
                channel_id=channel_id,
                title=title,
                username=getattr(entity, "username", None),
                channel_type="channel" if isinstance(entity, TelethonChannel) else "group"
            )

            print(f"Syncing {title}...")
            count = await sync_channel(client, entity, channel_id, start_date, end_date)
            print(f"  Done: {count} messages")

        await client.disconnect()

    asyncio.run(run())


def sync_channel_by_id(channel_id: int, full: bool = False):
    """Sync a specific channel by ID."""
    if not SESSION_PATH.exists():
        print("ERROR: No session. Run 'tg-sync setup' first.")
        return

    config = load_config()
    if not config:
        print("ERROR: No config. Run 'tg-sync setup' first.")
        return

    ensure_db()

    async def run():
        client = TelegramClient(str(SESSION_PATH), config["api_id"], config["api_hash"])
        await client.start()

        entity = await client.get_entity(channel_id)
        title = entity.title if hasattr(entity, "title") else str(entity.id)

        upsert_channel(
            channel_id=channel_id,
            title=title,
            username=getattr(entity, "username", None),
            channel_type="channel" if isinstance(entity, TelethonChannel) else "group"
        )

        end_date = datetime.now(timezone.utc)
        if full:
            start_date = datetime(2024, 1, 1, tzinfo=timezone.utc)
        else:
            last_date = get_last_message_date(channel_id)
            start_date = datetime.fromisoformat(last_date) if last_date else end_date - timedelta(days=7)

        print(f"Syncing {title} from {start_date.date()}...")
        count = await sync_channel(client, entity, channel_id, start_date, end_date)
        print(f"Done: {count} messages")

        await client.disconnect()

    asyncio.run(run())


def start_realtime_polling(channel_id: int):
    """Start realtime polling for a channel."""
    if not SESSION_PATH.exists():
        print("ERROR: No session.")
        return

    config = load_config()
    if not config:
        print("ERROR: No config.")
        return

    async def run():
        client = TelegramClient(str(SESSION_PATH), config["api_id"], config["api_hash"])
        await client.start()

        entity = await client.get_entity(channel_id)
        title = entity.title if hasattr(entity, "title") else str(entity.id)

        # Get last message ID
        last_id = 0
        async for msg in client.iter_messages(entity, limit=1):
            last_id = msg.id

        print(f"Realtime polling started for {title} (last_id: {last_id})")
        update_sync_status(channel_id, "realtime", 100, f"Realtime: {title}")

        while True:
            try:
                async for msg in client.iter_messages(entity, limit=50, min_id=last_id):
                    if msg.id <= last_id:
                        continue

                    quoted_text = None
                    if msg.reply_to and msg.reply_to.reply_to_msg_id:
                        try:
                            reply = await client.get_messages(entity, ids=msg.reply_to.reply_to_msg_id)
                            if reply and reply.text:
                                quoted_text = reply.text
                        except:
                            pass

                    upsert_message(
                        channel_id=channel_id,
                        message_id=msg.id,
                        date=msg.date.isoformat(),
                        text=msg.text or "",
                        quoted_text=quoted_text,
                        media_type=type(msg.media).__name__ if msg.media else None,
                        forward_from=None,
                        reply_to_message_id=msg.reply_to.reply_to_msg_id if msg.reply_to else None
                    )

                    last_id = msg.id
                    update_sync_status(channel_id, "realtime", 100, 
                                      f"Realtime: {msg.date.strftime('%H:%M:%S')} - {(msg.text or '')[:30]}...")

                await asyncio.sleep(5)
            except asyncio.CancelledError:
                print(f"Polling stopped for {title}")
                break
            except Exception as e:
                print(f"Polling error: {e}")
                await asyncio.sleep(10)

        await client.disconnect()

    asyncio.run(run())