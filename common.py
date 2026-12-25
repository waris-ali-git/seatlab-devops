import os
import time
import requests
from flask import Flask, Response, request, g
from prometheus_client import Histogram, generate_latest, CONTENT_TYPE_LATEST

durations = Histogram("seat_http_seconds", "Completed business requests",
                          ["service", "path", "status"],
                          buckets=(.002,.005,.01,.02,.05,.1,.2,.5,1,2,5,10))

def app_for(name):
    app = Flask(name)
    @app.before_request
    def start():
        g.start = time.monotonic()
    @app.after_request
    def record(response):
        rule = request.url_rule
        if rule and rule.rule not in ("/metrics", "/health", "/ready"):
            durations.labels(name, rule.rule, str(response.status_code)).observe(
                time.monotonic() - g.start)
        return response
    @app.get("/health")
    def health():
        return dict(service=name, version=os.getenv("RELEASE", "v1"),
                    pod=os.getenv("HOSTNAME",name))
    @app.get("/metrics")
    def metrics():
        return Response(generate_latest(),content_type=CONTENT_TYPE_LATEST)
    @app.errorhandler(requests.RequestException)
    def unavailable(error):
        return {"message":"A service is unavailable. Please retry."}, 503
    return app

def run(app):
    from waitress import serve
    serve(app, host=os.getenv("BIND","0.0.0.0"),
          port=int(os.getenv("PORT","8080")), threads=8)
