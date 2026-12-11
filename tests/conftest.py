import os

os.environ["DEMO_MODE"] = "1"
os.environ.pop("ANTHROPIC_API_KEY", None)
