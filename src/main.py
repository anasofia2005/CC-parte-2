import argparse
import sys

from config import Config, ConfigError
from eventcast import transport


def main():
    p = argparse.ArgumentParser()
    p.add_argument("role", choices=["broker", "publisher", "subscriber"])
    p.add_argument("--id", required=True)
    p.add_argument("--config", required=True)
    args = p.parse_args()

    try:
        cfg = Config.load(args.config, args.role)
    except (OSError, ConfigError) as e:
        print(f"erro de configuração: {e}", file=sys.stderr)
        return 2

    transport.configure(f"{args.role}:{args.id}")   # gancho de perdas (só em testes)

    if args.role == "broker":
        from broker.broker import run
    elif args.role == "publisher":
        from publisher.publisher import run
    else:
        from subscriber.subscriber import run
    run(args.id, cfg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
