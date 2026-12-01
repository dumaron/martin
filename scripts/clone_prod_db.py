#!/usr/bin/env python3
import subprocess
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
CONTEXT = 'martin'
SERVICE = 'martin'
REMOTE_DB = '/storage/db/db.sqlite3'
REMOTE_BACKUP = '/tmp/db_backup.sqlite3'
LOCAL_DB = PROJECT_DIR / 'db.sqlite3'
LOCAL_DB_BACKUP = PROJECT_DIR / 'db.sqlite3.bk'


def compose(*args):
	subprocess.run(['docker', '--context', CONTEXT, 'compose', *args], cwd=PROJECT_DIR, check=True)


def main():
	compose('exec', '-T', SERVICE, 'sqlite3', REMOTE_DB, f'.backup {REMOTE_BACKUP}')
	if LOCAL_DB.exists():
		LOCAL_DB.replace(LOCAL_DB_BACKUP)
	compose('cp', f'{SERVICE}:{REMOTE_BACKUP}', str(LOCAL_DB))
	compose('exec', '-T', SERVICE, 'rm', REMOTE_BACKUP)


if __name__ == '__main__':
	main()
