"""
wsgi.py — Gunicorn 入口
Render 啟動指令：gunicorn wsgi:application
"""
import os
from app import app, start_scheduler

start_scheduler()
application = app
