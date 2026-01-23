from abc import ABC
from typing import Optional, Any, List, Callable

from src.validators import create_validator_email, ValidationError, create_validator_type_str, \
    create_validator_str_min_length, create_validator_str_max_length, create_validator_type_phone, \
    create_validator_date, create_validator_age, create_validator_gender, \
    create_validator_arguments, create_validator_ids, create_validator_not_empty_ids, create_validator_ids_element_type


class Field(ABC):
    """
    Абстрактный базовый класс для валидируемых полей.
    Реализует протокол дескриптора, позволяя использовать поля в декларативном стиле.
    Поле может быть обязательным (required) и/или допускать пустые значения (nullable).
    Поддерживает цепочку валидаторов, применяемых при установке значения.
    """

    def __init__(self, required: bool = True, nullable: bool = True, validators: Optional[List[Callable]] = None):
        """
        Инициализирует поле.

        :param required: Если True, значение не может быть None.
        :param nullable: Если False, значение не может быть пустым (например, "", [], {}).
        :param validators: Список дополнительных валидаторов.
        """
        self.required = required
        self.nullable = nullable
        self.validators = validators or []
        self.name: Optional[str] = None  # Устанавливается методом __set_name__
        self.owner: Optional[type] = None  # Устанавливается методом __set_name__

    def __set_name__(self, owner: type, name: str):
        """
        Вызывается при создании класса. Сохраняет имя поля и владеющий класс.

        :param owner: Класс, в котором объявлено поле.
        :param name: Имя атрибута поля.
        """
        self.name = name
        self.owner = owner

    def __get__(self, instance: object, owner: type = None) -> Any:
        """
        Получает значение поля из экземпляра.

        :param instance: Экземпляр класса.
        :param owner: Тип класса (не используется).
        :return: Значение поля или сам дескриптор, если instance is None.
        """
        if instance is None:
            return self
        return instance.__dict__.get(self.name)

    def __set__(self, instance: object, value: Any):
        """
        Устанавливает значение поля с предварительной валидацией.

        :param instance: Экземпляр класса.
        :param value: Значение для установки.
        :raises ValidationError: Если значение не прошло валидацию.
        """
        if value is None and self.required:
            raise ValidationError(f"Поле '{self.name}' обязательно.")
        if self.nullable is None or self.nullable == False and value is None:
            raise ValidationError(f"Поле '{self.name}' не может принимать пустые значения.")
        self.validate(value)
        instance.__dict__[self.name] = value

    def validate(self, value: Any):
        """
        Запускает все присоединённые валидаторы для значения.

        :param value: Значение для валидации.
        :raises ValidationError: Если хотя бы один валидатор не прошёл.
        """
        for validate in self.validators:
            validate(value)


class DictField(Field):
    """
    Составное поле, представляющее собой словарь с вложенными полями.
    Используется для валидации структур данных, таких как arguments в запросах.
    Поля объявляются на уровне класса и валидируются при установке.
    """

    def __init__(self, required: bool = False, nullable: bool = True, data: dict = {}, **kwargs):
        """
        Инициализирует составное поле.

        :param required: Обязательно ли поле.
        :param nullable: Может ли быть пустым.
        :param data: Словарь с данными для заполнения полей.
        :param kwargs: Дополнительные аргументы.
        """
        super().__init__(required=required, nullable=nullable)
        self.data = data or {}
        # Устанавливаем значения полей из словаря
        for field_name in self.__class__.__dict__:
            if isinstance(getattr(self.__class__, field_name), Field):
                setattr(self, field_name, self.data.get(field_name))

    def validate(self, value: Any):
        """
        Валидирует все вложенные поля.

        :param value: Не используется напрямую; валидируются поля объекта.
        :raises ValidationError: Если валидация любого поля провалена.
        """
        super().validate(self.data)
        if self.nullable == False and len(self.data.items()) == 0:
            raise ValidationError(f"Аргументы не могут быть пустыми.")
        for field_name, field in self.__class__.__dict__.items():
            if isinstance(field, Field):
                value = getattr(self, field_name)
                field.validate(value)


class CharField(Field):
    """
    Поле для строковых значений с ограничениями по длине.
    Проверяет тип (str), минимальную и максимальную длину.
    """

    def __init__(self, min_length: int = 0, max_length: Optional[int] = None, **kwargs):
        """
        Инициализирует строковое поле.

        :param min_length: Минимально допустимая длина строки.
        :param max_length: Максимально допустимая длина строки.
        :param kwargs: Аргументы для родительского класса (required, nullable).
        """
        super().__init__(**kwargs)
        self.min_length = min_length
        self.max_length = max_length

        self.validators.append(create_validator_type_str(self.name))
        self.validators.append(create_validator_str_min_length(self.name, self.min_length))
        self.validators.append(create_validator_str_max_length(self.name, self.max_length))


class ArgumentsField(Field):
    """
    Поле для аргументов запроса.
    Используется как метка для валидации составных данных.
    Реальная логика в наследниках, например, OnlineScoreRequest.
    """
    pass


class EmailField(Field):
    """
    Поле для email-адреса.
    Проверяет, что значение — непустая строка, содержащая '@'.
    """

    def __init__(self, **kwargs):
        """
        Инициализирует email-поле.

        :param kwargs: Аргументы для родительского класса.
        """
        super().__init__(**kwargs)
        self.validators.append(create_validator_email(self.name))


class PhoneField(Field):
    """
    Поле для номера телефона.
    Проверяет, что значение — строка или число, начинающееся с '7' и длиной 11 символов.
    """

    def __init__(self, **kwargs):
        """
        Инициализирует телефонное поле.

        :param kwargs: Аргументы для родительского класса.
        """
        super().__init__(**kwargs)
        self.validators.append(create_validator_type_phone(self.name))


class DateField(Field):
    """
    Поле для даты в формате ДД.ММ.ГГГГ.
    Проверяет формат строки с помощью strptime.
    """

    def __init__(self, **kwargs):
        """
        Инициализирует поле даты.

        :param kwargs: Аргументы для родительского класса.
        """
        super().__init__(**kwargs)
        self.validators.append(create_validator_date(self.name))


class BirthDayField(Field):
    """
    Поле для даты рождения.
    Наследует валидацию формата от DateField и добавляет проверку возраста (не старше 70 лет).
    """

    def __init__(self, **kwargs):
        """
        Инициализирует поле даты рождения.

        :param kwargs: Аргументы для родительского класса.
        """
        super().__init__(**kwargs)
        self.validators.append(create_validator_date(name=self.name))
        self.validators.append(create_validator_age(name=self.name, max_age=70))


class GenderField(Field):
    """
    Поле для пола.
    Проверяет, что значение — целое число, равное 0, 1 или 2.
    """

    def __init__(self, **kwargs):
        """
        Инициализирует поле пола.

        :param kwargs: Аргументы для родительского класса.
        """
        super().__init__(**kwargs)
        self.validators.append(create_validator_gender(self.name))


class ClientIDsField(Field):
    """
    Поле для списка идентификаторов клиентов.
    Проверяет, что значение — непустой список/кортеж, содержащий только целые числа.
    """

    def __init__(self, **kwargs):
        """
        Инициализирует поле client_ids.

        :param kwargs: Аргументы для родительского класса.
        """
        super().__init__(**kwargs)
        self.validators.append(create_validator_not_empty_ids(self.name, self.nullable))
        self.validators.append(create_validator_ids(self.name))
        self.validators.append(create_validator_ids_element_type(self.name))


class ClientsInterestsRequest(DictField):
    """
    Запрос для получения интересов клиентов.
    Содержит обязательное поле client_ids (непустой массив чисел) и опциональное date.
    """

    client_ids = ClientIDsField(required=True, nullable=False)
    date = DateField(required=False, nullable=True)

    def __init__(self, **kwargs):
        """
        Инициализирует запрос на интересы клиентов.

        :param kwargs: Словарь с данными (например, {"client_ids": [1, 2, 3]}).
        """
        super().__init__(**kwargs)


class OnlineScoreRequest(DictField):
    """
    Запрос для расчёта онлайн-оценки.
    Содержит поля, из которых должно быть заполнено хотя бы одна из трёх пар:
    (phone, email), (first_name, last_name), (gender, birthday).
    """

    first_name = CharField(required=False, nullable=True)
    last_name = CharField(required=False, nullable=True)
    email = EmailField(required=False, nullable=True)
    phone = PhoneField(required=False, nullable=True)
    birthday = BirthDayField(required=False, nullable=True)
    gender = GenderField(required=False, nullable=True)

    def __init__(self, **kwargs):
        """
        Инициализирует запрос на онлайн-оценку.

        :param kwargs: Словарь с данными.
        """
        super().__init__(**kwargs)
        self.validators.append(create_validator_arguments([
            ("phone", "email"),
            ("first_name", "last_name"),
            ("gender", "birthday"),
        ]))