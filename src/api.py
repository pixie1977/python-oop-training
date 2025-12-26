import datetime
import hashlib
import json
import logging
import uuid
from argparse import ArgumentParser
from enum import Enum
from http.server import (
    BaseHTTPRequestHandler,
    HTTPServer,
)
from typing import Any, Callable, Mapping

from model import CharField, ArgumentsField, Field, OnlineScoreRequest, ClientsInterestsRequest
from scoring import get_score, get_interests
from validators import ValidationError


class Gender(Enum):
    """
    Перечисление для представления пола пользователя.
    """
    UNKNOWN = 0
    MALE = 1
    FEMALE = 2


class ErrorMessage(Enum):
    """
    Перечисление сообщений об ошибках, используемых в API.
    """
    BAD_REQUEST = "Bad Request"
    FORBIDDEN = "Forbidden"
    NOT_FOUND = "Not Found"
    INVALID_REQUEST = "Invalid Request"
    INTERNAL_ERROR = "Internal Server Error"


# Константы, используемые для аутентификации
SALT = "Otus"
ADMIN_LOGIN = "admin"
ADMIN_SALT = "42"

# HTTP-коды ответов
OK = 200
BAD_REQUEST = 400
FORBIDDEN = 403
NOT_FOUND = 404
INVALID_REQUEST = 422
INTERNAL_ERROR = 500

# Список кодов ошибок
ERRORS = {
    BAD_REQUEST: "Bad Request",
    FORBIDDEN: "Forbidden",
    NOT_FOUND: "Not Found",
    INVALID_REQUEST: "Invalid Request",
    INTERNAL_ERROR: "Internal Server Error",
}

class MethodRequest(Field):
    """
    Модель для валидации тела метод-запроса.
    Содержит поля: account, login, token, arguments, method.
    Используется для аутентификации и маршрутизации запросов.
    """

    account = CharField(required=False, nullable=True)
    login = CharField(required=True, nullable=True)
    token = CharField(required=True, nullable=True)
    arguments = ArgumentsField(required=True, nullable=False)
    method = CharField(required=True, nullable=False)

    def __init__(self, required: bool = False, nullable: bool = True, data: dict = {}, **kwargs):
        """
        Инициализирует объект запроса.

        :param required: Флаг, указывающий, является ли поле обязательным (не используется напрямую).
        :param nullable: Флаг, указывающий, может ли поле быть пустым (не используется напрямую).
        :param data: Словарь с данными из тела запроса.
        :param kwargs: Дополнительные аргументы (не используются).
        """
        super().__init__(required=required, nullable=nullable)
        self.data = data or {}
        for field_name in self.__class__.__dict__:
            if isinstance(getattr(self.__class__, field_name), Field):
                setattr(self, field_name, self.data.get(field_name))

    @property
    def is_admin(self) -> bool:
        """
        Проверяет, является ли пользователь администратором.

        :return: True, если login равен ADMIN_LOGIN, иначе False.
        """
        return self.login == ADMIN_LOGIN


def check_auth(request: MethodRequest) -> bool:
    """
    Проверяет подлинность токена запроса.

    :param request: Объект MethodRequest с данными запроса.
    :return: True, если токен действителен, иначе False.
    """
    if request.is_admin:
        digest = hashlib.sha512(
            (datetime.datetime.now().strftime("%Y%m%d%H") + ADMIN_SALT).encode("utf-8")
        ).hexdigest()
    else:
        digest = hashlib.sha512(
            (request.account + request.login + SALT).encode("utf-8")
        ).hexdigest()
    return digest == request.token


def method_handler(
        request: dict[str, Any],
        ctx: dict[str, Any],
        settings: dict[str, Any],
) -> tuple[dict[str, Any], int]:
    """
    Обработчик метод-запросов. Маршрутизирует запросы по полю 'method'.
    Поддерживает методы: 'online_score', 'clients_interests'.

    :param request: Словарь с телом запроса и заголовками.
    :param ctx: Контекст выполнения (используется для логирования и передачи данных).
    :param settings: Настройки (не используются).
    :return: Кортеж (ответ, HTTP-код).
    """
    request_body = request.get("body")

    try:
        req = MethodRequest(data=request_body)
        req.validate(None)
    except ValidationError as e:
        return {"error": str(e)}, INVALID_REQUEST

    if not check_auth(req):
        return {}, FORBIDDEN

    if req.method == "online_score":
        score = 42
        try:
            user_args = OnlineScoreRequest(nullable=False, data=req.arguments)
            user_args.validate(None)
        except ValidationError as e:
            return {"error": str(e)}, INVALID_REQUEST

        if not req.is_admin:
            score = get_score(
                phone=user_args.phone,
                email=user_args.email,
                birthday=user_args.birthday,
                gender=user_args.gender,
                first_name=user_args.first_name,
                last_name=user_args.last_name,
            )
        ctx["has"] = [key for key, val in req.arguments.items() if val not in (None, "", [], {})]
        return {"score": score}, OK

    if req.method == "clients_interests":
        try:
            user_args = ClientsInterestsRequest(data=req.arguments)
            user_args.validate(None)
        except ValidationError as e:
            return {"error": str(e)}, INVALID_REQUEST
        ids = user_args.client_ids
        ctx["nclients"] = len(ids)
        res = {}
        for client_id in ids:
            res[client_id] = get_interests(client_id)
        return res, OK

    return {"error": "Method not found"}, NOT_FOUND


class MainHTTPHandler(BaseHTTPRequestHandler):
    """
    Основной HTTP-обработчик. Принимает POST-запросы и маршрутизирует их
    через method_handler. Обеспечивает логирование, обработку ошибок и форматирование ответов.
    """

    # Маршрутизатор: путь -> обработчик
    router: dict[str, Callable] = {
        "method": method_handler
    }

    def get_request_id(self, headers: Mapping[str, str]) -> str:
        """
        Извлекает или генерирует идентификатор запроса.

        :param headers: Заголовки HTTP-запроса.
        :return: Идентификатор запроса (из заголовка X-Request-ID или UUID4).
        """
        return headers.get("HTTP_X_REQUEST_ID", uuid.uuid4().hex)

    def do_POST(self) -> None:
        """
        Обрабатывает HTTP POST-запрос.
        Читает тело, парсит JSON, вызывает соответствующий обработчик
        и отправляет ответ в формате JSON.
        """
        response, code = {}, OK
        context = {"request_id": self.get_request_id(self.headers)}
        request = None

        try:
            data_bytes = self.rfile.read(int(self.headers["Content-Length"]))
            data_string = data_bytes.decode("utf-8", errors='replace')
            request = json.loads(data_string)
        except Exception as e:
            logging.exception(f"Unexpected error: {e}")
            code = BAD_REQUEST
            data_string = ""

        if request:
            path = self.path.strip("/")
            logging.info(f"{self.path} {data_string} {context['request_id']}")

            if path in self.router:
                try:
                    response, code = self.router[path](
                        {"body": request, "headers": self.headers},
                        context,
                    )
                except Exception as e:
                    logging.exception(f"Unexpected error: {e}")
                    code = INTERNAL_ERROR
            else:
                code = NOT_FOUND

        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        if code not in ERRORS:
            r = {"response": response, "code": code}
        else:
            r = {"error": ERRORS.get(code, "Unknown Error"), "code": code}
        context.update(r)
        logging.info(context)
        self.wfile.write(json.dumps(r).encode("utf-8"))


if __name__ == "__main__":
    """
    Точка входа в приложение. Запускает HTTP-сервер.
    Поддерживает флаги --port и --log для настройки порта и файла логов.
    """
    parser = ArgumentParser()
    parser.add_argument("-p", "--port", action="store", type=int, default=8080)
    parser.add_argument("-l", "--log", action="store", default=None)
    args = parser.parse_args()

    logging.basicConfig(
        filename=args.log,
        level=logging.INFO,
        format="[%(asctime)s] %(levelname).1s %(message)s",
        datefmt="%Y.%m.%d %H:%M:%S",
    )

    server = HTTPServer(("localhost", args.port), MainHTTPHandler)

    logging.info(f"Starting server at {args.port}")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass

    server.server_close()