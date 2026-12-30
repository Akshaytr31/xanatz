#!/usr/bin/env bash

set -euo pipefail
umask 077

PROJECT_DIR="/var/www/xanatz"
BACKUP_DIR="/home/ubuntu/xanatz_backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

export PATH="/home/ubuntu/.nvm/versions/node/v22.24.0/bin:$PATH"
export GIT_TERMINAL_PROMPT=0

# Prevent simultaneous deployments
exec 9>"$HOME/.xanatz-deploy.lock"
flock -n 9 || {
    echo "Another deployment is running."
    exit 1
}

echo "===== Starting Xanatz deployment ====="

cd "$PROJECT_DIR"

if [ -n "$(git status --porcelain)" ]; then
    echo "Working tree is not clean. Deployment stopped."
    exit 1
fi

echo "===== Pulling latest code ====="
git pull --ff-only origin main

echo "===== Installing backend dependencies ====="
cd "$PROJECT_DIR/backend"

source venv/bin/activate
python -m pip install -r requirements.txt

echo "===== Checking Django ====="
python manage.py check

echo "===== Building frontend ====="
cd "$PROJECT_DIR/frontend"

npm ci

(
    umask 022
    npm run build
)

echo "===== Setting frontend permissions ====="
find dist -type d -exec chmod 755 {} \;
find dist -type f -exec chmod 644 {} \;

echo "===== Checking database migrations ====="
cd "$PROJECT_DIR/backend"

if ! python manage.py migrate --check; then

    echo "===== Backing up database ====="

    mkdir -p "$BACKUP_DIR"
    chmod 700 "$BACKUP_DIR"

    BACKUP_FILE="$BACKUP_DIR/xanatz_$TIMESTAMP.sql.gz"

    sudo -n /usr/bin/mysqldump \
        --single-transaction \
        --no-tablespaces \
        xanatz_db | gzip > "$BACKUP_FILE.tmp"

    gzip -t "$BACKUP_FILE.tmp"
    mv "$BACKUP_FILE.tmp" "$BACKUP_FILE"

    echo "Backup saved: $BACKUP_FILE"

    echo "===== Applying migrations ====="
    python manage.py migrate --noinput

fi

echo "===== Collecting static files ====="
(
    umask 022
    python manage.py collectstatic --noinput
)

echo "===== Restarting Gunicorn ====="
sudo -n /usr/bin/systemctl restart gunicorn

echo "===== Waiting for Gunicorn startup ====="
sleep 5
echo "===== Checking services ====="
/usr/bin/systemctl is-active gunicorn nginx mysql

echo "===== Checking website health ====="
curl --fail --silent --show-error \
    --retry 5 --retry-delay 3 --max-time 20 \
    https://xanatz.com/ -o /dev/null

curl --fail --silent --show-error \
    --retry 5 --retry-delay 3 --max-time 20 \
    https://xanatz.com/api/ -o /dev/null

echo "===== Deployment successful ====="

cd "$PROJECT_DIR"
git log -1 --oneline
