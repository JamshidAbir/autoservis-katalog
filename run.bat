@echo off
cd /d D:\Premium\web
C:\Users\Progress\AppData\Local\Programs\Python\Python312\python.exe -m uvicorn main:app --reload --port 8000
