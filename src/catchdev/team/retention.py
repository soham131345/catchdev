from datetime import datetime,timezone,timedelta
def cutoff(days: int) -> str:
    if days<1: raise ValueError("Retention days must be positive")
    return (datetime.now(timezone.utc)-timedelta(days=days)).isoformat().replace("+00:00","Z")
