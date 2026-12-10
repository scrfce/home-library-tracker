
import sys
sys.path.insert(0, r"C:\Users\Hydra\AppData\Local\Temp\opencode\day16_peer\taskpulse-tracker-main")
from config.settings import load_config
from src.app import TaskPulseApp
from src.domain.contracts import UserRole, TaskStatus

app = TaskPulseApp(config=load_config())
app.register_user("admin", "a@t.io", "admin12345", UserRole.ADMINISTRATOR)
app.register_user("observer2", "o@t.io", "observer123", UserRole.OBSERVER)
app.login("admin", "admin12345")
t = app.create_ticket("prj", "Watcher test", "desc", estimated_hours=2.0)
app.login("observer2", "observer123")
for name, fn in (
    ("observer_move", lambda: app.move_ticket(t.id, TaskStatus.TODO).status.value),
    ("observer_log", lambda: app.log_spent_time(t.id, 10, "obs").duration_minutes),
    ("observer_assign", lambda: app.assign_ticket(t.id, None).issue_key),
):
    try: print(name, "OK ->", fn())
    except Exception as e: print(name, type(e).__name__, "->", e)
app.login("admin", "admin12345")
for i in range(4):
    task = app.create_ticket("prj", f"WIP {i}", "desc", estimated_hours=1.0)
    try:
        app.move_ticket(task.id, TaskStatus.TODO)
        app.move_ticket(task.id, TaskStatus.IN_PROGRESS)
        print("wip_move", i, "OK")
    except Exception as e:
        print("wip_move", i, type(e).__name__, "->", e)
try:
    print("capacity_zero", app.get_sprint_metrics(capacity_hours=0))
except Exception as e:
    print("capacity_zero", type(e).__name__, "->", e)
app.shutdown()
