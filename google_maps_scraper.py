# Backward-compatibility shim — the project entry point is now main.py
import asyncio
from main import main

if __name__ == "__main__":
    asyncio.run(main())
