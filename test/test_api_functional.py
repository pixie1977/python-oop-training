"""
Интеграционные тесты для API с использованием pytest и фикстур.

Проверяют:
- Валидные и невалидные запросы
- Аутентификацию
- Работу методов online_score и clients_interests
- Обработку ошибок
"""

import hashlib
import json
import threading
import pytest
from datetime import datetime
from http.server import HTTPServer
from typing import Any, Dict, Generator, Tuple
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from src.api import MainHTTPHandler, OK, FORBIDDEN, INVALID_REQUEST, NOT_FOUND

# === Фикстура сервера ===

@pytest.fixture(scope="module")
def server() -> Generator[Tuple[str, HTTPServer], None, None]:
    """Запускает HTTP-сервер в фоновом режиме и возвращает URL."""
    host, port = "localhost", 8080
    url = f"http://{host}:{port}/method/"
    server = HTTPServer((host, port), MainHTTPHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield url, server
    server.shutdown()
    thread.join(timeout=1)

# === Вспомогательные функции ===

@pytest.fixture
def make_token():
    """Фабрика для генерации валидных токенов."""
    def _make_token(account: str, login: str, now: datetime = None) -> str:
        if now is None:
            now = datetime.now()
        if login == "admin":
            return hashlib.sha512((now.strftime("%Y%m%d%H") + "42").encode()).hexdigest()
        return hashlib.sha512((account + login + "Otus").encode()).hexdigest()
    return _make_token

def post_request(url: str, data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """Отправляет POST-запрос и возвращает (тело, код)."""
    req = Request(url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    try:
        with urlopen(req) as resp:
            return json.loads(resp.read().decode()), resp.status
    except HTTPError as e:
        print(e)
        return json.loads(e.read().decode()), e.code

# === Тесты ===

def test_online_score_admin(server, make_token):
    """Администратор получает score = 42."""
    url, _ = server
    token = make_token("horns&hoofs", "admin")

    data = {
        "account": "horns&hoofs",
        "login": "admin",
        "method": "online_score",
        "token": token,
        "arguments": {
            "phone": "79991234567",
            "email": "stupnikov@otus.ru"
        }
    }

    res, code = post_request(url, data)
    assert code == OK
    assert res["response"]["score"] == 42

def test_online_score_regular_user_valid(server, make_token):
    """Обычный пользователь с валидной парой полей."""
    url, _ = server
    token = make_token("horns&hoofs", "h&f")

    data = {
        "account": "horns&hoofs",
        "login": "h&f",
        "method": "online_score",
        "token": token,
        "arguments": {
            "first_name": "John",
            "last_name": "Doe"
        }
    }

    res, code = post_request(url, data)
    assert code == OK
    assert "score" in res["response"]
    assert isinstance(res["response"]["score"], (int, float))

def test_online_score_invalid_arguments(server, make_token):
    """Ошибка валидации — не заполнена ни одна из обязательных пар."""
    url, _ = server
    token = make_token("horns&hoofs", "h&f")

    data = {
        "account": "horns&hoofs",
        "login": "h&f",
        "method": "online_score",
        "token": token,
        "arguments": {
            "phone": "79991234567"
        }
    }

    response, code = post_request(url, data)
    assert code == INVALID_REQUEST
    assert "error" in response

def test_clients_interests_valid(server, make_token):
    """Успешный запрос интересов."""
    url, _ = server
    token = make_token("horns&hoofs", "admin")

    data = {
        "account": "horns&hoofs",
        "login": "admin",
        "method": "clients_interests",
        "token": token,
        "arguments": {
            "client_ids": [1, 2, 3]
        }
    }

    res, code = post_request(url, data)
    response = res["response"]
    assert code == OK
    assert "1" in response
    assert isinstance(response["1"], list)
    assert len(response) == 3

def test_clients_interests_empty_ids(server, make_token):
    """Ошибка — пустой client_ids."""
    url, _ = server
    token = make_token("horns&hoofs", "admin")

    data = {
        "account": "horns&hoofs",
        "login": "admin",
        "method": "clients_interests",
        "token": token,
        "arguments": {
            "client_ids": []
        }
    }

    response, code = post_request(url, data)
    assert code == INVALID_REQUEST
    assert "error" in response

def test_invalid_token(server):
    """Запрещённый доступ — неверный токен."""
    url, _ = server

    data = {
        "account": "horns&hoofs",
        "login": "h&f",
        "method": "online_score",
        "token": "invalid",
        "arguments": {
            "phone": "79991234567",
            "email": "stupnikov@otus.ru"
        }
    }

    response, code = post_request(url, data)
    assert code == FORBIDDEN
    assert "error" in response

def test_method_not_found(server, make_token):
    """Метод не найден."""
    url, _ = server
    token = make_token("horns&hoofs", "admin")

    data = {
        "account": "horns&hoofs",
        "login": "admin",
        "method": "unknown_method",
        "token": token,
        "arguments": {}
    }

    response, code = post_request(url, data)
    assert code == NOT_FOUND
    assert "error" in response

def test_malformed_json(server):
    """Ошибка парсинга JSON."""
    url, _ = server
    req = Request(url, data=b"not json", headers={"Content-Type": "application/json"})
    with pytest.raises(HTTPError) as cm:
        urlopen(req)
    assert cm.value.code == 400

def test_missing_body(server, make_token):
    """Ошибка — отсутствует тело запроса."""
    url, _ = server
    token = make_token("horns&hoofs", "h&f")

    data = None  # Нет тела
    req = Request(url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    with pytest.raises(HTTPError) as cm:
        urlopen(req)
    assert cm.value.code == 400

def test_admin_score_with_birthday_gender(server, make_token):
    """Админ с парой gender и birthday — должен получить 42."""
    url, _ = server
    token = make_token("horns&hoofs", "admin")

    data = {
        "account": "horns&hoofs",
        "login": "admin",
        "method": "online_score",
        "token": token,
        "arguments": {
            "gender": 1,
            "birthday": "01.01.1990"
        }
    }

    res, code = post_request(url, data)
    assert code == OK
    assert res["response"]["score"] == 42

def test_regular_user_phone_email_score(server, make_token):
    """Обычный пользователь с phone и email — должен получить score."""
    url, _ = server
    token = make_token("horns&hoofs", "h&f")

    data = {
        "account": "horns&hoofs",
        "login": "h&f",
        "method": "online_score",
        "token": token,
        "arguments": {
            "phone": "79991234567",
            "email": "test@ex.com"
        }
    }

    res, code = post_request(url, data)
    assert code == OK
    assert "score" in res["response"]