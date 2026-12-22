#!/bin/bash
set -e

echo "=== LMS entrypoint, роль: ${ROLE:-web} ==="

if [ "${ROLE}" = "web" ]; then

  echo "Жду postgres..."
  until python -c "import socket; socket.create_connection(('${DATABASE_HOST:-postgres-shared}', ${DATABASE_PORT:-5432}), timeout=3)" 2>/dev/null; do
    sleep 1
  done
  echo "Postgres доступен"

  python - <<'EOF'
import os

try:
    import psycopg
except ImportError:
    import psycopg2 as psycopg

host = os.environ.get("DATABASE_HOST", "postgres-shared")
port = os.environ.get("DATABASE_PORT", "5432")
superuser = os.environ.get("POSTGRES_USER", "postgres")
password = os.environ["POSTGRES_PASSWORD"]
dbname = os.environ.get("DATABASE_NAME", "lms")
sql_path = os.environ.get("LMS_SQL", "/app/lms.sql")

def connect(target):
    return psycopg.connect(
        dbname=target, user=superuser, password=password, host=host, port=port,
    )

conn = connect("postgres")
conn.autocommit = True
cur = conn.cursor()

# 1. Создаём базу, если её нет
cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (dbname,))
if not cur.fetchone():
    cur.execute(f'CREATE DATABASE "{dbname}"')
    print(f"База {dbname} создана")
else:
    print(f"База {dbname} уже существует")
conn.close()

# 2. Подключаемся К САМОЙ базе и проверяем её пустоту
conn = connect(dbname)
conn.autocommit = True
cur = conn.cursor()

cur.execute(
    "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'"
)
tables = cur.fetchone()[0]

if tables == 0:
    if os.path.isfile(sql_path):
        print(f"База пустая, применяю {sql_path}")
        with open(sql_path) as f:
            sql = "".join(
                line for line in f
                if not line.lstrip().startswith(("\\restrict", "\\unrestrict"))
            )
        cur.execute(sql)
        conn.commit()
        print("Данные залиты")
    else:
        print("SQL-файла нет — схему создадут миграции")
else:
    print(f"В базе уже {tables} таблиц — данные не трогаю")

conn.close()
EOF

  echo "Применяю миграции..."
  python manage.py migrate --noinput
fi

exec "$@"