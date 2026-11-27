"""Bounded route metrics and optional operator-configured OTLP tracing."""
import os
from prometheus_client import CollectorRegistry,Counter,Histogram,generate_latest
from opentelemetry import trace

REGISTRY=CollectorRegistry()
REQUESTS=Counter("cyberforge_http_requests","HTTP requests by route template",["method","route","status"],registry=REGISTRY)
LATENCY=Histogram("cyberforge_http_duration_seconds","HTTP request latency",["method","route"],buckets=(.01,.025,.05,.1,.25,.5,1,2.5,5,10,30),registry=REGISTRY)
provider=None

def configure():
    global provider
    endpoint=os.getenv("CYBERFORGE_OTLP_ENDPOINT","")
    if not endpoint or provider is not None: return
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.trace.sampling import TraceIdRatioBased
    provider=TracerProvider(resource=Resource.create({"service.name":"cyberforge-api"}),sampler=TraceIdRatioBased(.1))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint,timeout=3),max_queue_size=512,max_export_batch_size=64))

def tracer():
    return provider.get_tracer("cyberforge.http") if provider else trace.get_tracer("cyberforge.http")

def observe(method,route,status,duration):
    method=method if method in ("GET","POST","PUT","DELETE","PATCH","HEAD","OPTIONS") else "OTHER"
    REQUESTS.labels(method,route,str(status)).inc()
    LATENCY.labels(method,route).observe(duration)

def metrics():
    return generate_latest(REGISTRY)

def shutdown():
    global provider
    if provider:
        provider.shutdown()
        provider=None
