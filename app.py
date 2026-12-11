"""
Первый деплой — маленькое учебное веб-приложение на Flask.

Страницы:
  /         главная страница с чек-листом деплоя
  /login    проверка пароля (пароль лежит в секретах)
  /secret   секретная страница, открывается только после входа
  /logout   выход
  /health   проверка "приложение живо?" (удобно дёргать через curl)
"""

import os
import secrets
import socket
import sys
from datetime import datetime

from dotenv import load_dotenv
from flask import Flask, redirect, render_template, request, session, url_for
from waitress import serve

# ---------------------------------------------------------------------------
# 1. Настройки и секреты
# ---------------------------------------------------------------------------

# Читаем файл .env (если он лежит рядом) и превращаем его строки
# в переменные окружения. Дальше достаём их через os.getenv().
load_dotenv()

# Обычные настройки — у них есть значения по умолчанию.
APP_HOST = os.getenv("APP_HOST", "127.0.0.1")
APP_PORT = int(os.getenv("APP_PORT", "8000"))
OWNER_NAME = os.getenv("OWNER_NAME", "Аноним")

# Секреты — значений по умолчанию НЕТ. Их нельзя хранить в коде и в git.
SECRET_KEY = os.getenv("SECRET_KEY")          # им Flask подписывает cookie
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")  # пароль от секретной страницы

# Если секреты не заданы (или оставлены как в примере) — не запускаемся.
for name, value in [("SECRET_KEY", SECRET_KEY), ("ADMIN_PASSWORD", ADMIN_PASSWORD)]:
    if not value or value == "change-me":
        sys.exit(
            f"ОШИБКА: секрет {name} не задан.\n"
            "Скопируй .env.example в .env и впиши свои значения."
        )

# ---------------------------------------------------------------------------
# 2. Само приложение
# ---------------------------------------------------------------------------

app = Flask(__name__)
app.secret_key = SECRET_KEY


@app.route("/")
def index():
    """Главная страница: показывает, что получилось настроить."""
    checks = [
        ("Приложение запущено", True),
        ("Секреты загружены", True),
        # nginx добавляет этот заголовок, если в конфиге есть
        # строка: proxy_set_header X-Real-IP $remote_addr;
        ("Запрос пришёл через nginx", "X-Real-IP" in request.headers),
        # Внутри Docker-контейнера всегда есть файл /.dockerenv
        ("Приложение работает в Docker", os.path.exists("/.dockerenv")),
    ]
    return render_template(
        "index.html",
        owner=OWNER_NAME,
        checks=checks,
        site_host=request.host,
        visitor_ip=request.headers.get("X-Real-IP", request.remote_addr),
        server_name=socket.gethostname(),
        server_time=datetime.now().strftime("%d.%m.%Y %H:%M:%S"),
        wrong_password=request.args.get("error") == "1",
    )


@app.route("/login", methods=["POST"])
def login():
    """Сравниваем введённый пароль с паролем из секретов."""
    password = request.form.get("password", "")
    if secrets.compare_digest(password.encode(), ADMIN_PASSWORD.encode()):
        session["logged_in"] = True
        return redirect(url_for("secret"))
    return redirect(url_for("index", error=1))


@app.route("/secret")
def secret():
    """Секретная страница — пускаем только тех, кто ввёл пароль."""
    if not session.get("logged_in"):
        return redirect(url_for("index"))
    return render_template("secret.html", owner=OWNER_NAME)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/health")
def health():
    """Проверка, что приложение живо: curl http://127.0.0.1:8000/health"""
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# 3. Запуск:  python app.py
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print(f"Приложение запущено: http://{APP_HOST}:{APP_PORT}", flush=True)
    print("Остановить: Ctrl+C", flush=True)
    serve(app, host=APP_HOST, port=APP_PORT)
