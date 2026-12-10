
import sys
sys.path.insert(0, r"C:\Users\Hydra\AppData\Local\Temp\opencode\day16_peer\taskpulse-tracker-main")
from config.settings import load_config
from src.app import TaskPulseApp
from src.domain.contracts import UserRole, TaskStatus, TaskPriority, TaskType

app = TaskPulseApp(config=load_config())
app.register_user("admin", "admin@taskpulse.io", "admin12345", UserRole.ADMINISTRATOR)
app.login("admin", "admin12345")
app.register_user("observer1", "obs@taskpulse.io", "observer123", UserRole.OBSERVER)

def probe(name, fn):
    try:
        result = fn()
        print(f"{name}: OK -> {result}")
    except Exception as e:
        print(f"{name}: {type(e).__name__} -> {e}")

probe("observer_create",
      lambda: app.create_ticket("prj", "Obs task", "desc", estimated_hours=1.0).issue_key)
app.login("admin", "admin12345")
t = app.create_ticket("prj", "Estimate 2h", "desc", estimated_hours=2.0)
probe("overlog_300min", lambda: app.log_spent_time(t.id, 300, "over").duration_minutes)
print("metrics_after_overlog:", app.get_sprint_metrics()["remaining_hours"], "hours remaining")
probe("comment_501", lambda: app.log_spent_time(t.id, 10, "x" * 501).id)
probe("title_201", lambda: app.create_ticket("prj", "t" * 201, "d", estimated_hours=1.0).issue_key)
probe("duplicate_user", lambda: app.register_user("admin", "admin@taskpulse.io", "admin12345", UserRole.ADMINISTRATOR).username)
for code in ("1", "2", "3", "4"):
    pass
app.move_ticket(t.id, TaskStatus.TODO)
app.move_ticket(t.id, TaskStatus.IN_PROGRESS)
app.move_ticket(t.id, TaskStatus.CODE_REVIEW)
app.move_ticket(t.id, TaskStatus.DONE)
probe("log_on_done", lambda: app.log_spent_time(t.id, 10, "after done").id)
app.shutdown()
