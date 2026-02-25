from __future__ import annotations

import argparse
from datetime import timedelta
import os

from dotenv import load_dotenv
from livekit import api


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate LiveKit participant token")
    parser.add_argument("--room", default="voice-test-room", help="Room name")
    parser.add_argument("--identity", default="test-user", help="Participant identity")
    parser.add_argument("--name", default="Test User", help="Display name")
    parser.add_argument("--ttl", type=int, default=3600, help="Token validity in seconds")
    return parser.parse_args()


def main() -> None:
    load_dotenv(override=False)

    url = os.getenv("LIVEKIT_URL")
    api_key = os.getenv("LIVEKIT_API_KEY")
    api_secret = os.getenv("LIVEKIT_API_SECRET")

    if not url or not api_key or not api_secret:
        raise RuntimeError("Missing LIVEKIT_URL/LIVEKIT_API_KEY/LIVEKIT_API_SECRET in .env")

    args = parse_args()

    token = (
        api.AccessToken(api_key=api_key, api_secret=api_secret)
        .with_identity(args.identity)
        .with_name(args.name)
        .with_grants(
            api.VideoGrants(
                room_join=True,
                room=args.room,
                can_publish=True,
                can_subscribe=True,
                can_publish_data=True,
            )
        )
        .with_ttl(timedelta(seconds=args.ttl))
    )

    print(f"LIVEKIT_URL={url}")
    print(token.to_jwt())


if __name__ == "__main__":
    main()
