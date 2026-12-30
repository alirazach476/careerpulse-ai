"""Encryption of resume text and profiles at rest (Fernet, key from the RESUME_KEY environment variable)."""
from __future__ import annotations

import json
import os

from cryptography.fernet import Fernet
from dotenv import load_dotenv


def _f() -> Fernet:
    load_dotenv()
    k = os.environ.get("RESUME_KEY")
    if not k: raise RuntimeError("RESUME_KEY is not set; resumes cannot be stored")
    return Fernet(k.encode())


def enc(obj) -> bytes:
    return _f().encrypt(json.dumps(obj).encode())


def dec(b: bytes | memoryview):
    return json.loads(_f().decrypt(bytes(b)))
