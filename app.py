import random
import re
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.exc import IntegrityError

app = Flask(__name__)

app.secret_key = "qweit_secret_key"  # セッション

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

#空欄時のランダムネーム
GroupA = ["はやぶさ", "孤高の", "ワールド", "異次元の", "忘却の", "ダーク", "プラチナ", "21世紀", "大御所", "流れる", "真夏の", "天才","病弱", "レッド", "ブルー", "イエロー", "北国の", "南国の","封印されし","強欲な","転生したら","光の","特級","5等分の","異世界","4分割","偉大な"]
GroupB = ["カレー", "太郎", "花子", "天使", "大魔神", "社長", "工場長", "メガネ", "最先端", "パス", "村長", "一般人", "先生", "回避魚", "堕天使", "ステーキ", "大冒険", "野口英世","指揮官","管理人","プロデューサー","ドクター","マスター","ハッカー","戦士","プロキシ","旅人"]

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    username = db.Column(db.String(80), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)
    is_resolved = db.Column(db.Boolean, default=False, nullable=False)
    author = db.relationship('User', backref="questions")

#テーブル作成
with app.app_context():
    db.create_all()

    #管理者ユーザーの作成
    admin_email = "kanri@lagn.jp"
    if not User.query.filter_by(email=admin_email).first():
        admin_user = User(
            email=admin_email,
            password="kanrikanri",
            username="管理者",
            is_admin=True,
        )
        db.session.add(admin_user)
        db.session.commit()

#ホーム画面
@app.route("/")
def home():
    username = session.get("username")
    return render_template("home.html", username=username)

#新規登録画面
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email","").strip()
        password = request.form.get("password")
        username = request.form.get("username","").strip()

        #メールアドレスとパスワードの空白チェック
        if not email or not password:
            return render_template(
                "register.html", 
                error="メールアドレスとパスワードを入力してください。",
                email=email,
                username=username,
            )

        #メールアドレス形式チェック(英数字5文字以上10文字以内)
        if not re.fullmatch(r"[A-Za-z0-9]{5,10}", password):
            return render_template(
                "register.html", 
                error="パスワードは英数字5文字以上10文字以内で入力してください。",
                email=email,
                username=username,
            )
        
        #氏名チェック(空欄の時、ランダムネームを生成)
        if not username:
            username = random.choice(GroupA) + random.choice(GroupB)
        else:
            if not re.fullmatch(r"[A-Za-z0-9]{1,10}", username):
                return render_template(
                    "register.html", 
                    error="氏名は英数字1文字以上10文字以内で入力してください。",
                    email=email,
                    username=username,
                )

        #メールアドレスの重複チェック
        if User.query.filter_by(email=email).first():
            return render_template(
                "register.html", 
                error="このメールアドレスは既に登録されています。",
                email=email,
                username=username,
            )
        
        new_user = User(
            email=email, 
            password=password, 
            username=username
        )
        try:
            db.session.add(new_user)
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            return render_template(
                "register.html",
                error="このメールアドレスは既に登録されています。",
                email=email,
                username=username,
            )

        return render_template("register_complete.html")
    
    return render_template("register.html")

#ログイン画面
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email, password=password).first()

        if user:
            session["user_id"] = user.id
            session["username"] = user.username
            session["is_admin"] = user.is_admin

            if user.is_admin:
                return redirect(url_for("admin_waiting"))

            active_question = Question.query.filter_by(user_id=user.id, is_resolved=False).first()
            if active_question:
                return redirect(url_for("waiting"))

            return redirect(url_for("question"))
        else:
            return render_template("login.html", error = "メールアドレスまたはパスワードが正しくありません。")

    return render_template("login.html")  

#質問登録画面
@app.route("/question", methods=["GET", "POST"])
def question():
    username = session.get("username")
    if not username:
        return redirect(url_for("login"))

    active_question = Question.query.filter_by(
        user_id=session.get("user_id"), 
        is_resolved=False
    ).first()
    
    if request.method == "POST":
        if active_question:
            return render_template(
                "question.html",
                error="既に質問が登録されています。管理者対応後、再度質問の登録が可能です。",
                has_active_question=True
            )

        category = request.form.get("question_category")
        text = request.form.get("question_text")

        if not category or not text:
            return render_template("question.html", error="質問事項と質問内容を入力してください。")
    
    # データベースに質問を保存
        new_question = Question(
            user_id=session.get("user_id"),
            category=category,
            text=text
        )

        db.session.add(new_question)
        db.session.commit()

        return redirect(url_for("waiting"))
    
    return render_template("question.html", has_active_question=bool(active_question))

#質問順番待ち画面(研修生)
@app.route("/waiting")
def waiting():
    username = session.get("username")
    if not username:
        return redirect(url_for("login"))

    active_question = (Question.query.filter_by(is_resolved=False).order_by(Question.id.asc()).limit(10).all())

    #対応完了してたら、質問登録画面へ遷移
    if not active_question:
        return redirect(url_for("question"))

    return render_template("waiting.html", question=active_question,)

#質問順番待ち画面(管理者)
@app.route("/admin/waiting")
def admin_waiting():
    username = session.get("username")
    if not username or not session.get("is_admin"):
        return redirect(url_for("login"))

    active_question = (
        Question.query.filter_by(is_resolved=False)
        .order_by(Question.id.asc())
        .limit(10)
        .all())

    return render_template("admin_waiting.html", question=active_question,)

# Trueで履歴残さず削除、Falseで履歴残して削除
DELETE_MODE = True 

#質問削除処理
@app.route("/admin/delete/<int:question_id>", methods=["POST"])
def delete_question(question_id):
    username = session.get("username")
    if not username or not session.get("is_admin"):
        return redirect(url_for("login"))

    target = Question.query.get_or_404(question_id)

    if DELETE_MODE:
        db.session.delete(target)
    else:
        target.is_resolved = True

    db.session.commit()
    return redirect(url_for("admin_waiting"))

#ログアウト
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))  

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)