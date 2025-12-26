from datetime import datetime
from typing import Any, Callable


class ValidationError(Exception):
    """Исключение, возникающее при ошибке валидации поля."""
    pass


def create_validator_type_dict(name: str) -> Any:
    """
    Создаёт валидатор, проверяющий, что значение является словарём.

    :param name: Имя поля для сообщения об ошибке
    :return: Функцию валидации
    """
    def validate(value: Any):
        if value and not isinstance(value, dict):
            raise ValidationError(f"Поле '{name}' должно быть словарем (dict).")

    return validate


def create_validator_type_str(name: str) -> Any:
    """
    Создаёт валидатор, проверяющий, что значение является строкой.

    :param name: Имя поля для сообщения об ошибке
    :return: Функцию валидации
    """
    def validate(value: Any):
        if value and not isinstance(value, str):
            raise ValidationError(f"Поле '{name}' должно быть строкой.")

    return validate


def create_validator_type_phone(name: str) -> Any:
    """
    Создаёт валидатор, проверяющий, что значение — строка или число,
    начинающееся с '7' и имеющее длину ровно 11 символов.

    :param name: Имя поля для сообщения об ошибке
    :return: Функцию валидации
    """
    def validate(value: Any):
        if value \
                and (str(value)[0] != "7" or len(str(value)) != 11):
            raise ValidationError(
                f"Поле '{name}' должно быть строкой или числом, начинаться с 7 и содержать 11 символов ровно.")

    return validate


def create_validator_email(name: str):
    """
    Создаёт валидатор, проверяющий, что значение — строка, содержащая символ '@'.

    :param name: Имя поля для сообщения об ошибке
    :return: Функцию валидации
    """
    def validate(value: Any):
        if value and (not isinstance(value, str) or "@" not in value):
            raise ValidationError(f"Поле '{name}' должно быть строкой и содержать символ @.")

    return validate


def create_validator_str_min_length(name: str, min_length: int) -> Any:
    """
    Создаёт валидатор, проверяющий минимальную длину строки.

    :param name: Имя поля для сообщения об ошибке
    :param min_length: Минимальная длина строки
    :return: Функцию валидации
    """
    def validate(value: Any):
        if value and min_length and len(value) < min_length:
            raise ValidationError(f"Поле '{name}' должно быть не короче {min_length} символов.")

    return validate


def create_validator_str_max_length(name: str, max_length: int) -> Any:
    """
    Создаёт валидатор, проверяющий максимальную длину строки.

    :param name: Имя поля для сообщения об ошибке
    :param max_length: Максимальная длина строки
    :return: Функцию валидации
    """
    def validate(value: Any):
        if value and max_length and len(str(value)) > max_length:
            raise ValidationError(f"Поле '{name}' должно быть не длиннее {max_length}.")

    return validate


def create_validator_age(name: str, max_age: int) -> Any:
    """
    Создаёт валидатор, проверяющий, что возраст (на основе даты рождения) не превышает заданного значения.

    :param name: Имя поля (например, 'birthday')
    :param max_age: Максимально допустимый возраст в годах
    :return: Функцию валидации
    """
    def validate(date_str: str):
        if not date_str:
            return
        # Парсим строку в формате DD.MM.YYYY
        in_date = datetime.strptime(date_str, "%d.%m.%Y")
        now_date = datetime.now()
        diff = abs((now_date - in_date).days) / 365.25  # с учётом високосных лет
        if diff > max_age:
            raise ValidationError(
                f"Поле {name} должно содержать возраст человека, который не старше {max_age} лет. (Текущий возраст: {diff:.2f} лет)")

    return validate


def create_validator_date(name: str) -> Any:
    """
    Создаёт валидатор, проверяющий формат даты DD.MM.YYYY.

    :param name: Имя поля для сообщения об ошибке
    :return: Функцию валидации
    """
    def validate(date_str: str):
        """
        Проверяет, является ли строка действительной датой.
        Формат ожидаемой даты: DD.MM.YYYY
        :param date_str: строка с датой
        :return: True, если дата валидна, иначе False
        """
        if not date_str:
            return
        try:
            datetime.strptime(date_str, "%d.%m.%Y")
        except ValueError:
            raise ValidationError(f"Поле '{name}' должно быть в формате ожидаемой даты: DD.MM.YYYY")

    return validate


def create_validator_gender(name: str) -> Any:
    """
    Создаёт валидатор, проверяющий, что значение — целое число 0, 1 или 2.

    :param name: Имя поля для сообщения об ошибке
    :return: Функцию валидации
    """
    def validate(value: Any):
        if not value:
            return
        if not isinstance(value, int) or (value not in (0, 1, 2)):
            raise ValidationError(f"Поле '{name}' должно быть строкой или числом, должно быть 0, 1, 2.")

    return validate


def create_validator_arguments(required_pairs: list) -> Callable[[dict], None]:
    """
    Создаёт валидатор, проверяющий, что хотя бы одна из обязательных пар полей заполнена.

    :param required_pairs: Список пар имён полей, например: [("phone", "email"), ("first_name", "last_name")]
    :return: Функцию валидации
    """
    def validate(value: dict) -> None:
        if not value:
            return
        for name1, name2 in required_pairs:
            v1 = value.get(name1)
            v2 = value.get(name2)
            # Проверяем, что оба значения существуют и не пустые
            if (v1 is not None and v1 != "") and (v2 is not None and v2 != ""):
                return
        raise ValidationError(
            "Не заполнена ни одна из обязательных пар: "
            "(phone и email), (first_name и last_name), (gender и birthday)"
        )

    return validate


def create_validator_ids(name: str) -> Any:
    """
    Создаёт валидатор, проверяющий, что значение является списком или кортежем.

    :param name: Имя поля для сообщения об ошибке
    :return: Функцию валидации
    """
    def validate(value: Any):
        if not isinstance(value, (list, tuple)):
            raise ValidationError("Поле client_ids должно быть массивом (списком или кортежем)")

    return validate


def create_validator_not_empty_ids(name: str, nullable: bool = False) -> Any:
    """
    Создаёт валидатор, проверяющий, что массив не пустой.

    :param name: Имя поля для сообщения об ошибке
    :param nullable: Если True — значение может быть None, иначе считается обязательным
    :return: Функцию валидации
    """
    def validate(value: Any):
        if nullable == False and (not value or len(value) == 0):
            raise ValidationError(f"Поле '{name}' должно быть непустым массивом")

    return validate


def create_validator_ids_element_type(name: str, nullable: bool = False) -> Any:
    """
    Создаёт валидатор, проверяющий, что каждый элемент массива — целое число.

    :param name: Имя поля для сообщения об ошибке
    :param nullable: Если True — значение может быть None, иначе проверяется
    :return: Функцию валидации
    """
    def validate(value: Any):
        for i, v in enumerate(value):
            if not isinstance(v, int):
                raise ValidationError(f"Элемент {i} в client_ids не является числом (получено: {type(v).__name__})")

    return validate