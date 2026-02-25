from __future__ import annotations

import argparse
import asyncio

from dotenv import load_dotenv
from livekit import api


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create room and dispatch LiveKit agent job")
    parser.add_argument("--room", default="voice-test-room", help="Room name to create/use")
    parser.add_argument(
        "--agent-name",
        default="voice-orchestrator",
        help="Agent name registered by worker (AGENT_NAME/BOT_IDENTITY)",
    )
    parser.add_argument("--metadata", default="", help="Optional dispatch metadata string")
    parser.add_argument(
        "--keep-room",
        action="store_true",
        help="Do not reset room before dispatch (default behavior resets room for clean testing)",
    )
    return parser.parse_args()


async def main() -> None:
    load_dotenv(override=False)
    args = parse_args()

    lk = api.LiveKitAPI()
    try:
        if not args.keep_room:
            # For stable local testing, reset room state to remove stale participants/tracks.
            try:
                await lk.room.delete_room(api.DeleteRoomRequest(room=args.room))
                print(f"Deleted existing room: {args.room}")
            except Exception as exc:
                print(f"Room delete skipped: {exc}")

        # Create room.
        await lk.room.create_room(api.CreateRoomRequest(name=args.room, empty_timeout=300))
        print(f"Created room: {args.room}")

        # Keep one active dispatch per (room, agent_name) to avoid overlapping jobs.
        existing = await lk.agent_dispatch.list_dispatch(args.room)
        duplicate_dispatches = [d for d in existing if d.agent_name == args.agent_name]
        for d in duplicate_dispatches:
            await lk.agent_dispatch.delete_dispatch(dispatch_id=d.id, room_name=args.room)
            print(f"Deleted existing dispatch: {d.id}")

        req = api.CreateAgentDispatchRequest(room=args.room, agent_name=args.agent_name)
        if args.metadata:
            req.metadata = args.metadata

        dispatch = await lk.agent_dispatch.create_dispatch(req)
        print(f"Dispatched agent '{args.agent_name}' to room '{args.room}'")
        print(f"Dispatch ID: {dispatch.id}")
    finally:
        await lk.aclose()


if __name__ == "__main__":
    asyncio.run(main())
