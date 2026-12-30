from dataclasses import dataclass


@dataclass(frozen=True)
class Language:
    key: str
    label: str
    nllb_code: str
    line_joiner: str
    needs_cyrillic_ocr: bool = False


LANGUAGES = {
    language.key: language
    for language in (
        Language("ja", "일본어", "jpn_Jpan", ""),
        Language("en", "영어", "eng_Latn", " "),
        Language("zh-Hans", "중국어(간체)", "zho_Hans", ""),
        Language("zh-Hant", "중국어(번체)", "zho_Hant", ""),
        Language("ru", "러시아어", "rus_Cyrl", " ", needs_cyrillic_ocr=True),
    )
}
TARGET_CODE = "kor_Hang"
DEFAULT_LANGUAGE = "ja"
