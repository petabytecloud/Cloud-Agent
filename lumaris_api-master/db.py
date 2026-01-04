from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Boolean
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from pydantic import BaseModel
from passlib.hash import sha256_crypt
from dotenv import load_dotenv
from datetime import datetime
import os

# Load .env and initialize DB connection
load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

engine = create_engine(DATABASE_URL,
                       connect_args={"check_same_thread": False}
                       if DATABASE_URL.startswith("sqlite") else {},
                       echo=False, future=True)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

# ------------------ Models ------------------

class SellerSpec(Base):
    """Database model for seller's VM specs."""
    __tablename__ = "specs"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True)  # Foreign key to User table
    cpu = Column(Integer)
    ram = Column(Integer)
    duration = Column(Integer)
    provider = Column(String)
    zk_proof = Column(String)

class User(Base):
    """Basic user model for auth."""
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    password = Column(String)  # hashed
    role = Column(String, default="buyer")

class Task(Base):
    """Database model for tasks."""
    __tablename__ = "tasks"
    id = Column(Integer, primary_key=True, index=True)
    task_type = Column(String)  # "notebook" or "vm"
    code = Column(Text)  # For notebook tasks
    vm_type = Column(String)  # For VM tasks: "qemu", "firecracker", etc.
    cpu = Column(Integer)
    ram = Column(Integer)
    cuda = Column(Boolean, default=False)
    status = Column(String, default="pending")  # pending, assigned, running, completed, failed
    agent_id = Column(String, index=True)  # Which agent is handling this
    assigned_at = Column(DateTime)
    completed_at = Column(DateTime)
    result = Column(Text)  # Task execution result
    created_at = Column(DateTime, default=datetime.utcnow)
    buyer_id = Column(Integer)  # Who requested this task

class Agent(Base):
    """Database model for agents."""
    __tablename__ = "agents"
    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(String, unique=True, index=True)
    last_heartbeat = Column(DateTime, default=datetime.utcnow)
    status = Column(String, default="active")  # active, idle, offline
    current_task_id = Column(Integer)  # Currently executing task 

# ------------------ DB Helpers ------------------

def init_db():
    """Create tables if they don't exist."""
    Base.metadata.create_all(bind=engine)

def get_db():
    """Yield DB session for dependency injection."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ------------------ User Functions ------------------

def create_user(username: str, password: str) -> User | None:
    """Register a new user with hashed password."""
    try:
        db = SessionLocal()
        new_user = User(
            username=username,
            password=sha256_crypt.hash(password),
            role="buyer"  # default role
        )
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        return new_user
    except Exception as e:
        print(f"[!] Error creating user: {e}")
        return None

def login_user(username: str, password: str) -> User | None:
    """Authenticate user by verifying password."""
    try:
        db = SessionLocal()
        user = db.query(User).filter(User.username == username).first()
        if user and sha256_crypt.verify(password, user.password):
            return user
        return None
    except Exception as e:
        print(f"[!] Login error: {e}")
        return None

# ------------------ Spec Functions ------------------

def save_specs( spec: BaseModel) -> None:
    """Save seller's spec submission to DB."""
    db = SessionLocal()
    try:
        db_spec = SellerSpec(**spec.model_dump())
        user = db.query(User).filter(User.username == spec.user_id).first()
        if user:
            db_spec.user_id = user.id
        db.add(db_spec)
        db.commit()
    finally:
        db.close()

def get_specs_by_seller( seller_id: str) -> SellerSpec | None:
    """Fetch a seller's spec based on 'provider' field."""
    db = SessionLocal()
    try:
        return db.query(SellerSpec).filter(SellerSpec.provider == seller_id).first()
    finally:
        db.close()

def change_role_db( username : str) -> None:
    """Change user role (e.g., from buyer to seller)."""
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == username).first()
        if user:
            user.role = "buyer" if user.role == "seller" else "seller"
            db.add(user)
            db.commit()
            return user.role
        else:
            raise ValueError("User not found")
    finally:
        db.close()

def isUserRole(user: dict, role: str) -> bool:
    """Check if the user has a specific role."""
    db = SessionLocal()
    try:
        user_record = db.query(User).filter(User.username == user.get("sub")).first()
        if user_record:
            return user_record.role == role
        return False
    finally:
        db.close() 

# ------------------ Task Functions ------------------

def create_task(task_type: str, code: str = None, vm_type: str = None, cpu: int = None, 
                ram: int = None, cuda: bool = False, buyer_id: int = None) -> Task:
    """Create a new task."""
    db = SessionLocal()
    task = Task(
        task_type=task_type,
        code=code,
        vm_type=vm_type,
        cpu=cpu,
        ram=ram,
        cuda=cuda,
        buyer_id=buyer_id,
        status="pending"
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task

def get_pending_task(agent_id: str = None) -> Task | None:
    """Get a pending task, optionally for a specific agent."""
    db = SessionLocal()
    query = db.query(Task).filter(Task.status == "pending")
    if agent_id:
        query = query.filter(Task.agent_id == agent_id)
    return query.first()

def assign_task_to_agent(task_id: int, agent_id: str) -> Task | None:
    """Assign a task to an agent."""
    db = SessionLocal()
    task = db.query(Task).filter(Task.id == task_id).first()
    if task:
        task.status = "assigned"
        task.agent_id = agent_id
        task.assigned_at = datetime.utcnow()
        db.commit()
        db.refresh(task)
    return task

def update_task_result(task_id: int, result: str, status: str = "completed") -> Task | None:
    """Update task with result."""
    db = SessionLocal()
    task = db.query(Task).filter(Task.id == task_id).first()
    if task:
        task.result = result
        task.status = status
        task.completed_at = datetime.utcnow()
        db.commit()
        db.refresh(task)
    return task

# ------------------ Agent Functions ------------------

def update_agent_heartbeat(agent_id: str) -> Agent:
    """Update agent heartbeat timestamp."""
    db = SessionLocal()
    agent = db.query(Agent).filter(Agent.agent_id == agent_id).first()
    if not agent:
        agent = Agent(agent_id=agent_id, last_heartbeat=datetime.utcnow(), status="active")
        db.add(agent)
    else:
        agent.last_heartbeat = datetime.utcnow()
        agent.status = "active"
    db.commit()
    db.refresh(agent)
    return agent

def get_agent_current_task(agent_id: str) -> Task | None:
    """Get the current task for an agent."""
    db = SessionLocal()
    agent = db.query(Agent).filter(Agent.agent_id == agent_id).first()
    if agent and agent.current_task_id:
        return db.query(Task).filter(Task.id == agent.current_task_id).first()
    return None

# Initialize tables
init_db()
