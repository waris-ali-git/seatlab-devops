from locust import HttpUser, task, between
class Visitor(HttpUser):
    wait_time=between(0.08,0.18)
    @task
    def browse(self):
        with self.client.get("/api/sessions",catch_response=True,timeout=10) as r:
            if r.status_code!=200 or len(r.json())!=6:
                r.failure("Incomplete workshop list")
