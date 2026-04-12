#!/bin/bash
cd /root/.openclaw/agents/radar-brain/backend
exec python3 api.py >> /tmp/radar.log 2>&1
