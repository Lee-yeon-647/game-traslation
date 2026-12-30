"""사용자 본인의 네이버 클라우드 Papago Translation 키로 번역한다. 유료 API다."""

import json
from http.client import HTTPException
import urllib.parse
import urllib.request
from urllib.error import HTTPError

from .errors import TransientError, UserError

URL = "https://papago.apigw.ntruss.com/nmt/v1/translation"
_SOURCE_CODES = {"ja": "ja", "en": "en", "zh-Hans": "zh-CN", "zh-Hant": "zh-TW", "ru": "ru"}
_MAX_CHARACTERS = 5000


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    # 리디렉션을 따라가면 인증 헤더가 다른 주소로 전달될 수 있다.
    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoRedirect).open


class PapagoTranslator:
    def __init__(self, client_id, client_secret, opener=_opener):
        self._headers = {
            "X-NCP-APIGW-API-KEY-ID": client_id,
            "X-NCP-APIGW-API-KEY": client_secret,
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        }
        self._opener = opener
        self.sent_characters = 0

    def translate(self, text, language):
        body = urllib.parse.urlencode(
            {"source": _SOURCE_CODES[language.key], "target": "ko", "text": text[:_MAX_CHARACTERS]}
        ).encode("utf-8")
        request = urllib.request.Request(URL, data=body, headers=self._headers, method="POST")
        try:
            with self._opener(request, timeout=10) as response:
                translated = json.load(response)["message"]["result"]["translatedText"]
            self.sent_characters += len(text[:_MAX_CHARACTERS])
            return translated
        except HTTPError as error:
            if error.code in (401, 403):
                raise UserError(
                    "파파고 키가 거부되었습니다. 키와 Papago Translation 신청 상태를 확인해 주세요."
                ) from None
            if error.code == 429:
                raise TransientError("파파고 사용 한도를 넘었습니다. 네이버 클라우드에서 확인해 주세요.") from None
            raise TransientError(f"파파고 번역에 실패했습니다. (오류 {error.code})") from None
        except (OSError, HTTPException):
            raise TransientError("파파고에 연결하지 못했습니다. 인터넷 연결을 확인해 주세요.") from None
        except (ValueError, KeyError, TypeError):
            raise TransientError("파파고 응답을 이해하지 못했습니다.") from None
