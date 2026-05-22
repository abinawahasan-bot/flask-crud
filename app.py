from flask import Flask, render_template, request, redirect, url_for, Response, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
import sqlite3
import os
import csv
import io
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from api import api_bp

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', os.urandom(24).hex())
DB_PATH = os.path.join(os.path.dirname(__file__), 'products.db')
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
PER_PAGE = 8

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

class User(UserMixin):
    def __init__(self, id, username):
        self.id = id
        self.username = username

@login_manager.user_loader
def load_user(user_id):
    with get_db() as conn:
        user = conn.execute('SELECT * FROM users WHERE id=?', (user_id,)).fetchone()
        if user:
            return User(user['id'], user['username'])
    return None

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with get_db() as conn:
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
        conn.commit()

init_db()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        with get_db() as conn:
            user = conn.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
        if user and check_password_hash(user['password'], password):
            login_user(User(user['id'], user['username']))
            next_page = request.args.get('next')
            return redirect(next_page or url_for('index'))
        flash('Invalid username or password', 'error')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        if not username or not password:
            flash('Please fill all fields', 'error')
        else:
            with get_db() as conn:
                try:
                    conn.execute('INSERT INTO users (username, password) VALUES (?, ?)',
                                 (username, generate_password_hash(password)))
                    conn.commit()
                    flash('Registration successful! Please login.', 'success')
                    return redirect(url_for('login'))
                except sqlite3.IntegrityError:
                    flash('Username already taken', 'error')
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/')
@login_required
def index():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '').strip()
    stock_filter = request.args.get('stock', '')
    price_min = request.args.get('price_min', '', type=str)
    price_max = request.args.get('price_max', '', type=str)
    category_id = request.args.get('category', '', type=str)

    query = ('SELECT p.*, c.name AS category_name FROM products p '
             'LEFT JOIN categories c ON p.category_id = c.id WHERE p.user_id=?')
    params = [current_user.id]

    if search:
        query += ' AND p.name LIKE ?'
        params.append(f'%{search}%')
    if stock_filter == 'in':
        query += ' AND p.stock > 10'
    elif stock_filter == 'low':
        query += ' AND p.stock > 0 AND p.stock <= 10'
    elif stock_filter == 'out':
        query += ' AND p.stock = 0'
    if price_min:
        query += ' AND p.price >= ?'
        params.append(float(price_min))
    if price_max:
        query += ' AND p.price <= ?'
        params.append(float(price_max))
    if category_id and category_id.isdigit():
        query += ' AND p.category_id = ?'
        params.append(int(category_id))

    with get_db() as conn:
        count_query = query.replace(
            'SELECT p.*, c.name AS category_name',
            'SELECT COUNT(*) as total'
        )
        total = conn.execute(count_query, params).fetchone()['total']
        total_pages = max(1, (total + PER_PAGE - 1) // PER_PAGE)
        if page < 1: page = 1
        if page > total_pages: page = total_pages
        offset = (page - 1) * PER_PAGE
        query += ' ORDER BY p.created_at DESC LIMIT ? OFFSET ?'
        products = conn.execute(query, params + [PER_PAGE, offset]).fetchall()
        categories = conn.execute('SELECT * FROM categories ORDER BY name').fetchall()

    return render_template('index.html', products=products, page=page, total_pages=total_pages,
                           search=search, stock_filter=stock_filter, price_min=price_min,
                           price_max=price_max, category_id=category_id, categories=categories)

@app.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    with get_db() as conn:
        categories = conn.execute('SELECT * FROM categories ORDER BY name').fetchall()
    if request.method == 'POST':
        name = request.form['name']
        price = float(request.form['price'])
        stock = int(request.form['stock'])
        cat_id = request.form.get('category_id') or None
        image = None
        if 'image' in request.files:
            file = request.files['image']
            if file and allowed_file(file.filename):
                ext = file.filename.rsplit('.', 1)[1].lower()
                filename = f'{datetime.now().strftime("%Y%m%d%H%M%S")}_{os.urandom(4).hex()}.{ext}'
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                image = filename
        with get_db() as conn:
            conn.execute('INSERT INTO products (name, price, stock, image, category_id, user_id) VALUES (?, ?, ?, ?, ?, ?)',
                         (name, price, stock, image, cat_id, current_user.id))
            conn.commit()
        return redirect(url_for('index'))
    return render_template('create.html', categories=categories)

@app.route('/update/<int:id>', methods=['GET', 'POST'])
@login_required
def update(id):
    with get_db() as conn:
        categories = conn.execute('SELECT * FROM categories ORDER BY name').fetchall()
        if request.method == 'POST':
            name = request.form['name']
            price = float(request.form['price'])
            stock = int(request.form['stock'])
            cat_id = request.form.get('category_id') or None
            image = None
            if 'image' in request.files:
                file = request.files['image']
                if file and allowed_file(file.filename):
                    ext = file.filename.rsplit('.', 1)[1].lower()
                    filename = f'{datetime.now().strftime("%Y%m%d%H%M%S")}_{os.urandom(4).hex()}.{ext}'
                    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                    image = filename
            if image:
                conn.execute('UPDATE products SET name=?, price=?, stock=?, image=?, category_id=? WHERE id=? AND user_id=?',
                             (name, price, stock, image, cat_id, id, current_user.id))
            else:
                conn.execute('UPDATE products SET name=?, price=?, stock=?, category_id=? WHERE id=? AND user_id=?',
                             (name, price, stock, cat_id, id, current_user.id))
            conn.commit()
            return redirect(url_for('index'))
        product = conn.execute('SELECT * FROM products WHERE id=? AND user_id=?', (id, current_user.id)).fetchone()
        if not product:
            return redirect(url_for('index'))
    return render_template('update.html', product=product, categories=categories)

@app.route('/delete/<int:id>')
@login_required
def delete(id):
    with get_db() as conn:
        product = conn.execute('SELECT image FROM products WHERE id=? AND user_id=?', (id, current_user.id)).fetchone()
        if not product:
            return redirect(url_for('index'))
        if product['image']:
            fpath = os.path.join(app.config['UPLOAD_FOLDER'], product['image'])
            if os.path.exists(fpath): os.remove(fpath)
        conn.execute('DELETE FROM products WHERE id=? AND user_id=?', (id, current_user.id))
        conn.commit()
    return redirect(url_for('index'))

@app.route('/category/create', methods=['POST'])
@login_required
def create_category():
    name = request.form['name'].strip()
    if name:
        with get_db() as conn:
            try:
                conn.execute('INSERT INTO categories (name) VALUES (?)', (name,))
                conn.commit()
            except sqlite3.IntegrityError:
                pass
    return redirect(url_for('index'))

@app.route('/category/delete/<int:id>')
@login_required
def delete_category(id):
    with get_db() as conn:
        conn.execute('UPDATE products SET category_id=NULL WHERE category_id=?', (id,))
        conn.execute('DELETE FROM categories WHERE id=?', (id,))
        conn.commit()
    return redirect(url_for('index'))

@app.route('/export/csv')
@login_required
def export_csv():
    search = request.args.get('search', '').strip()
    stock_filter = request.args.get('stock', '')
    category_id = request.args.get('category', '', type=str)
    query = ('SELECT p.*, c.name AS category_name FROM products p '
             'LEFT JOIN categories c ON p.category_id = c.id WHERE p.user_id=?')
    params = [current_user.id]
    if search:
        query += ' AND p.name LIKE ?'
        params.append(f'%{search}%')
    if stock_filter == 'in':
        query += ' AND p.stock > 10'
    elif stock_filter == 'low':
        query += ' AND p.stock > 0 AND p.stock <= 10'
    elif stock_filter == 'out':
        query += ' AND p.stock = 0'
    if category_id and category_id.isdigit():
        query += ' AND p.category_id = ?'
        params.append(int(category_id))
    query += ' ORDER BY p.created_at DESC'
    with get_db() as conn:
        products = conn.execute(query, params).fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['ID', 'Name', 'Price', 'Stock', 'Category', 'Created At'])
    for p in products:
        writer.writerow([p['id'], p['name'], p['price'], p['stock'], p['category_name'] or '', p['created_at']])
    return Response(output.getvalue(), mimetype='text/csv',
                    headers={'Content-Disposition': 'attachment;filename=products.csv'})

app.register_blueprint(api_bp)

if __name__ == '__main__':
    app.run(debug=True)
