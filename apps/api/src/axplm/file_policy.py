"""업로드 파일 형식 정책: 허용 확장자, 위장 확장자, 확장자·content-type 일치."""

import unicodedata

from .errors import DomainError

# 확장자별 허용 content-type. 브라우저가 형식을 모를 때 보내는 octet-stream은 모두 허용한다.
# ponytail: 내용(매직 바이트) 검사는 하지 않는다. 필요하면 스캐너 단계에 추가한다.
CONTENT_TYPES: dict[str, frozenset[str]] = {
    "pdf": frozenset({"application/pdf"}),
    "docx": frozenset({"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}),
    "xlsx": frozenset({"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}),
    "pptx": frozenset(
        {"application/vnd.openxmlformats-officedocument.presentationml.presentation"}
    ),
    "dwg": frozenset({"image/vnd.dwg", "application/acad", "application/dwg"}),
    "dxf": frozenset({"image/vnd.dxf", "application/dxf"}),
    "step": frozenset({"model/step", "application/step"}),
    "stp": frozenset({"model/step", "application/step"}),
    "igs": frozenset({"model/iges", "application/iges"}),
    "iges": frozenset({"model/iges", "application/iges"}),
    "png": frozenset({"image/png"}),
    "jpg": frozenset({"image/jpeg"}),
    "jpeg": frozenset({"image/jpeg"}),
    "zip": frozenset({"application/zip", "application/x-zip-compressed"}),
    "txt": frozenset({"text/plain"}),
    "csv": frozenset({"text/csv", "application/vnd.ms-excel"}),
}
GENERIC_TYPE = "application/octet-stream"
# 마지막이 아닌 자리에 오면 실행 파일 위장으로 보는 확장자(예: drawing.exe.pdf).
EXECUTABLE_EXTENSIONS = frozenset(
    {"exe", "bat", "cmd", "vbs", "ps1", "scr", "msi", "dll", "jar", "hta"}
)


def allowed_extensions(raw: str) -> frozenset[str]:
    return frozenset(item.strip().lower().lstrip(".") for item in raw.split(",") if item.strip())


FORBIDDEN_NAME_CHARS = frozenset(':<>"|?*')


def served_content_type(file_name: str) -> str:
    """다운로드 응답용 형식. 사용자가 신고한 값 대신 확장자로 서버가 정한다."""
    options = CONTENT_TYPES.get(file_name.rpartition(".")[2].lower())
    return sorted(options)[0] if options else GENERIC_TYPE


def validate_file_type(file_name: str, content_type: str, allowed: frozenset[str]) -> None:
    if unicodedata.normalize("NFC", file_name) != file_name or any(
        char in FORBIDDEN_NAME_CHARS or unicodedata.category(char) in {"Cc", "Cf"}
        for char in file_name
    ):
        raise DomainError(
            "INVALID_FILE_NAME", "File name contains forbidden characters", status_code=422
        )
    stem, dot, extension = file_name.rpartition(".")
    extension = extension.lower()
    if not dot or not stem or extension not in allowed:
        raise DomainError("FILE_TYPE_NOT_ALLOWED", "File extension is not allowed", status_code=422)
    if EXECUTABLE_EXTENSIONS.intersection(part.lower() for part in stem.split(".")[1:]):
        raise DomainError(
            "FILE_TYPE_NOT_ALLOWED", "File name hides an executable extension", status_code=422
        )
    media_type = content_type.split(";", 1)[0].strip().lower()
    if media_type != GENERIC_TYPE and media_type not in CONTENT_TYPES.get(extension, ()):
        raise DomainError(
            "FILE_TYPE_MISMATCH",
            "Content type does not match the file extension",
            status_code=422,
        )
