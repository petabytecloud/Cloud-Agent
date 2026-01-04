# Lumaris API

The Lumaris API powers a decentralized VM marketplace with secure authentication, ZK-proof support, and WireGuard configuration generation.

---

## Table of Contents

- [Overview](#-overview)
- [Features](#-features)
- [Tech Stack](#-tech-stack)
- [Getting Started](#-getting-started)
- [Installation](#-installation)
- [API Endpoints](#-api-endpoints)
- [Environment Variables](#-environment-variables)
- [Contributing](#-contributing)
- [License](#-license)

---

## Overview

Lumaris is a P2P infrastructure platform where:

- **Sellers** register hardware specs (CPU/RAM) for rent
- **Buyers** request VMs and optionally receive VPN configs
- Everything is authenticated via **JWT** and optionally **encrypted API keys**
- Includes proof submission (ZKPs) and CSRF protection

---

## Features

- FastAPI-powered backend
- JWT auth + CSRF protection
- Encrypted API key generation with expiration
- SQLite for dev, PostgreSQL for production
- Swagger UI support at `/docs`
- Optional Redis caching
- Ready for SEV/SGX proof extensions

---

## 🛠 Tech Stack

- Python 3.12+
- FastAPI
- SQLAlchemy
- Alembic
- SQLite / PostgreSQL
- Cryptography / Fernet
- Redis (optional)

---

## Getting Started

```bash
git clone https://github.com/bdr-pro/lumaris_api.git
cd lumaris_api/api
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
````

---

## Installation

Make sure you have:

- Python 3.12+
- `uvicorn`, `alembic`, and required packages installed

Then set up the environment:

```bash
cp .env.example .env
# Edit .env and add your SERVER_PRIVATE_KEY and DATABASE_URL
```

---

## Usage

Run the server:

```bash
uvicorn main:app --reload
```

Swagger UI available at [http://localhost:8000/docs](http://localhost:8000/docs)

---

## API Endpoints

| Method | Endpoint           | Description                      |
| ------ | ------------------ | -------------------------------- |
| POST   | `/register_user`   | Create a new user                |
| POST   | `/login`           | Login & get JWT + CSRF token     |
| POST   | `/register_specs`  | Register hardware (seller only)  |
| POST   | `/request_vm`      | Request VM (buyer only)          |
| GET    | `/vpn_config/{id}` | WireGuard config (if VPN needed) |
| POST   | `/create_api_key`  | Generate encrypted API key       |
| GET    | `/verify_api_key`  | Validate API key via X-API-KEY   |

---

## Environment Variables

Create a `.env` file with the following:

```dotenv
DATABASE_URL=sqlite:///./test.db
SERVER_PRIVATE_KEY=your_base64_fernet_key
SECRET_KEY=your_jwt_secret_key
```

To generate a Fernet key:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

---

## Contributing

Pull requests and issues are welcome!

```bash
# Format code
black .
# Run tests
pytest
```

---

## License

This project is licensed under the [MIT License](LICENSE).
