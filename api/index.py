"""Vercel serverless entry point for the Astra AI FastAPI application."""
from app.main import app

# Vercel's Python runtime detects the ASGI application named ``app``.
