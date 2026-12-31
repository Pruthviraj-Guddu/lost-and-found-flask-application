from datetime import datetime
from functools import wraps
from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import inspect
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config['SECRET_KEY'] = 'skasc-lost-and-found-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///lostfound.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)


# --- Database Models ---
class User(db.Model):
  id = db.Column(db.Integer, primary_key=True)
  username = db.Column(db.String(80), unique=True, nullable=False)
  password_hash = db.Column(db.String(200), nullable=False)
  role = db.Column(db.String(20), default='student')


class Item(db.Model):
  id = db.Column(db.Integer, primary_key=True)
  title = db.Column(db.String(120), nullable=False)
  status = db.Column(db.String(20), nullable=False)  # 'lost' or 'found'
  description = db.Column(db.Text, nullable=False)
  location = db.Column(db.String(120), nullable=False)
  contact = db.Column(db.String(120), nullable=False)
  is_obtained = db.Column(db.Boolean, default=False)
  date_posted = db.Column(db.DateTime, default=datetime.utcnow)
  user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
  author = db.relationship('User', backref='items')


# --- Login Decorator ---
def login_required(f):

  @wraps(f)
  def decorated_function(*args, **kwargs):
    if 'user_id' not in session:
      flash('Please log in to continue.', 'warning')
      return redirect(url_for('login'))
    return f(*args, **kwargs)

  return decorated_function


# --- Routes ---
@app.route('/')
def home():
  status_filter = request.args.get('status')
  query = Item.query
  if status_filter in ('lost', 'found'):
    query = query.filter_by(status=status_filter)

  # Show active (unobtained) items first, then obtained items, ordered by newest
  items = query.order_by(
      Item.is_obtained.asc(), Item.date_posted.desc()
  ).all()
  return render_template('home.html', items=items, current_status=status_filter)


@app.route('/signup', methods=['GET', 'POST'])
def signup():
  if request.method == 'POST':
    username = request.form['username'].strip()
    password = request.form['password']

    if User.query.filter_by(username=username).first():
      flash('Username already taken. Choose another.', 'error')
      return redirect(url_for('signup'))

    new_user = User(
        username=username, password_hash=generate_password_hash(password)
    )
    db.session.add(new_user)
    db.session.commit()
    flash('Account created! Please log in.', 'success')
    return redirect(url_for('login'))

  return render_template('signup.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
  if request.method == 'POST':
    username = request.form['username'].strip()
    password = request.form['password']
    user = User.query.filter_by(username=username).first()

    if user and check_password_hash(user.password_hash, password):
      session['user_id'] = user.id
      session['user_name'] = user.username
      session['role'] = user.role
      flash(f'Welcome back, {user.username}!', 'success')
      return redirect(url_for('home'))
    else:
      flash('Invalid username or password.', 'error')

  return render_template('login.html')


@app.route('/logout')
def logout():
  session.clear()
  flash('Logged out successfully.', 'info')
  return redirect(url_for('home'))


@app.route('/lost-item', methods=['GET', 'POST'])
@login_required
def lost_item():
  if request.method == 'POST':
    item = Item(
        title=request.form['title'],
        status='lost',
        description=request.form['description'],
        location=request.form['location'],
        contact=request.form['contact'],
        user_id=session['user_id'],
    )
    db.session.add(item)
    db.session.commit()
    flash('Lost item reported successfully!', 'success')
    return redirect(url_for('home', status='lost'))

  return render_template('item_form.html', mode='lost')


@app.route('/found-item', methods=['GET', 'POST'])
@login_required
def found_item():
  if request.method == 'POST':
    item = Item(
        title=request.form['title'],
        status='found',
        description=request.form['description'],
        location=request.form['location'],
        contact=request.form['contact'],
        user_id=session['user_id'],
    )
    db.session.add(item)
    db.session.commit()
    flash('Found item reported successfully!', 'success')
    return redirect(url_for('home', status='found'))

  return render_template('item_form.html', mode='found')


@app.route('/mark-obtained/<int:item_id>', methods=['POST'])
@login_required
def mark_obtained(item_id):
  item = Item.query.get_or_404(item_id)

  if item.user_id != session['user_id']:
    flash('You can only update items that you reported.', 'error')
    return redirect(url_for('home'))

  item.is_obtained = True
  db.session.commit()
  flash(f'"{item.title}" has been marked as obtained!', 'success')
  return redirect(request.referrer or url_for('home'))


if __name__ == '__main__':
  with app.app_context():
    inspector = inspect(db.engine)
    if inspector.has_table('item'):
      columns = [col['name'] for col in inspector.get_columns('item')]
      if 'status' not in columns or 'is_obtained' not in columns:
        db.drop_all()
    db.create_all()
  app.run(debug=True)
