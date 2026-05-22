def test_login_page(client):
    rv = client.get('/login')
    assert rv.status_code == 200
    assert b'Login' in rv.data

def test_register_page(client):
    rv = client.get('/register')
    assert rv.status_code == 200
    assert b'Register' in rv.data

def test_register_and_login(client):
    rv = client.post('/register', data={
        'username': 'testuser', 'password': 'testpass123'
    }, follow_redirects=True)
    assert b'Login' in rv.data

    rv = client.post('/login', data={
        'username': 'testuser', 'password': 'testpass123'
    }, follow_redirects=True)
    assert b'Products' in rv.data or b'Product' in rv.data

def test_index_redirects_to_login(client):
    rv = client.get('/', follow_redirects=False)
    assert rv.status_code == 302

def test_create_product(auth):
    rv = auth.post('/create', data={
        'name': 'Test Product', 'price': '19.99', 'stock': '50'
    }, follow_redirects=True)
    assert rv.status_code == 200
    assert b'Test Product' in rv.data

def test_update_product(auth):
    auth.post('/create', data={
        'name': 'Old Name', 'price': '10', 'stock': '5'
    })
    rv = auth.post('/update/1', data={
        'name': 'Updated Name', 'price': '15.00', 'stock': '10'
    }, follow_redirects=True)
    assert rv.status_code == 200
    assert b'Updated Name' in rv.data
    assert b'Old Name' not in rv.data

def test_delete_product(auth):
    auth.post('/create', data={
        'name': 'Delete Me', 'price': '5', 'stock': '1'
    })
    rv = auth.get('/delete/1', follow_redirects=True)
    assert rv.status_code == 200
    assert b'Delete Me' not in rv.data

def test_api_products(auth):
    rv = auth.get('/api/products')
    assert rv.status_code == 200
    assert rv.is_json

def test_api_create_product(auth):
    rv = auth.post('/api/products', json={
        'name': 'API Product', 'price': 99.99, 'stock': 10
    })
    assert rv.status_code == 201
    assert rv.get_json()['name'] == 'API Product'

def test_category_creation(auth):
    rv = auth.post('/category/create', data={
        'name': 'Electronics'
    }, follow_redirects=True)
    assert rv.status_code == 200
    assert b'Electronics' in rv.data

def test_csv_export(auth):
    auth.post('/create', data={
        'name': 'CSV Product', 'price': '25', 'stock': '100'
    })
    rv = auth.get('/export/csv')
    assert rv.status_code == 200
    assert b'CSV Product' in rv.data
    assert b'text/csv' in rv.content_type.encode() or b'csv' in rv.content_type
