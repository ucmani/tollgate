from tollgate.keys import create_key, revoke_key, init_db
import sys
from tollgate.keys import get_usage

USAGE = (
    "Usage:\n"
    "  python cli.py create <owner>\n"
    "  python cli.py revoke <key_id>"
)

def main() -> None:
    init_db()
    if len(sys.argv) != 3 or sys.argv[1] not in ("create", "revoke"):
        sys.exit(USAGE)

    command, value = sys.argv[1], sys.argv[2]

    if command == "create":
        key = create_key(value)
        print(f"API key for {value} (shown once, save it now):")
        print(key)
    elif command == "usage":
        owner = value
        rows = get_usage(owner)
        if not rows:
            print(f"no usage recorded for {owner}")
        else:
            print(f"{'day':<12}{'requests':>10}{'prompt':>12}{'completion':>12}")
            for day, requests, prompt_tokens, completion_tokens in rows:
                print(f"{day:<12}{requests:>10}{prompt_tokens:>12}{completion_tokens:>12}")

    else:
        revoke_key(value)
        print(f"Revoked key_id {value}")


if __name__ == "__main__":
    main()

