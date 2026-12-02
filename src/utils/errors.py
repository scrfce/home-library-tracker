"""Иерархия собственных исключений приложения «ДомБиблиотека».

Сервисы выбрасывают только эти исключения. Веб-слой (``src.app``) преобразует
их в понятные пользователю сообщения и коды ответа, а технические подробности
оставляет в журнале. Публичное сообщение хранится в атрибуте ``public``.
"""


class AppError(Exception):
    """Базовое исключение приложения.

    Args:
        message: Техническое сообщение для журнала.
        field: Имя поля формы, если ошибка связана с проверкой данных.
        public: Безопасное сообщение для пользователя.
    """

    status_code = 400
    public_message = "Запрос не может быть обработан."

    def __init__(self, message: str, field: str | None = None, public: str | None = None) -> None:
        super().__init__(message)
        self.field = field
        self.public = public or self.public_message


class ValidationError(AppError):
    """Некорректные входные данные (HTTP 400)."""

    status_code = 400
    public_message = "Проверьте правильность заполнения формы."

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message, field=field)


class AuthenticationError(AppError):
    """Не удалось подтвердить личность пользователя (HTTP 401)."""

    status_code = 401
    public_message = "Неверный адрес электронной почты или пароль."


class AccessDeniedError(AppError):
    """Недостаточно прав или попытка доступа к чужим данным (HTTP 403)."""

    status_code = 403
    public_message = "У вас нет прав для этого действия."


class NotFoundError(AppError):
    """Запрошенный объект не найден (HTTP 404)."""

    status_code = 404
    public_message = "Запрошенная запись не найдена."


class BusinessRuleError(AppError):
    """Нарушено бизнес-правило, например книга уже выдана (HTTP 409)."""

    status_code = 409
    public_message = "Действие нарушает правила библиотеки."


class ExternalServiceError(AppError):
    """Ошибка взаимодействия с внешним компонентом: SMTP, почта (HTTP 502)."""

    status_code = 502
    public_message = "Внешний сервис временно недоступен. Повторите попытку позже."


class DatabaseError(AppError):
    """Ошибка доступа к базе данных (HTTP 503)."""

    status_code = 503
    public_message = "База данных временно недоступна. Повторите попытку позже."


class ConfigurationError(AppError):
    """Некорректная конфигурация приложения (HTTP 500)."""

    status_code = 500
    public_message = "Настройки приложения требуют проверки администратором."
