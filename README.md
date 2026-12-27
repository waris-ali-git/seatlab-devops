# SeatLab

A small workshop booking application with three Flask services and PostgreSQL. The browser
opens the web service, which joins catalog entries and reservation counts. Booking checks
capacity with the catalog and serializes competing writes with a PostgreSQL transaction
lock. Unique (workshop, attendee) pairs enforce one seat per code. Use synthetic codes only.

## Run the browser tests

Use a dedicated test machine with Git, Python 3.10+, Chrome, Docker Engine with Compose v2
and a Python virtual environment. Run the following commands in a POSIX shell.

```sh
python -m pip install -r booking/requirements.txt -r requirements-test.txt
export DB_PASSWORD="$(python -c 'import secrets; print(secrets.token_hex(24))')"
docker compose up -d --build
curl --retry 20 --retry-connrefused --retry-delay 2 -f http://127.0.0.1:18780/ready
python -m pytest tests/unit --junitxml=artifacts/unit.xml
python -m pytest tests/functional --junitxml=artifacts/functional.xml
python tests/race.py
docker compose down -v
```

The concurrency test requires an empty sixth workshop. The final command discards this
project's test database. Opening http://127.0.0.1:18780 before teardown shows all six sessions.

## Configure the Jenkins pipeline

1. On a dedicated local Jenkins agent, install the same tools as above, kubectl and
   Minikube. Give the agent access to Docker. Install the Git, GitHub, Pipeline,
   Docker Pipeline and JUnit plugins. Use the Python environment from the test step.
2. Create a Pipeline from SCM job using the HTTPS clone URL for this repository,
   branch */main and the root Jenkinsfile. Build once to initialize the push trigger.
3. With permission to administer repository hooks, use the official GitHub CLI extension
   for a local webhook. Replace the repository or port when using another installation.

```sh
gh extension install cli/gh-webhook
gh webhook forward --repo=waris-ali-git/seatlab-devops --events=push --url=http://127.0.0.1:18785/github-webhook/
```

Keep the forwarder running only during the exercise. A push to main should create a new
build. A build stops at a failed command. The job publishes JUnit results and archives
browser screenshots, metrics and workload reports in artifacts.

## Choose the execution mode

* Minikube is the default. The job creates a fresh Docker-driver profile per build and
  enables Metrics Server. A run requires the host capacity documented by Minikube.
* The small-host alternative uses SEAT_DRIVER=k3s and an existing disposable Docker
  node named seatlab-k3s, with localhost port mappings 18781:30080, 18782:30090 and
  18783:30300. It needs a working Metrics Server and cluster DNS. Use a dedicated node
  without a seatlab namespace or seatlab-pg PV. Dispose of that node after the lab.
* By default, images load directly into the node. To push to public Docker Hub repositories,
  create Jenkins username/password credentials named seatlab-hub using a Docker access token,
  and set HUB_USER to the authorized namespace. Tags combine a short Git revision and
  the Jenkins build number. The deployment then uses those same registry references.
* Set RUN_LOAD=yes to force one catalog pod to terminate, roll out the v2 display release,
  and run Locust at 1, 5 and 16 users. The HPA activates after the single-replica control.
  For a K3s run, open Grafana at http://127.0.0.1:18783/d/seatlab/workload and Prometheus
  at http://127.0.0.1:18782/targets. For Minikube, use kubectl port-forward for these Services.
* SEAT_VERIFY is the number of seconds to wait before cleanup (default 180). The cleanup
  stage removes the test project, the namespace and PV owned by this build, and generated
  image tags. The hostPath is temporary single-node storage. Removing a retained PV alone
  leaves its contents on the node until the disposable node is removed.

Access to the anonymous Grafana viewer and these unencrypted lab services should remain
limited to localhost. This setup models pod recovery on one machine. It does not provide
multi-node failover, an external database backup or production authentication.

## Source map

- Jenkinsfile and ci.py implement the pipeline and stage checks.
- web, catalog and booking contain the service code, pinned packages and Dockerfiles.
- k8s contains Deployments, Services, persistent storage and the CPU autoscaler.
- monitor contains the read-only collector, Prometheus configuration and Grafana dashboard.
- tests contains per-service unit tests, the Selenium workflows, concurrent writes,
  the workload experiment and the local monitoring screenshot checks.
AWS EC2 automated deployment verification
