from __future__ import annotations

import argparse
import asyncio
import json
import os
import uuid
from datetime import timedelta

from dotenv import load_dotenv
from livekit import api, rtc


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Send persona switch command over LiveKit data channel")
    parser.add_argument("--room", default="voice-test-room", help="Room name")
    parser.add_argument(
        "--command",
        required=True,
        choices=[
            "switch_to_assistant",
            "switch_to_chancellor",
            "switch_to_female_assistant",
        ],
        help="Persona switch command",
    )
    parser.add_argument(
        "--topic",
        default="persona",
        help="Optional data topic",
    )
    return parser.parse_args()


async def main() -> None:
    load_dotenv(override=False)
    args = parse_args()

    url = os.getenv("LIVEKIT_URL")
    api_key = os.getenv("LIVEKIT_API_KEY")
    api_secret = os.getenv("LIVEKIT_API_SECRET")
    if not url or not api_key or not api_secret:
        raise RuntimeError("Missing LIVEKIT_URL/LIVEKIT_API_KEY/LIVEKIT_API_SECRET in .env")

    identity = f"persona-cmd-{uuid.uuid4().hex[:8]}"
    token = (
        api.AccessToken(api_key=api_key, api_secret=api_secret)
        .with_identity(identity)
        .with_name("Persona Command Sender")
        .with_ttl(timedelta(minutes=5))
        .with_grants(
            api.VideoGrants(
                room_join=True,
                room=args.room,
                can_publish_data=True,
                can_publish=False,
                can_subscribe=False,
            )
        )
        .to_jwt()
    )

    payload = json.dumps({"type": "persona", "value": args.command})

    room = rtc.Room()
    try:
        await room.connect(url, token)
        await room.local_participant.publish_data(
            payload,
            reliable=True,
            topic=args.topic,
        )
        print(f"Sent command to room '{args.room}': {args.command}")
    finally:
        await room.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
