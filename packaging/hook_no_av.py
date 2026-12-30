# faster-whisper는 av를 파일 해독에만 쓴다. GPL 코덱(x264, x265)이 든 av는 넣지 않고 빈 모듈로 대신한다.
import sys
import types

sys.modules.setdefault("av", types.ModuleType("av"))
