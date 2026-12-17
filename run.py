"""Start CodeGuard AI:  python run.py   then open http://127.0.0.1:8000"""
import os
import sys
from dotenv import load_dotenv

import uvicorn
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

if __name__ == "__main__":
    backend = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend")
    os.chdir(backend)
    sys.path.insert(0, backend)
    uvicorn.run("api.main:app", host="127.0.0.1", port=8000, reload=False)
