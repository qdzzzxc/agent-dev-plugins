---
name: load-test-services
description: "Plans, builds, runs, and reports load tests of HTTP services and ML pipelines with measured CPU, RAM, GPU/VRAM, thread, and disk usage, then derives pod requests and limits for a deployment request. Use when asked for a load test, stress test, performance or throughput check, latency under load, resource sizing, how much CPU/memory/GPU a service needs, or a resource request for Kubernetes or Portainer, even if the words load test are not used."
---

# Load Test Services

Measure the service under the pod's own limits and write a report where every number comes from a run. Gather the infrastructure facts first, mostly without the human.

## Workflow

1. Warm up per [the interview guide](references/interview.md): read the repository, run `assets/collect_env.py` and a trial start, fill the infrastructure card with a source per fact, and send the human one message with at most 5–7 open items, each with a proposed default.
2. Write code only after the human answers that message; record every accepted default as an assumption.
3. Classify the service per [the service archetypes](references/archetypes.md): short request–response or heavy background jobs, and pick scenarios, stages, and capacity metrics.
4. Build the harness per [the harness guide](references/harness.md) from the assets: server with pod limits, generator in its PID and network namespaces, cgroup v2 and `nvidia-smi` measurements.
5. Run the main test, then the variant with real storage if planned; for heavy jobs run on real processing and measure cold start separately.
6. Collect the writable layer, log volume, data size, and the environment passport after the run.
7. Write the report per [the report template](references/report-template.md) and derive requests and limits from the measurements with an explicit margin.

## Rules

- Every number in the report comes from the run JSON or `collect_env.py`; otherwise write «не измерено».
- Always report CPU, RAM, GPU/VRAM, threads, disk, and logs; state «GPU не требуется» explicitly when there is none.
- Never call live external APIs, production systems, or personal data without the human's explicit yes; use recorded responses and stubs.
- Validate the business result in the full-cycle scenario: fast failures must not count as throughput.
- Measure on Linux with cgroup v2; report resources as unmeasured elsewhere.
- Do not hide failed stages or silently change parameters; report the stage, codes, and server logs.

## Assets

- `assets/load_test_template.py` → `scripts/load_test.py`: stages, scenarios, health probe, JSON after each stage.
- `assets/resource_monitor.py` → `scripts/resource_monitor.py`: CPU, throttling, memory, OOM, threads, GPU/VRAM.
- `assets/compose.loadtest.yml` → `loadtest-server` and `loadtest` services under the `tools` profile.
- `assets/collect_env.py`: run on the host; paste its output into the report.

## Adjacent skills

Hand off when the skill is installed; otherwise apply this skill's own rules and continue: $containerize-python-apps (Dockerfile, Compose, and resource limits of the service), $instrument-observability (production metrics and traces), $develop-ml-systems (model serving and GPU inference), $build-fastapi-services (the HTTP service itself).
