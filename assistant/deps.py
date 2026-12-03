"""Shared FastAPI dependencies: the one MFS client and the one chat engine built in main.py.
Tests swap them through `app.dependency_overrides`."""

from fastapi import Request
from mcp_client import MfsClient

from ai.service import ChatEngine


def get_mfs(request: Request) -> MfsClient:
    return request.app.state.mfs


def get_chat(request: Request) -> ChatEngine:
    return request.app.state.chat
