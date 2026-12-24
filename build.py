import os
import subprocess
import sys

if os.environ.get('VERCEL_ENV') == 'production':
    if not os.environ.get('DATABASE_URL'):
        sys.exit('DATABASE_URL is missing. Connect a Postgres database to this project first.')
    direct = os.environ.get('DATABASE_URL_UNPOOLED') or os.environ['DATABASE_URL']
    subprocess.run([sys.executable, 'manage.py', 'migrate', '--noinput'], check=True,
                   env={**os.environ, 'DATABASE_URL': direct})
