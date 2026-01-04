from fastapi import FastAPI, Depends, HTTPException, Response, Query, Header, Security
from fastapi.responses import PlainTextResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from utils import gen_config_record, gen_secure_api_key, verify_api_key_util
from db import (
    get_db, save_specs, get_specs_by_seller, login_user, create_user, change_role_db, isUserRole,
    create_task, get_pending_task, assign_task_to_agent, update_task_result, update_agent_heartbeat,
    User, Task, Agent, SessionLocal
)
from auth import create_access_token, verify_token

app = FastAPI()

# Add CORS middleware for UI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

# ------------------- MODELS -------------------

class SpecModel(BaseModel):
    cpu: int
    ram: int
    duration: int
    provider: str
    zk_proof: Optional[str] = None
    user_id: Optional[str] = None 

class RequestVMModel(BaseModel):
    seller_id: str
    profile: str
    proof: Optional[str] = None
    vpn: bool = False

class TaskSubmitModel(BaseModel):
    task_id: int
    result: str
    status: str = "completed"

class VMDetailsModel(BaseModel):
    task_id: int
    vm_type: str
    vm_id: str
    ip_address: Optional[str] = None
    port: Optional[int] = None
    connection_string: Optional[str] = None
    status: str = "running"


# ------------------- HELPERS -------------------

async def get_current_user(token: str = Depends(oauth2_scheme)):
    try:
        return verify_token(token)
    except:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

# ------------------- ROUTES -------------------

@app.post("/register_specs")
async def register_specs(
    spec: SpecModel,
    user: dict = Depends(get_current_user)
):
    """Register VM specs to PostgreSQL and Redis cache."""
    if not isUserRole(user, "seller"):
        raise HTTPException(status_code=403, detail="Only sellers allowed")
    spec.user_id = user.get("sub")  # Store user ID in spec
    save_specs(spec)
    return {"status": "ok", "msg": "Specs registered"}

@app.post("/request_vm")
async def request_vm(
    req: RequestVMModel,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user)
):
    """Buyers can request a VM and receive VPN info if needed."""
    if isUserRole(user, "seller"):
        raise HTTPException(status_code=403, detail="Only buyers allowed")
    seller_specs = get_specs_by_seller(db, req.seller_id)
    if not seller_specs:
        raise HTTPException(status_code=404, detail="Seller specs not found")
    return {"status": "ok", "msg": "VM requested", "vpn": f"/vpn_config/{req.seller_id}" if req.vpn else None}

@app.get("/vpn_config/{seller_id}", response_class=PlainTextResponse)
async def get_wg_config(seller_id: str, user: dict = Depends(get_current_user)):
    """Serve WireGuard config dynamically for a seller."""
    return gen_config_record(seller_id)

@app.post("/prove")
async def submit_proof(proof: dict, user: dict = Depends(get_current_user)):
    """Submit ZK-proof from sellers."""
    if not isUserRole(user, "seller"):
        raise HTTPException(status_code=403, detail="Only sellers allowed")
    print("📄 Proof received:", proof)
    return {"status": "ok", "msg": "Proof verified (simulated)"}

@app.post("/login")
def login(response: Response, form_data: OAuth2PasswordRequestForm = Depends()):
    """Authenticate and issue JWT + CSRF token."""
    user = login_user(form_data.username, form_data.password)
    if not user:
        raise HTTPException(status_code=400, detail="Invalid credentials")

    token = create_access_token({"sub": user.username})
    
    return {"access_token": token, "token_type": "bearer"}

class UserRegisterModel(BaseModel):
    username: str
    password: str

@app.post("/register_user")
def register_user(data: UserRegisterModel):
    """Register a new user securely."""
    user = create_user(data.username, data.password)
    if not user:
        raise HTTPException(status_code=400, detail="User already exists")
    return {"status": "ok", "msg": "User registered"}


@app.post("/create_api_key")
def create_api_key(
    days: int = Query(7, ge=1, le=90, description="Number of days until the API key expires (1–90)"),
    user: dict = Security(get_current_user)
):
    """
    Create an encrypted API key for the authenticated user with a custom expiration.

    Args:
        days (int): Expiry duration in days, default is 7.
    """
    api_key = gen_secure_api_key(user["sub"], DAYS_TO_EXPIRE=days)
    return {"status": "ok", "api_key": api_key}

@app.get("/verify_api_key")
def verify_api_key(x_api_key: str = Header(..., alias="X-API-KEY")):
    """
    Verify a secure API key from the X-API-KEY header using shared logic.
    """
    try:
        username = verify_api_key_util(x_api_key)
        return {
            "status": "valid",
            "username": username
        }
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))
    
@app.get("/change_role")
def change_role(
    user: dict = Depends(get_current_user)
):
    """
    Change the role of the authenticated user.
    
    Args:
        new_role (str): New role to assign (e.g., 'buyer', 'seller').
    """
    new_role=change_role_db(user["sub"])
    
    return {"status": "ok", "msg": f"Role changed to {new_role}"}

# ------------------- TASK MANAGEMENT ENDPOINTS -------------------

@app.post("/heartbeat")
def heartbeat(
    agent_id: str = Query(..., description="Agent identifier"),
    x_api_key: str = Header(..., alias="X-API-KEY")
):
    """
    Agent heartbeat endpoint. Returns:
    - 200: No task available
    - 202: Notebook task available
    - 426: VM task available
    """
    try:
        # Verify API key
        username = verify_api_key_util(x_api_key)
        
        # Update agent heartbeat
        agent = update_agent_heartbeat(agent_id)
        
        # Check for pending tasks
        task = get_pending_task(agent_id)
        
        if task:
            # Assign task to agent
            assign_task_to_agent(task.id, agent_id)
            
            if task.task_type == "vm":
                return Response(status_code=426, content="VM task available")
            else:
                return Response(status_code=202, content="Task available")
        
        return {"status": "ok", "message": "No tasks available"}
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/send_task")
def send_task(
    agent_id: str = Query(..., description="Agent identifier"),
    x_api_key: str = Header(..., alias="X-API-KEY")
):
    """
    Get the assigned task for an agent.
    Returns task details (notebook code or VM config).
    """
    try:
        # Verify API key
        username = verify_api_key_util(x_api_key)
        
        # Get assigned task for this agent
        db = SessionLocal()
        try:
            task = db.query(Task).filter(Task.agent_id == agent_id, Task.status == "assigned").first()
            if not task:
                raise HTTPException(status_code=404, detail="No task available")
            
            # Mark as running
            task.status = "running"
            db.commit()
        finally:
            db.close()
        
        if task.task_type == "notebook":
            return {
                "task_id": task.id,
                "task_type": "notebook",
                "code": task.code
            }
        elif task.task_type == "vm":
            return {
                "task_id": task.id,
                "task_type": "vm",
                "vm_type": task.vm_type,
                "cpu": task.cpu,
                "ram": task.ram,
                "cuda": task.cuda
            }
        else:
            raise HTTPException(status_code=400, detail="Unknown task type")
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/submit_task_result")
def submit_task_result(
    result: TaskSubmitModel,
    x_api_key: str = Header(..., alias="X-API-KEY")
):
    """
    Submit task execution result.
    """
    try:
        # Verify API key
        username = verify_api_key_util(x_api_key)
        
        # Update task with result
        task = update_task_result(result.task_id, result.result, result.status)
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        
        return {"status": "ok", "message": "Result submitted"}
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/submit_vm_details")
def submit_vm_details(
    vm_details: VMDetailsModel,
    x_api_key: str = Header(..., alias="X-API-KEY")
):
    """
    Submit VM details after VM is launched.
    """
    try:
        # Verify API key
        username = verify_api_key_util(x_api_key)
        
        # Update task with VM details
        db = get_db().__next__()
        task = db.query(Task).filter(Task.id == vm_details.task_id).first()
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        
        vm_info = {
            "vm_type": vm_details.vm_type,
            "vm_id": vm_details.vm_id,
            "ip_address": vm_details.ip_address,
            "port": vm_details.port,
            "connection_string": vm_details.connection_string,
            "status": vm_details.status
        }
        
        import json
        task.result = json.dumps(vm_info)
        task.status = vm_details.status
        db.commit()
        
        return {"status": "ok", "message": "VM details submitted", "vm_info": vm_info}
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/create_task")
def create_task_endpoint(
    task_type: str = Query(..., description="Task type: 'notebook' or 'vm'"),
    code: Optional[str] = None,
    vm_type: Optional[str] = None,
    cpu: Optional[int] = None,
    ram: Optional[int] = None,
    cuda: bool = False,
    user: dict = Depends(get_current_user)
):
    """
    Create a new task (for buyers).
    """
    db = get_db().__next__()
    user_record = db.query(User).filter(User.username == user.get("sub")).first()
    if not user_record:
        raise HTTPException(status_code=404, detail="User not found")
    
    task = create_task(
        task_type=task_type,
        code=code,
        vm_type=vm_type,
        cpu=cpu,
        ram=ram,
        cuda=cuda,
        buyer_id=user_record.id
    )
    
    return {"status": "ok", "task_id": task.id, "message": "Task created"}