from datetime import datetime
def log(item):
    print(f"[{datetime.utcnow().isoformat()}] {item}")
