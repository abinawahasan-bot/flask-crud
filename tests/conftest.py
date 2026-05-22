import pytest
import sys
import os
import sqlite3
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import app as app_module

@pytest.fixture(autouse=True)
def test_db():
    db_fd, db_path = tempfile.mkstemp(suffix='.db')
    old_db = app_module.DB_PATH
    app_module.DB_PATH = db_path

    conn = sqlite3.connect(db_path)
    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price REAL NOT NULL,
            stock INTEGER NOT NULL DEFAULT 0,
            image TEXT,
            category_id INTEGER,
            user_id INTEGER,
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (category_id) REFERENCES categories(id),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')
    conn.close()

    yield

        app_module.DB_PATH = old_db
        os.close(db_fd)
        try:
            os.unlink(db_path)
        except PermissionError:
            pass

@pytest.fixture
def app():
    app_module.app.config.update({'TESTING': True})
    yield app_module.app

@pytest.fixture
def client(app):
    return app.test_client()

@pytest.fixture
def auth(client):
    client.post('/register', data={
        'username': 'seller', 'password': 'pass123'
    })
    client.post('/login', data={
        'username': 'seller', 'password': 'pass123'
    })
    return client
