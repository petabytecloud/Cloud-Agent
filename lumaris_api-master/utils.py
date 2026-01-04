from fastapi import HTTPException, Depends
from fastapi.security import OAuth2PasswordBearer
from auth import verify_token
from dotenv import load_dotenv
import os
import time
from cryptography.fernet import Fernet,InvalidToken

load_dotenv()
# OAuth2PasswordBearer expects a token from the Authorization header
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")



def gen_config_record(user_id: str) -> str:
    """
    Generate a dummy WireGuard VPN config snippet for the given user ID.

    Args:
        user_id (str): Identifier of the user (e.g., seller or buyer ID).

    Returns:
        str: WireGuard config in plaintext format.
    """
    private_key = os.environ["WG_PRIVATE_KEY"]
    public_key = os.environ["WG_PUBLIC_KEY"]
    endpoint = os.environ["WG_ENDPOINT"]
    return (
        f"[Interface]\n"
        f"PrivateKey = {private_key}\n"
        f"Address = 10.0.0.{hash(user_id) % 255}/32\n\n"
        f"[Peer]\n"
        f"PublicKey = {public_key}\n"
        f"Endpoint = {endpoint}:51820\n"
        f"AllowedIPs = 0.0.0.0/0\n"
        f"# Owner: {user_id}"
    )


def gen_secure_api_key(username: str, DAYS_TO_EXPIRE: int) -> str:
    """
    Generate a secure API key for the user, sign it with a secret key, and encrypt it.

    Args:
        username (str): Username of the user.
        DAYS_TO_EXPIRE (int): Validity period in days.

    Returns:
        str: Secure API key (encrypted token).
    """
    secret_key = os.getenv("SERVER_PRIVATE_KEY")  
    if not secret_key:
        raise ValueError("SERVER_PRIVATE_KEY environment variable is not set")

    try:
        fernet = Fernet(secret_key.encode())
    except Exception as e:
        raise ValueError(f"Failed to initialize Fernet: {e}")

    expiry_time = int(time.time()) + 60 * 60 * 24 * DAYS_TO_EXPIRE
    expiry_bytes = str(expiry_time).encode()

    payload = (
        username.encode() + b"\n" +
        expiry_bytes + b"\n" +
        os.urandom(16) + b"\n" +
        os.urandom(16)
    )

    api_key = fernet.encrypt(payload).decode()
    return api_key

def verify_api_key_util(api_key: str) -> str:
    """
    Decrypt and verify an encrypted API key.

    Returns:
        str: Username if valid.
    """
    secret_key = os.getenv("SERVER_PRIVATE_KEY")
    if not secret_key:
        raise ValueError("SERVER_PRIVATE_KEY environment variable is not set")

    try:
        fernet = Fernet(secret_key.encode())
        decrypted = fernet.decrypt(api_key.encode())
        parts = decrypted.split(b"\n")  # keep in bytes

        if len(parts) < 2:
            raise ValueError("Malformed token")

        username = parts[0].decode()
        expiry_time = int(parts[1].decode())
        current_time = int(time.time())

        if current_time > expiry_time:
            raise ValueError("Token expired")

        return username

    except InvalidToken:
        raise ValueError("Invalid or tampered token")
    except Exception as e:
        raise ValueError(f"Token verification failed: {e}")