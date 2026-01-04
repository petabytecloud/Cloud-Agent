"""
Petabyte Agent - Main Entry Point
Runs both the task fetcher and UI
"""
import threading
import logging
import sys
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Set environment variables if not already set
if not os.getenv("FASTAPI_SERVER_URL"):
    os.environ["FASTAPI_SERVER_URL"] = "https://Api.petabyte.market"

from task_fetcher import send_heartbeat
from ui import run_ui
import time

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("petabyte_agent.log")
    ]
)

def run_agent():
    """Run the agent task fetcher loop."""
    logging.info("Starting Petabyte Agent...")
    logging.info(f"Agent ID: {os.getenv('AGENT_ID', 'default')}")
    logging.info(f"API URL: {os.getenv('FASTAPI_SERVER_URL', 'https://Api.petabyte.market')}")
    
    while True:
        try:
            send_heartbeat()
            time.sleep(5)  # Heartbeat every 5 seconds
        except KeyboardInterrupt:
            logging.info("Agent stopped by user")
            break
        except Exception as e:
            logging.error(f"Error in agent loop: {e}")
            time.sleep(5)

def main():
    """Main entry point."""
    # Start UI in a separate thread
    ui_thread = threading.Thread(
        target=run_ui,
        args=('127.0.0.1', 5000, False),
        daemon=True
    )
    ui_thread.start()
    logging.info("UI started on http://127.0.0.1:5000")
    
    # Run agent in main thread
    try:
        run_agent()
    except KeyboardInterrupt:
        logging.info("Shutting down...")
        sys.exit(0)

if __name__ == "__main__":
    main()

