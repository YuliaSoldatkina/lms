from urllib.parse import urlparse
from django.core.exceptions import ValidationError


def validate_youtube_url(value):
    """
    Валидатор проверяет, что ссылка ведёт только на youtube.com
    (включая поддомены вроде www.youtube.com, m.youtube.com и youtu.be).
    """
    allowed_domains = {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "youtu.be",
    }

    parsed = urlparse(value)
    domain = parsed.netloc.lower()

    if domain not in allowed_domains:
        raise ValidationError(
            "Ссылка должна вести только на youtube.com. "
            "Сторонние образовательные платформы и личные сайты запрещены."
        )