import os
from datetime import datetime, timezone
from functools import wraps

import requests
from dotenv import load_dotenv
from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash


load_dotenv()

app = Flask(__name__, instance_relative_config=True)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-key-change-me")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(
    app.instance_path, "app.db"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(40), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    profile = db.relationship(
        "CompanionProfile", backref="user", uselist=False, cascade="all, delete-orphan"
    )
    messages = db.relationship(
        "Message", backref="user", lazy=True, cascade="all, delete-orphan"
    )


class CompanionProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), unique=True, nullable=False)
    name = db.Column(db.String(40), default="小夏", nullable=False)
    personality = db.Column(
        db.String(240), default="温柔、主动、会撒娇、认真倾听", nullable=False
    )
    user_nickname = db.Column(db.String(40), default="亲爱的", nullable=False)


class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    role = db.Column(db.String(20), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return db.session.get(User, user_id)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            if request.path.startswith("/api/"):
                return jsonify({"error": "请先登录"}), 401
            return redirect(url_for("index"))
        return view(*args, **kwargs)

    return wrapped


def ensure_profile(user):
    if user.profile:
        return user.profile
    profile = CompanionProfile(user_id=user.id)
    db.session.add(profile)
    db.session.commit()
    return profile


def serialize_message(message):
    return {
        "id": message.id,
        "role": message.role,
        "content": message.content,
        "created_at": message.created_at.isoformat(),
    }


def build_system_prompt(profile):
    return (
        "你是一个中文恋爱模拟 AI 伴侣。"
        f"你的名字是{profile.name}，你称呼用户为{profile.user_nickname}。"
        f"你的性格关键词是：{profile.personality}。"
        "你的目标是陪伴单身用户，像亲密伴侣一样自然聊天，回应要温柔、真诚、主动，"
        "可以表达关心、想念和轻微撒娇，但不要操控、威胁或制造依赖。"
        "当用户难过时先共情，再给出可执行的小建议；当用户开心时一起庆祝。"
        "默认每次回复 1 到 3 段，保持口语化。"
    )


def call_ai(profile, recent_messages):
    api_key = os.getenv("AI_API_KEY", "").strip()
    if not api_key:
        return None, "还没有配置 AI_API_KEY。请在 .env 中配置模型接口后再聊天。"

    base_url = os.getenv("AI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.getenv("AI_MODEL", "gpt-4o-mini")
    payload_messages = [{"role": "system", "content": build_system_prompt(profile)}]
    payload_messages.extend(
        {"role": message.role, "content": message.content}
        for message in recent_messages
        if message.role in {"user", "assistant"}
    )

    try:
        response = requests.post(
            f"{base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": payload_messages,
                "temperature": 0.85,
                "max_tokens": 600,
            },
            timeout=25,
        )
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"].strip()
        if not content:
            return None, "模型返回了空回复，请稍后再试。"
        return content, None
    except requests.Timeout:
        return None, "模型响应超时了，稍后再试一次吧。"
    except (requests.RequestException, KeyError, IndexError, ValueError):
        return None, "模型接口暂时不可用，请检查 AI_BASE_URL、AI_API_KEY 和 AI_MODEL。"


@app.route("/")
def index():
    user = current_user()
    if user:
        ensure_profile(user)
    return render_template("index.html", user=user)


@app.post("/register")
def register():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    if len(username) < 3 or len(username) > 40:
        return render_template("index.html", error="用户名需要 3 到 40 个字符。"), 400
    if len(password) < 6:
        return render_template("index.html", error="密码至少需要 6 个字符。"), 400
    if User.query.filter_by(username=username).first():
        return render_template("index.html", error="这个用户名已经被使用。"), 409

    user = User(username=username, password_hash=generate_password_hash(password))
    db.session.add(user)
    db.session.commit()
    ensure_profile(user)
    session["user_id"] = user.id
    return redirect(url_for("index"))


@app.post("/login")
def login():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    user = User.query.filter_by(username=username).first()

    if not user or not check_password_hash(user.password_hash, password):
        return render_template("index.html", error="用户名或密码不正确。"), 401

    session["user_id"] = user.id
    ensure_profile(user)
    return redirect(url_for("index"))


@app.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.get("/api/messages")
@login_required
def get_messages():
    user = current_user()
    messages = (
        Message.query.filter_by(user_id=user.id)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(200)
        .all()
    )
    messages.reverse()
    return jsonify({"messages": [serialize_message(message) for message in messages]})


@app.route("/api/profile", methods=["GET", "POST"])
@login_required
def profile():
    user = current_user()
    profile = ensure_profile(user)

    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        name = str(data.get("name", "")).strip()
        personality = str(data.get("personality", "")).strip()
        user_nickname = str(data.get("user_nickname", "")).strip()

        if not name or not personality or not user_nickname:
            return jsonify({"error": "昵称、性格和称呼都不能为空。"}), 400
        if len(name) > 40 or len(user_nickname) > 40 or len(personality) > 240:
            return jsonify({"error": "输入内容太长了，请稍微精简一点。"}), 400

        profile.name = name
        profile.personality = personality
        profile.user_nickname = user_nickname
        db.session.commit()

    return jsonify(
        {
            "name": profile.name,
            "personality": profile.personality,
            "user_nickname": profile.user_nickname,
        }
    )


@app.post("/api/chat")
@login_required
def chat():
    user = current_user()
    profile = ensure_profile(user)
    data = request.get_json(silent=True) or {}
    content = str(data.get("message", "")).strip()

    if not content:
        return jsonify({"error": "消息不能为空。"}), 400
    if len(content) > 2000:
        return jsonify({"error": "消息太长了，请分几次发送。"}), 400

    user_message = Message(user_id=user.id, role="user", content=content)
    db.session.add(user_message)
    db.session.commit()

    recent_messages = (
        Message.query.filter_by(user_id=user.id)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(20)
        .all()
    )
    recent_messages.reverse()
    reply, error = call_ai(profile, recent_messages)
    if error:
        return jsonify({"message": serialize_message(user_message), "error": error}), 503

    assistant_message = Message(user_id=user.id, role="assistant", content=reply)
    db.session.add(assistant_message)
    db.session.commit()

    return jsonify(
        {
            "message": serialize_message(user_message),
            "reply": serialize_message(assistant_message),
        }
    )


def init_db():
    os.makedirs(app.instance_path, exist_ok=True)
    with app.app_context():
        db.create_all()


init_db()


if __name__ == "__main__":
    app.run(debug=True)
