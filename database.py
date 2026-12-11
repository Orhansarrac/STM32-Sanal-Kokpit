from datetime import datetime
from tinydb import TinyDB


class FlightDatabase:
    def __init__(self, db_path="flight_db.json"):
        self.db = TinyDB(db_path, indent=2, ensure_ascii=False)
        self.logs_table = self.db.table("flight_logs")

    def add_log(self, event_type, speed, direction, stm_mode, pos_x, pos_y):
        record = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "event": event_type,
            "speed": int(speed),
            "direction": direction,
            "stm_mode": stm_mode,
            "pos_x": round(pos_x, 1),
            "pos_y": round(pos_y, 1),
        }
        self.logs_table.insert(record)
        return record

    def get_recent_logs(self, limit=12):
        all_docs = self.logs_table.all()
        return list(reversed(all_docs[-limit:]))

    def get_total_count(self):
        return len(self.logs_table)