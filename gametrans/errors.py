from urllib.error import URLError


class UserError(Exception):
    """메시지를 그대로 사용자에게 보여줄 수 있는 오류."""


class TransientError(UserError):
    """번역을 계속 시도할 수 있는 일시적인 오류."""


def describe_error(error):
    if isinstance(error, UserError):
        return str(error)
    if isinstance(error, (URLError, ConnectionError, TimeoutError)):
        return "모델을 내려받지 못했습니다. 인터넷 연결을 확인하고 다시 시작해 주세요."
    if isinstance(error, MemoryError):
        return "메모리가 부족합니다. 다른 프로그램을 닫고 다시 시작해 주세요."
    return f"문제가 생겼습니다. 프로그램을 다시 실행해 주세요. ({type(error).__name__})"
