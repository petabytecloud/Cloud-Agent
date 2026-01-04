import time
import httpx
import logging
import json
import os
from notebook import run_notebook_code
from vm import launch_vm_task
import asyncio
import subprocess
import uuid

# API Configuration
FASTAPI_SERVER_URL = "https://Api.petabyte.market"  # Production API URL
API_KEY = os.getenv("PETABYTE_API_KEY", "supersecretkey")  # Load from environment
AGENT_ID = os.getenv("AGENT_ID", str(uuid.uuid4()))  # Generate unique ID if not set

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s: %(message)s")

def send_heartbeat():
    try:
        response = httpx.post(
            f"{FASTAPI_SERVER_URL}/heartbeat",
            params={"agent_id": AGENT_ID},
            headers={"X-API-KEY": API_KEY},
            timeout=10
        )
        if response.status_code == 200:
            logging.info("💓 Heartbeat sent successfully - No tasks available")
        elif response.status_code == 202:
            logging.info("📬 Notebook task available, fetching...")
            fetch_task()
        elif response.status_code == 426:
            logging.info("⚙️ VM task available, fetching VM task config...")
            fetch_vm_task()
        else:
            logging.warning(f"⚠️ Heartbeat failed: {response.status_code} {response.text}")
    except httpx.ConnectError as e:
        logging.error(f"❌ Connection error: {e}. Check if API is accessible at {FASTAPI_SERVER_URL}")
    except Exception as e:
        logging.error(f"❌ Exception during heartbeat: {e}")

def fetch_task():
    try:
        response = httpx.get(
            f"{FASTAPI_SERVER_URL}/send_task",
            params={"agent_id": AGENT_ID},
            headers={"X-API-KEY": API_KEY},
            timeout=30
        )
        if response.status_code == 200:
            task = response.json()
            task_id = task.get("task_id")
            code = task.get("code", "")
            logging.info(f"📥 Notebook task received (ID: {task_id})")
            
            # Update UI
            update_ui_status(f"Notebook Task #{task_id}", "running")
            
            # Execute notebook
            result = asyncio.run(run_notebook_code(code))
            logging.info(f"✅ Task execution complete")
            
            # Submit result
            submit_task_result(task_id, result, "completed")
            
            # Update UI
            try:
                import ui
                ui.agent_status["tasks_completed"] += 1
                ui.agent_status["current_task"] = None
                ui.agent_status["status"] = "idle"
            except:
                pass
        else:
            logging.warning(f"⚠️ Task fetch failed: {response.status_code} {response.text}")
    except Exception as e:
        logging.error(f"❌ Exception while fetching task: {e}")
        # Try to submit error result if we have task_id
        try:
            if 'task_id' in locals():
                submit_task_result(task_id, {"error": str(e)}, "failed")
                # Update UI
                try:
                    import ui
                    ui.agent_status["tasks_failed"] += 1
                    ui.agent_status["current_task"] = None
                    ui.agent_status["status"] = "idle"
                except:
                    pass
        except:
            pass

def fetch_vm_task():
    try:
        response = httpx.get(
            f"{FASTAPI_SERVER_URL}/send_task",
            params={"agent_id": AGENT_ID},
            headers={"X-API-KEY": API_KEY},
            timeout=30
        )
        if response.status_code == 200:
            task = response.json()
            task_id = task.get("task_id")
            logging.info(f"🔧 VM Task received (ID: {task_id}): {task}")

            # Update UI
            update_ui_status(f"VM Task #{task_id}", "running")

            # Launch VM and get details
            vm_details = launch_vm_task(
                task_id=task_id,
                vm_type=task.get("vm_type", "docker"),
                cpu=task.get("cpu", 2),
                ram=task.get("ram", 2),
                cuda=task.get("cuda", False)
            )
            
            # Submit VM details to API
            submit_vm_details(task_id, vm_details)
            
            # Update UI
            try:
                import ui
                ui.agent_status["tasks_completed"] += 1
                ui.agent_status["current_task"] = None
                ui.agent_status["status"] = "idle"
            except:
                pass
        else:
            logging.warning(f"⚠️ VM Task fetch failed: {response.status_code} {response.text}")
    except Exception as e:
        logging.error(f"❌ Exception while fetching VM task: {e}")
        # Try to submit error if we have task_id
        if 'task_id' in locals():
            submit_vm_details(task_id, {
                "vm_type": task.get("vm_type", "unknown"),
                "vm_id": "error",
                "status": "failed",
                "error": str(e)
            })

def submit_task_result(task_id: int, result: dict, status: str):
    """Submit task execution result to API."""
    try:
        response = httpx.post(
            f"{FASTAPI_SERVER_URL}/submit_task_result",
            json={
                "task_id": task_id,
                "result": json.dumps(result),
                "status": status
            },
            headers={"X-API-KEY": API_KEY},
            timeout=10
        )
        if response.status_code == 200:
            logging.info(f"✅ Task result submitted successfully")
        else:
            logging.warning(f"⚠️ Failed to submit result: {response.status_code} {response.text}")
    except Exception as e:
        logging.error(f"❌ Exception while submitting result: {e}")

def submit_vm_details(task_id: int, vm_details: dict):
    """Submit VM details to API."""
    try:
        response = httpx.post(
            f"{FASTAPI_SERVER_URL}/submit_vm_details",
            json={
                "task_id": task_id,
                "vm_type": vm_details.get("vm_type", "unknown"),
                "vm_id": vm_details.get("vm_id", ""),
                "ip_address": vm_details.get("ip_address"),
                "port": vm_details.get("port"),
                "connection_string": vm_details.get("connection_string"),
                "status": vm_details.get("status", "running")
            },
            headers={"X-API-KEY": API_KEY},
            timeout=10
        )
        if response.status_code == 200:
            logging.info(f"✅ VM details submitted successfully")
        else:
            logging.warning(f"⚠️ Failed to submit VM details: {response.status_code} {response.text}")
    except Exception as e:
        logging.error(f"❌ Exception while submitting VM details: {e}")

def update_ui_status(task_info=None, status="idle"):
    """Update UI status if UI is running."""
    try:
        import ui
        if task_info:
            ui.agent_status["current_task"] = task_info
        ui.agent_status["status"] = status
    except:
        pass  # UI not running or not imported

if __name__ == "__main__":
    while True:
        send_heartbeat()
        time.sleep(5)
