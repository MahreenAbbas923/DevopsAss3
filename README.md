# Student Task Manager

A Flask dashboard for adding, editing, completing, and deleting student tasks. Tasks are stored in PostgreSQL and listed in due-date order.

## Run on EC2

Use Python 3.10 or newer and an existing PostgreSQL database. From the project folder on EC2, run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Set `DATABASE_URL` in `.env` before starting the app.

- **Neon** — Paste the connection string from the Neon dashboard, keeping its connection parameters, including `sslmode=require`.
- **Containerized PostgreSQL** — Use a URL such as `postgresql://USER:PASSWORD@db:5432/DATABASE`. Set the hostname to the database service name when Flask runs on the same container network, or use its published address and port when Flask runs on the host.

Flask creates the `tasks` table at startup. The database user needs permission to create the table on first startup and to read and write task data. Set a long random `SECRET_KEY` so sessions survive restarts, and use the same key for every app worker.

```bash
python -m flask --app app run
```

The development server listens on port 5000 on the EC2 instance. From your laptop, use SSH port forwarding to access it:

```bash
ssh -L 5000:127.0.0.1:5000 USER@EC2_HOST
```

Open [localhost:5000](http://localhost:5000) in your browser. The dashboard uses Bootstrap from jsDelivr, so the browser needs access to that CDN for Bootstrap styles. The dashboard is shared by everyone who can reach it because it has no login.
