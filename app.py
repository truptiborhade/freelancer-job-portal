
import os
from functools import wraps
from flask import (
    Flask, request, redirect, url_for,
    session, flash, render_template_string
)
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-this-secret-key")

def get_db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "freelancer_portal")
    )

def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return func(*args, **kwargs)
    return wrapper

STYLE = """
<style>
body {
    margin: 0;
    font-family: Arial, sans-serif;
    background: #f4f7fb;
    color: #243044;
}
nav {
    background: #172554;
    padding: 18px 8%;
    display: flex;
    justify-content: space-between;
    align-items: center;
}
nav a { color: white; text-decoration: none; margin-left: 18px; }
.container {
    max-width: 1000px;
    margin: 35px auto;
    padding: 20px;
}
.hero {
    background: #dbeafe;
    padding: 35px;
    border-radius: 14px;
}
.card {
    background: white;
    padding: 22px;
    margin: 15px 0;
    border-radius: 12px;
    box-shadow: 0 3px 12px #00000010;
}
input, textarea, select {
    width: 100%;
    padding: 12px;
    margin: 9px 0 16px;
    box-sizing: border-box;
    border: 1px solid #ccd3df;
    border-radius: 7px;
}
button, .btn {
    background: #2563eb;
    color: white;
    padding: 11px 18px;
    border: none;
    border-radius: 7px;
    cursor: pointer;
    text-decoration: none;
}
button:hover, .btn:hover { background: #1d4ed8; }
.small { color: #64748b; }
.success { color: green; }
.error { color: red; }
</style>
"""

def page(content):
    nav = """
    <nav>
      <a href="/"> <b>Freelancer Hub</b> </a>
      <div>
        <a href="/">Home</a>
        {% if session.get('user_id') %}
          <a href="/dashboard">Dashboard</a>
          <a href="/logout">Logout</a>
        {% else %}
          <a href="/login">Login</a>
          <a href="/register">Register</a>
        {% endif %}
      </div>
    </nav>
    """
    return render_template_string(
        STYLE + nav + '<div class="container">' + content + '</div>'
    )

@app.route("/")
def home():
    keyword = request.args.get("q", "")
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT jobs.*, users.name AS client_name
        FROM jobs JOIN users ON jobs.client_id = users.id
        WHERE jobs.title LIKE %s
           OR jobs.category LIKE %s
           OR jobs.description LIKE %s
        ORDER BY jobs.id DESC
    """, (f"%{keyword}%", f"%{keyword}%", f"%{keyword}%"))

    jobs = cur.fetchall()
    cur.close()
    conn.close()

    content = """
    <div class="hero">
      <h1>Find Freelance Jobs</h1>
      <p>Discover opportunities and work with talented people.</p>
      <form method="get">
        <input name="q" placeholder="Search jobs..." value="{{ keyword }}">
        <button>Search Jobs</button>
      </form>
    </div>
    <h2>Latest Jobs</h2>
    {% for job in jobs %}
      <div class="card">
        <h3>{{ job.title }}</h3>
        <p class="small">{{ job.category }} | Posted by {{ job.client_name }}</p>
        <p>{{ job.description }}</p>
        <b>Budget: ₹{{ job.budget }}</b>
        {% if session.get('role') == 'freelancer' %}
        <form method="post" action="/apply/{{ job.id }}">
          <textarea name="proposal" placeholder="Write your proposal" required></textarea>
          <button>Apply Now</button>
        </form>
        {% elif not session.get('user_id') %}
          <p><a href="/login">Login to apply</a></p>
        {% endif %}
      </div>
    {% else %}
      <p>No jobs found.</p>
    {% endfor %}
    """
    return page(render_template_string(content, jobs=jobs, keyword=keyword))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        role = request.form["role"]

        if not name or len(password) < 6 or role not in ["freelancer", "client"]:
            flash("Please enter valid details.")
            return redirect(url_for("register"))

        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute(
                "INSERT INTO users (name,email,password,role) VALUES (%s,%s,%s,%s)",
                (name, email, generate_password_hash(password), role)
            )
            conn.commit()
            flash("Registration successful. Please login.")
            return redirect(url_for("login"))
        except mysql.connector.Error:
            conn.rollback()
            flash("Email already registered or database error.")
        finally:
            cur.close()
            conn.close()

    content = """
    <div class="card">
      <h2>Create Account</h2>
      <form method="post">
        <label>Name</label><input name="name" required>
        <label>Email</label><input type="email" name="email" required>
        <label>Password</label><input type="password" name="password" minlength="6" required>
        <label>Account Type</label>
        <select name="role">
          <option value="freelancer">Freelancer</option>
          <option value="client">Client</option>
        </select>
        <button>Register</button>
      </form>
      <p>Already registered? <a href="/login">Login</a></p>
    </div>
    """
    return page(render_template_string(content))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        conn = get_db()
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cur.fetchone()
        cur.close()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.")

    content = """
    <div class="card">
      <h2>Login</h2>
      <form method="post">
        <label>Email</label><input type="email" name="email" required>
        <label>Password</label><input type="password" name="password" required>
        <button>Login</button>
      </form>
      <p>New user? <a href="/register">Register here</a></p>
    </div>
    """
    return page(render_template_string(content))

@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    if session["role"] == "client":
        cur.execute(
            "SELECT * FROM jobs WHERE client_id=%s ORDER BY id DESC",
            (session["user_id"],)
        )
        jobs = cur.fetchall()
        cur.execute("""
            SELECT applications.*, jobs.title, users.name AS applicant
            FROM applications
            JOIN jobs ON applications.job_id=jobs.id
            JOIN users ON applications.freelancer_id=users.id
            WHERE jobs.client_id=%s
            ORDER BY applications.id DESC
        """, (session["user_id"],))
    else:
        jobs = []
        cur.execute("""
            SELECT applications.*, jobs.title
            FROM applications
            JOIN jobs ON applications.job_id=jobs.id
            WHERE applications.freelancer_id=%s
            ORDER BY applications.id DESC
        """, (session["user_id"],))

    applications = cur.fetchall()
    cur.close()
    conn.close()

    content = """
    <div class="card">
      <h2>Welcome, {{ name }}!</h2>
      <p>Account: {{ role }}</p>
      {% if role == 'client' %}
        <a class="btn" href="/post-job">Post a New Job</a>
        <h3>Your Jobs</h3>
        {% for job in jobs %}
          <p>{{ job.title }} - ₹{{ job.budget }}</p>
        {% else %}<p>No jobs posted yet.</p>{% endfor %}
        <h3>Applications Received</h3>
        {% for item in applications %}
          <p>{{ item.title }} - Applicant: {{ item.applicant }}</p>
        {% else %}<p>No applications received.</p>{% endfor %}
      {% else %}
        <h3>Your Applications</h3>
        {% for item in applications %}
          <p>{{ item.title }} - {{ item.proposal }}</p>
        {% else %}<p>You have not applied for any jobs.</p>{% endfor %}
      {% endif %}
    </div>
    """
    return page(render_template_string(
        content, name=session["name"], role=session["role"],
        jobs=jobs, applications=applications
    ))

@app.route("/post-job", methods=["GET", "POST"])
@login_required
def post_job():
    if session["role"] != "client":
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        title = request.form["title"].strip()
        category = request.form["category"].strip()
        description = request.form["description"].strip()

        try:
            budget = float(request.form["budget"])
            if budget <= 0:
                raise ValueError()
        except ValueError:
            flash("Enter a valid budget.")
            return redirect(url_for("post_job"))

        conn = get_db()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO jobs (client_id,title,category,description,budget)
            VALUES (%s,%s,%s,%s,%s)
        """, (session["user_id"], title, category, description, budget))
        conn.commit()
        cur.close()
        conn.close()
        return redirect(url_for("dashboard"))

    content = """
    <div class="card">
      <h2>Post a Job</h2>
      <form method="post">
        <label>Job Title</label><input name="title" required>
        <label>Category</label><input name="category" required>
        <label>Description</label><textarea name="description" required></textarea>
        <label>Budget (INR)</label><input type="number" min="1" step="0.01" name="budget" required>
        <button>Publish Job</button>
      </form>
    </div>
    """
    return page(render_template_string(content))

@app.route("/apply/<int:job_id>", methods=["POST"])
@login_required
def apply(job_id):
    if session["role"] != "freelancer":
        return redirect(url_for("home"))

    proposal = request.form["proposal"].strip()
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO applications (job_id,freelancer_id,proposal)
            VALUES (%s,%s,%s)
        """, (job_id, session["user_id"], proposal))
        conn.commit()
        flash("Application submitted successfully.")
    except mysql.connector.Error:
        conn.rollback()
        flash("You may have already applied, or the job does not exist.")
    finally:
        cur.close()
        conn.close()

    return redirect(url_for("dashboard"))

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

if __name__ == "__main__":
    app.run(debug=True)
