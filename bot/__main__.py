"""Entry point.

    python -m bot peek   -> prints has_work=true/false (cheap check, standard library only)
    python -m bot poll   -> turns new photo messages into listings
    python -m bot mail   -> forwards new Vinted emails to Telegram
"""
import sys


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "poll"
    if cmd == "peek":
        from .peek import peek
        peek()
    elif cmd == "poll":
        from .listings import poll
        poll()
    elif cmd == "mail":
        from .mail import check
        check()
    else:
        sys.exit(f"unknown command: {cmd}")


if __name__ == "__main__":
    main()
