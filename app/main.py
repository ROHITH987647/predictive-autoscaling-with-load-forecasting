import os, random, time
from fastapi import FastAPI, Query
from fastapi.responses import Response
from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST
app=FastAPI(title="Predictive Autoscaling Workload")
REQ=Counter("workload_http_requests_total","HTTP requests",["method","path","status"])
LAT=Histogram("workload_http_request_duration_seconds","Request duration",["method","path"],buckets=(.005,.01,.025,.05,.1,.25,.5,1,2,5))
INFLIGHT=Gauge("workload_inflight_requests","Requests in progress")
WORK=Counter("workload_compute_units_total","Synthetic work units")
@app.get("/health")
def health(): REQ.labels("GET","/health","200").inc(); return {"status":"ok"}
@app.get("/work")
def work(units:int=Query(10,ge=1,le=1000),jitter_ms:int=Query(10,ge=0,le=2000)):
    s=time.perf_counter(); INFLIGHT.inc()
    try:
        v=0.0
        for i in range(units*25000): v+=(i%97)*0.000001
        if jitter_ms: time.sleep(random.uniform(0,jitter_ms)/1000)
        WORK.inc(units); REQ.labels("GET","/work","200").inc()
        return {"status":"completed","units":units,"value":round(v,6),"pod":os.getenv("HOSTNAME","local")}
    finally:
        INFLIGHT.dec(); LAT.labels("GET","/work").observe(time.perf_counter()-s)
@app.get("/metrics")
def metrics(): return Response(generate_latest(),media_type=CONTENT_TYPE_LATEST)
