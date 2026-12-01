"""Small-process request throttling; use Redis counters when configured."""
from __future__ import annotations
import os, threading, time
from collections import defaultdict, deque
from fastapi import HTTPException, Request

_events=defaultdict(deque);_lock=threading.Lock()

def rate_limit(request:Request,scope:str,limit:int,window_seconds:int=60):
    host=request.client.host if request.client else "unknown"
    redis_url=os.getenv("REDIS_URL")
    if redis_url:
        try:
            from redis import Redis
            client=Redis.from_url(redis_url,socket_connect_timeout=1);key=f"rate:{scope}:{host}:{int(time.time()//window_seconds)}"
            count=client.incr(key)
            if count==1:client.expire(key,window_seconds+1)
            if count>limit:raise HTTPException(429,"Request limit reached. Wait before retrying.")
            return
        except HTTPException:raise
        except Exception as exc:
            if os.getenv("RATE_LIMIT_FAIL_CLOSED", "false").lower() in {"1", "true", "yes"}:
                raise HTTPException(503, "Rate limiting service is unavailable; request denied.") from exc
    now=time.monotonic();key=(scope,host)
    with _lock:
        events=_events[key]
        while events and events[0]<=now-window_seconds:events.popleft()
        if len(events)>=limit:raise HTTPException(429,"Request limit reached. Wait before retrying.")
        events.append(now)
