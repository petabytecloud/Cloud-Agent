import nbformat
from nbclient import NotebookClient
import time
import logging
import base64
import json
import subprocess
import uuid
import os
import tempfile
import sys
from typing import List, Union

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s: %(message)s")

TIMEOUT = 300  # 5 minutes for local execution

# Decorator to time any async function
def timed(func):
    async def wrapper(*args, **kwargs):
        start = time.time()
        try:
            result = await func(*args, **kwargs)
            duration = round(time.time() - start, 4)
            return {"result": result, "duration_seconds": duration}
        except Exception as e:
            duration = round(time.time() - start, 4)
            logging.exception("Execution failed")
            return {"error": str(e), "duration_seconds": duration}
    return wrapper

@timed
async def run_notebook_code(code: Union[str, List[str], dict]) -> List[dict]:
    logging.info("Received code for local execution")

    # Prepare notebook
    if isinstance(code, dict):
        nb = nbformat.from_dict(code)
    else:
        nb = nbformat.v4.new_notebook()
        cells = [code] if isinstance(code, str) else code
        nb.cells = [nbformat.v4.new_code_cell(c) for c in cells]

    # Use temp directory (Windows compatible)
    temp_dir = tempfile.gettempdir()
    notebook_id = str(uuid.uuid4())
    input_path = os.path.join(temp_dir, f"{notebook_id}_input.ipynb")
    output_path = os.path.join(temp_dir, f"{notebook_id}_output.ipynb")

    try:
        # Save notebook to temp file
        with open(input_path, "w", encoding="utf-8") as f:
            nbformat.write(nb, f)

        # Execute notebook locally using nbclient
        logging.info(f"Executing notebook: {input_path}")
        client = NotebookClient(nb, timeout=TIMEOUT, kernel_name='python3')
        client.execute()
        
        # Save executed notebook
        with open(output_path, "w", encoding="utf-8") as f:
            nbformat.write(nb, f)

        # Extract outputs
        output_objects = []
        for cell in nb.cells:
            for output in cell.get("outputs", []):
                if output["output_type"] == "execute_result":
                    output_objects.append({"type": "text", "value": output["data"].get("text/plain", "")})
                elif output["output_type"] == "stream":
                    output_objects.append({"type": "text", "value": output.get("text", "")})
                elif output["output_type"] == "error":
                    output_objects.append({"type": "error", "value": f"{output['ename']}: {output['evalue']}"})
                elif output["output_type"] == "display_data":
                    data = output.get("data", {})
                    if "image/png" in data:
                        output_objects.append({"type": "image", "mime": "image/png", "base64": data["image/png"]})
                    elif "text/html" in data:
                        output_objects.append({"type": "html", "value": data["text/html"]})

        logging.info("Notebook execution complete")

        return output_objects
    except Exception as e:
        logging.exception("Notebook execution failed")
        return [{"type": "error", "value": f"Execution error: {str(e)}"}]
    finally:
        # Cleanup
        try:
            if os.path.exists(input_path):
                os.remove(input_path)
            if os.path.exists(output_path):
                os.remove(output_path)
        except Exception as e:
            logging.warning(f"Cleanup error: {e}")
