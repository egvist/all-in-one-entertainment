from datetime import datetime, timezone

def year_to_unix_range(year: int) -> tuple[int, int]:

    if type(year) is not int:
        raise ValueError("Year must be an integer")
    
    if not 1970 <= year <= 2100:
        raise ValueError("Year must be between 1970 and 2100")
    
    start_date = datetime(year, 1, 1, tzinfo=timezone.utc)
    end_date = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
    start_unix = int(start_date.timestamp())
    end_unix = int(end_date.timestamp())
    return start_unix, end_unix