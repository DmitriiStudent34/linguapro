"""
Сайт Бюро переводов «ЛингваПро»
Flask + SQLite, деплой на Render.com

"""

import os
from datetime import datetime
from functools import wraps

from flask import (
    Flask, abort, flash, redirect,
    render_template, request, session, url_for,
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-in-prod")

basedir = os.path.abspath(os.path.dirname(__file__))
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL",
    "sqlite:///" + os.path.join(basedir, "instance", "bureau.db"),
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


# ── Модели ───────────────────────────────────────────────────────────────────

class User(db.Model):
    """Пользователь сайта. Роли: admin, editor, visitor."""
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(128), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(16), nullable=False, default="visitor")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Service(db.Model):
    """Услуга бюро переводов."""
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(128), nullable=False)
    description = db.Column(db.Text, nullable=False)
    price_per_page = db.Column(db.Float, nullable=False, default=0.0)
    category = db.Column(db.String(64), nullable=False)


class Article(db.Model):
    """Статья в разделе Новости/Блог."""
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(256), nullable=False)
    body = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(64), nullable=False, default="Новости")
    published = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    author_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    author = db.relationship("User", backref="articles")


class Message(db.Model):
    """Сообщение из формы обратной связи."""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    email = db.Column(db.String(128), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_read = db.Column(db.Boolean, default=False)


# ── Декораторы ───────────────────────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Необходимо войти в систему.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get("role") not in ("admin", "editor"):
            abort(403)
        return f(*args, **kwargs)
    return decorated


# ── Контекстный процессор ────────────────────────────────────────────────────

@app.context_processor
def inject_globals():
    """Передаёт текущий год и данные сессии во все шаблоны."""
    return {
        "current_year": datetime.utcnow().year,
        "logged_user": session.get("username"),
        "user_role": session.get("role"),
    }


# ── Публичные маршруты ───────────────────────────────────────────────────────

@app.route("/")
def index():
    news = Article.query.filter_by(published=True).order_by(
        Article.created_at.desc()
    ).limit(3).all()
    services = Service.query.limit(4).all()
    return render_template("index.html", news=news, services=services)


@app.route("/services")
def services():
    category = request.args.get("category", "")
    if category:
        items = Service.query.filter_by(category=category).all()
    else:
        items = Service.query.all()
    categories = [c[0] for c in db.session.query(Service.category).distinct().all()]
    return render_template(
        "services.html", services=items,
        categories=categories, active_cat=category,
    )


@app.route("/news")
def news():
    category = request.args.get("category", "")
    q = Article.query.filter_by(published=True)
    if category:
        q = q.filter_by(category=category)
    articles = q.order_by(Article.created_at.desc()).all()
    categories = [c[0] for c in db.session.query(Article.category).distinct().all()]
    return render_template(
        "news.html", articles=articles,
        categories=categories, active_cat=category,
    )


@app.route("/news/<int:article_id>")
def article_detail(article_id):
    article = Article.query.get_or_404(article_id)
    if not article.published and session.get("role") not in ("admin", "editor"):
        abort(404)
    return render_template("article_detail.html", article=article)


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/contacts", methods=["GET", "POST"])
def contacts():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        body = request.form.get("body", "").strip()
        if not name or not email or not body:
            flash("Заполните все поля формы.", "danger")
        else:
            msg = Message(name=name, email=email, body=body)
            db.session.add(msg)
            db.session.commit()
            flash("Сообщение отправлено! Мы свяжемся с вами в ближайшее время.", "success")
            return redirect(url_for("contacts"))
    return render_template("contacts.html")


@app.route("/search")
def search():
    query = request.args.get("q", "").strip()
    results_articles = []
    results_services = []
    if query:
        like = f"%{query}%"
        results_articles = Article.query.filter(
            Article.published.is_(True),
            (Article.title.ilike(like) | Article.body.ilike(like)),
        ).all()
        results_services = Service.query.filter(
            Service.title.ilike(like) | Service.description.ilike(like)
        ).all()
    return render_template(
        "search.html",
        query=query,
        results_articles=results_articles,
        results_services=results_services,
    )


@app.route("/sitemap")
def sitemap():
    return render_template("sitemap.html")


# ── Аутентификация ───────────────────────────────────────────────────────────

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            session["user_id"] = user.id
            session["username"] = user.username
            session["role"] = user.role
            flash(f"Добро пожаловать, {user.username}!", "success")
            return redirect(url_for("index"))
        flash("Неверный логин или пароль.", "danger")
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        if not username or not email or not password:
            flash("Заполните все поля.", "danger")
        elif password != confirm:
            flash("Пароли не совпадают.", "danger")
        elif User.query.filter_by(username=username).first():
            flash("Имя пользователя уже занято.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("E-mail уже используется.", "danger")
        else:
            user = User(username=username, email=email, role="visitor")
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash("Регистрация прошла успешно. Войдите в систему.", "success")
            return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Вы вышли из системы.", "info")
    return redirect(url_for("index"))


# ── Административная панель ──────────────────────────────────────────────────

@app.route("/admin")
@login_required
@admin_required
def admin_panel():
    users = User.query.order_by(User.created_at.desc()).all()
    messages = Message.query.filter_by(is_read=False).order_by(
        Message.created_at.desc()
    ).all()
    articles_count = Article.query.count()
    services_count = Service.query.count()
    return render_template(
        "admin/panel.html",
        users=users, messages=messages,
        articles_count=articles_count, services_count=services_count,
    )


@app.route("/admin/articles")
@login_required
@admin_required
def admin_articles():
    articles = Article.query.order_by(Article.created_at.desc()).all()
    return render_template("admin/articles.html", articles=articles)


@app.route("/admin/articles/new", methods=["GET", "POST"])
@login_required
@admin_required
def admin_article_new():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        category = request.form.get("category", "Новости").strip()
        published = bool(request.form.get("published"))
        if not title or not body:
            flash("Заголовок и текст обязательны.", "danger")
        else:
            art = Article(
                title=title, body=body, category=category,
                published=published, author_id=session["user_id"],
            )
            db.session.add(art)
            db.session.commit()
            flash("Статья добавлена.", "success")
            return redirect(url_for("admin_articles"))
    return render_template("admin/article_form.html", article=None)


@app.route("/admin/articles/<int:article_id>/edit", methods=["GET", "POST"])
@login_required
@admin_required
def admin_article_edit(article_id):
    article = Article.query.get_or_404(article_id)
    if request.method == "POST":
        article.title = request.form.get("title", "").strip()
        article.body = request.form.get("body", "").strip()
        article.category = request.form.get("category", "Новости").strip()
        article.published = bool(request.form.get("published"))
        db.session.commit()
        flash("Статья обновлена.", "success")
        return redirect(url_for("admin_articles"))
    return render_template("admin/article_form.html", article=article)


@app.route("/admin/articles/<int:article_id>/delete", methods=["POST"])
@login_required
@admin_required
def admin_article_delete(article_id):
    article = Article.query.get_or_404(article_id)
    db.session.delete(article)
    db.session.commit()
    flash("Статья удалена.", "info")
    return redirect(url_for("admin_articles"))


@app.route("/admin/services")
@login_required
@admin_required
def admin_services():
    services = Service.query.order_by(Service.category).all()
    return render_template("admin/services.html", services=services)


@app.route("/admin/services/new", methods=["GET", "POST"])
@login_required
@admin_required
def admin_service_new():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        price = float(request.form.get("price_per_page", 0) or 0)
        category = request.form.get("category", "").strip()
        if not title or not description or not category:
            flash("Заполните все поля.", "danger")
        else:
            svc = Service(
                title=title, description=description,
                price_per_page=price, category=category,
            )
            db.session.add(svc)
            db.session.commit()
            flash("Услуга добавлена.", "success")
            return redirect(url_for("admin_services"))
    return render_template("admin/service_form.html", service=None)


@app.route("/admin/services/<int:svc_id>/edit", methods=["GET", "POST"])
@login_required
@admin_required
def admin_service_edit(svc_id):
    svc = Service.query.get_or_404(svc_id)
    if request.method == "POST":
        svc.title = request.form.get("title", "").strip()
        svc.description = request.form.get("description", "").strip()
        svc.price_per_page = float(request.form.get("price_per_page", 0) or 0)
        svc.category = request.form.get("category", "").strip()
        db.session.commit()
        flash("Услуга обновлена.", "success")
        return redirect(url_for("admin_services"))
    return render_template("admin/service_form.html", service=svc)


@app.route("/admin/services/<int:svc_id>/delete", methods=["POST"])
@login_required
@admin_required
def admin_service_delete(svc_id):
    svc = Service.query.get_or_404(svc_id)
    db.session.delete(svc)
    db.session.commit()
    flash("Услуга удалена.", "info")
    return redirect(url_for("admin_services"))


@app.route("/admin/messages/<int:msg_id>/read", methods=["POST"])
@login_required
@admin_required
def admin_message_read(msg_id):
    msg = Message.query.get_or_404(msg_id)
    msg.is_read = True
    db.session.commit()
    return redirect(url_for("admin_panel"))


@app.route("/admin/users/<int:user_id>/role", methods=["POST"])
@login_required
def admin_change_role(user_id):
    if session.get("role") != "admin":
        abort(403)
    user = User.query.get_or_404(user_id)
    new_role = request.form.get("role", "visitor")
    if new_role in ("admin", "editor", "visitor"):
        user.role = new_role
        db.session.commit()
        flash(f"Роль пользователя {user.username} изменена на {new_role}.", "success")
    return redirect(url_for("admin_panel"))


# ── Обработчики ошибок ───────────────────────────────────────────────────────

@app.errorhandler(404)
def page_not_found(e):
    return render_template("404.html"), 404


@app.errorhandler(403)
def forbidden(e):
    return render_template("403.html"), 403


# ── Инициализация БД и тестовых данных ──────────────────────────────────────

def seed_data():
    """Заполняет БД демонстрационными данными при первом запуске.

    Все даты публикаций находятся в диапазоне 01.05.2026 – 07.06.2026,
    соответствующем периоду прохождения производственной практики.
    """
    if User.query.first():
        return

    # Создание пользователей с разными ролями
    admin = User(username="admin", email="admin@linguapro.ru", role="admin")
    admin.set_password("Admin2026!")
    admin.created_at = datetime(2026, 5, 1, 9, 0)

    editor = User(username="editor", email="editor@linguapro.ru", role="editor")
    editor.set_password("Editor2026!")
    editor.created_at = datetime(2026, 5, 2, 10, 0)

    visitor = User(username="client1", email="client1@mail.ru", role="visitor")
    visitor.set_password("Client2026!")
    visitor.created_at = datetime(2026, 5, 3, 11, 0)

    db.session.add_all([admin, editor, visitor])
    db.session.flush()

    # Услуги бюро переводов
    services_data = [
        ("Письменный перевод",
         "Профессиональный письменный перевод документов любой сложности "
         "с нотариальным заверением подписи переводчика.",
         650.0, "Письменный"),
        ("Устный последовательный перевод",
         "Перевод деловых переговоров, совещаний и встреч. "
         "Переводчик работает в паузах между репликами докладчика.",
         3500.0, "Устный"),
        ("Синхронный перевод",
         "Обеспечение конференций и крупных мероприятий. "
         "Переводчик работает одновременно с докладчиком.",
         6000.0, "Устный"),
        ("Технический перевод",
         "Перевод технической документации, инструкций, патентов и регламентов. "
         "Переводчики имеют инженерное образование.",
         750.0, "Письменный"),
        ("Юридический перевод",
         "Договоры, уставы, судебные документы, доверенности "
         "с нотариальным заверением.",
         800.0, "Юридический"),
        ("Медицинский перевод",
         "Справки, выписки из истории болезни, клинические исследования, "
         "инструкции к препаратам.",
         700.0, "Медицинский"),
        ("Апостиль и легализация",
         "Оформление апостиля на переведённые документы для признания "
         "в странах Гаагской конвенции.",
         2500.0, "Юридический"),
        ("Редактура перевода",
         "Вычитка и редактирование уже выполненного перевода, "
         "устранение терминологических и стилистических ошибок.",
         300.0, "Письменный"),
    ]
    for title, desc, price, cat in services_data:
        db.session.add(Service(
            title=title, description=desc,
            price_per_page=price, category=cat,
        ))

    # Статьи — даты в диапазоне 01.05.2026 – 07.06.2026
    articles_data = [
        ("Открытие нового офиса в центре города",
         "Рады сообщить, что бюро переводов «ЛингваПро» открыло новый офис "
         "на ул. Центральной, 15. Теперь вам ещё удобнее сдать документы для перевода "
         "или проконсультироваться с нашими специалистами лично. "
         "Офис работает без выходных с 9:00 до 21:00. "
         "Принимаем заказы на все виды переводов: письменные, устные, нотариальные.",
         "Новости", datetime(2026, 5, 1, 10, 0)),
        ("Как выбрать бюро переводов: 7 ключевых критериев",
         "При выборе бюро переводов важно обратить внимание на несколько факторов. "
         "Во-первых, наличие штатных переводчиков с профильным образованием. "
         "Во-вторых, специализацию — юридические, медицинские и технические тексты "
         "требуют знания специфической терминологии. "
         "В-третьих, наличие нотариуса для заверения переводов. "
         "В-четвёртых, сроки выполнения и возможность срочного заказа. "
         "В-пятых, прозрачное ценообразование без скрытых доплат. "
         "В-шестых, опыт работы на рынке и портфолио выполненных проектов. "
         "В-седьмых, положительные отзывы корпоративных клиентов.",
         "Советы", datetime(2026, 5, 7, 12, 0)),
        ("Что такое апостиль и когда он нужен",
         "Апостиль — это специальный штамп, который проставляется на официальных "
         "документах для признания их юридической силы в странах-участницах "
         "Гаагской конвенции 1961 года. Апостиль требуется при трудоустройстве за рубежом, "
         "поступлении в иностранный университет, регистрации брака с иностранным гражданином, "
         "а также при открытии счёта в зарубежном банке. "
         "Срок оформления апостиля в «ЛингваПро» — от двух рабочих дней.",
         "Советы", datetime(2026, 5, 12, 9, 30)),
        ("Синхронный перевод на международной конференции",
         "В мае 2026 года наши синхронные переводчики обеспечили работу Международного форума "
         "по цифровой экономике. Переводы выполнялись одновременно на четырёх языках: "
         "русском, английском, немецком и китайском. "
         "Участники форума высоко оценили качество перевода и слаженность работы команды. "
         "Организаторы уже заказали услуги на следующий год.",
         "Новости", datetime(2026, 5, 15, 14, 0)),
        ("Нотариальное заверение переводов: порядок оформления",
         "Нотариальное заверение перевода подтверждает подлинность подписи переводчика, "
         "а не точность самого перевода. Для заверения необходимо предоставить оригинал "
         "документа, его нотариально заверенную копию и готовый перевод. "
         "Срок оформления — от одного рабочего дня. "
         "Принимаем документы как лично в офисе, так и по электронной почте.",
         "Советы", datetime(2026, 5, 20, 11, 0)),
        ("Скидки для корпоративных клиентов",
         "Для организаций и индивидуальных предпринимателей, размещающих заказы "
         "на постоянной основе, действует система накопительных скидок. "
         "При объёме свыше 50 страниц в месяц скидка составляет 10%, "
         "свыше 100 страниц — 15%, свыше 200 страниц — 20%. "
         "Оформите корпоративный договор и сэкономьте на профессиональных переводах.",
         "Акции", datetime(2026, 5, 25, 10, 0)),
        ("Технический перевод: особенности работы с документацией",
         "Технический перевод требует не только отличного знания языка, "
         "но и глубокого понимания предметной области. "
         "Наши переводчики имеют профильное инженерное или техническое образование, "
         "что позволяет точно передавать специализированную терминологию "
         "в руководствах по эксплуатации, патентной документации и технических регламентах. "
         "Мы работаем с документацией в форматах Word, PDF, AutoCAD и CATIA.",
         "Советы", datetime(2026, 5, 29, 9, 0)),
        ("Расширение списка языков перевода",
         "С июня 2026 года «ЛингваПро» предлагает переводы с корейского и японского языков. "
         "К команде присоединились два специалиста с опытом работы в крупных "
         "международных переводческих агентствах. "
         "Принимаем заказы на деловую, техническую и юридическую документацию. "
         "Стоимость перевода с редких языков уточняйте у менеджеров.",
         "Новости", datetime(2026, 6, 3, 10, 0)),
        ("Итоги работы за май 2026 года",
         "В мае бюро переводов «ЛингваПро» выполнило более 1 200 страниц письменных переводов, "
         "провело 14 мероприятий с устным переводом и оформило 87 нотариальных заверений. "
         "Среди клиентов — крупные промышленные предприятия, юридические фирмы "
         "и частные лица. Благодарим всех клиентов за доверие и продолжаем работу.",
         "Новости", datetime(2026, 6, 5, 12, 0)),
    ]
    for title, body, cat, dt in articles_data:
        db.session.add(Article(
            title=title, body=body, category=cat,
            published=True, author_id=admin.id, created_at=dt,
        ))

    # Тестовые сообщения обратной связи
    messages_data = [
        ("Ольга Смирнова", "o.smirnova@mail.ru",
         "Здравствуйте! Нужен перевод паспорта на английский с нотариальным заверением. "
         "Срочно, желательно завтра. Возможно?",
         datetime(2026, 5, 10, 15, 20)),
        ("ООО «СтройГрупп»", "info@stroigroup.ru",
         "Добрый день! Интересует технический перевод проектной документации "
         "с немецкого языка (около 200 страниц). Просьба выслать коммерческое предложение.",
         datetime(2026, 5, 28, 9, 45)),
        ("Иван Петров", "i.petrov@gmail.com",
         "Хочу узнать стоимость устного перевода на деловых переговорах. "
         "Планируется встреча с партнёрами из Германии 15 июня.",
         datetime(2026, 6, 2, 14, 0)),
    ]
    for name, email, body, dt in messages_data:
        db.session.add(Message(
            name=name, email=email, body=body,
            created_at=dt, is_read=False,
        ))

    db.session.commit()


with app.app_context():
    os.makedirs(os.path.join(basedir, "instance"), exist_ok=True)
    db.create_all()
    seed_data()


if __name__ == "__main__":
    app.run(debug=False)
