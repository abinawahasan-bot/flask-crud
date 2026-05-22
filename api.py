from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
import sqlite3
import os

api_bp = Blueprint('api', __name__, url_prefix='/api')
DB_PATH = os.path.join(os.path.dirname(__file__), 'products.db')

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

@api_bp.route('/products', methods=['GET'])
@login_required
def get_products():
    with get_db() as conn:
        products = conn.execute(
            'SELECT p.*, c.name AS category_name FROM products p '
            'LEFT JOIN categories c ON p.category_id = c.id '
            'WHERE p.user_id=? ORDER BY p.created_at DESC',
            (current_user.id,)
        ).fetchall()
    return jsonify([dict(p) for p in products])

@api_bp.route('/products/<int:id>', methods=['GET'])
@login_required
def get_product(id):
    with get_db() as conn:
        product = conn.execute(
            'SELECT p.*, c.name AS category_name FROM products p '
            'LEFT JOIN categories c ON p.category_id = c.id '
            'WHERE p.id=? AND p.user_id=?', (id, current_user.id)
        ).fetchone()
    if not product:
        return jsonify({'error': 'Product not found'}), 404
    return jsonify(dict(product))

@api_bp.route('/products', methods=['POST'])
@login_required
def create_product():
    data = request.get_json()
    if not data or not data.get('name'):
        return jsonify({'error': 'Name is required'}), 400
    name = data['name']
    price = float(data.get('price', 0))
    stock = int(data.get('stock', 0))
    category_id = data.get('category_id')
    with get_db() as conn:
        cur = conn.execute(
            'INSERT INTO products (name, price, stock, category_id, user_id) VALUES (?, ?, ?, ?, ?)',
            (name, price, stock, category_id, current_user.id)
        )
        conn.commit()
        product = conn.execute(
            'SELECT p.*, c.name AS category_name FROM products p '
            'LEFT JOIN categories c ON p.category_id = c.id WHERE p.id=?',
            (cur.lastrowid,)
        ).fetchone()
    return jsonify(dict(product)), 201

@api_bp.route('/products/<int:id>', methods=['PUT'])
@login_required
def update_product(id):
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    with get_db() as conn:
        existing = conn.execute(
            'SELECT * FROM products WHERE id=? AND user_id=?', (id, current_user.id)
        ).fetchone()
        if not existing:
            return jsonify({'error': 'Product not found'}), 404
        name = data.get('name', existing['name'])
        price = float(data.get('price', existing['price']))
        stock = int(data.get('stock', existing['stock']))
        category_id = data.get('category_id', existing['category_id'])
        conn.execute(
            'UPDATE products SET name=?, price=?, stock=?, category_id=? WHERE id=?',
            (name, price, stock, category_id, id)
        )
        conn.commit()
        product = conn.execute(
            'SELECT p.*, c.name AS category_name FROM products p '
            'LEFT JOIN categories c ON p.category_id = c.id WHERE p.id=?',
            (id,)
        ).fetchone()
    return jsonify(dict(product))

@api_bp.route('/products/<int:id>', methods=['DELETE'])
@login_required
def delete_product(id):
    with get_db() as conn:
        product = conn.execute(
            'SELECT * FROM products WHERE id=? AND user_id=?', (id, current_user.id)
        ).fetchone()
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        conn.execute('DELETE FROM products WHERE id=?', (id,))
        conn.commit()
    return jsonify({'message': 'Product deleted'})

@api_bp.route('/categories', methods=['GET'])
@login_required
def get_categories():
    with get_db() as conn:
        categories = conn.execute('SELECT * FROM categories ORDER BY name').fetchall()
    return jsonify([dict(c) for c in categories])
