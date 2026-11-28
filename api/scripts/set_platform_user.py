"""Create or update a platform user's role."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from config import get_settings  # noqa: E402
from models import PlatformUser  # noqa: E402
from permissions import UserRole  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="设置平台用户角色")
    parser.add_argument("--user-id", required=True, help="Supabase 用户 UUID")
    parser.add_argument(
        "--role",
        required=True,
        choices=[role.value for role in UserRole],
        help="平台角色",
    )
    parser.add_argument(
        "--disable",
        action="store_true",
        help="保留角色但禁止登录平台",
    )
    args = parser.parse_args()

    engine = create_engine(get_settings().mysql_sync_url)
    with Session(engine) as session:
        user = session.get(PlatformUser, args.user_id)
        if user is None:
            user = PlatformUser(
                user_id=args.user_id,
                role=args.role,
                is_enabled=not args.disable,
            )
            session.add(user)
        else:
            user.role = args.role
            user.is_enabled = not args.disable
        session.commit()
        print(f"user_id={user.user_id} role={user.role} enabled={user.is_enabled}")

    engine.dispose()


if __name__ == "__main__":
    main()
