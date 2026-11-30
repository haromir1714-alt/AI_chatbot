"""소규모 시험용 문서 분할·JSON 저장·벡터 검색. 기본 모듈만 사용한다."""
import hashlib
import http.client
import json
import math
import os
import uuid
from pathlib import Path

from scripts.check_embeddings import MODEL, validate_vectors

EXPECTED_DIMENSION = 1024  # 사용자 PC의 실제 임베딩 검사 결과
MAX_STORE_BYTES = 4 * 1024 * 1024


def split_text(text, max_chars=180):
    """가능하면 빈 줄에서 나누고 원문 문자 위치를 보존한다."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("문서가 비어 있습니다.")
    if type(max_chars) is not int or max_chars < 20:
        raise ValueError("분할 크기는 20 이상이어야 합니다.")
    chunks = []
    start = 0
    while start < len(text):
        while start < len(text) and text[start].isspace():
            start += 1
        if start == len(text):
            break
        end = min(start + max_chars, len(text))
        if end < len(text):
            boundary = text.rfind("\n\n", start, end)
            if boundary > start:
                end = boundary
        while end > start and text[end - 1].isspace():
            end -= 1
        chunks.append({"id": len(chunks) + 1, "start": start, "end": end, "text": text[start:end]})
        start = end
    return chunks


def embed_texts(texts):
    if not isinstance(texts, list) or not 1 <= len(texts) <= 32:
        raise ValueError("한 번에 1~32개 구간을 입력해 주세요.")
    if any(not isinstance(text, str) or not text.strip() for text in texts):
        raise ValueError("빈 입력을 임베딩할 수 없습니다.")
    connection = http.client.HTTPConnection("127.0.0.1", 11434, timeout=120)
    try:
        payload = json.dumps({"model": MODEL, "input": texts, "truncate": False}, ensure_ascii=False).encode("utf-8")
        connection.request("POST", "/api/embed", body=payload, headers={"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"Ollama 임베딩 요청 실패: HTTP {response.status}")
        raw = response.read(MAX_STORE_BYTES + 1)
        if len(raw) > MAX_STORE_BYTES:
            raise ValueError("임베딩 응답이 너무 큽니다.")
        data = json.loads(raw)
        dimension = validate_vectors(data, len(texts))
        if dimension != EXPECTED_DIMENSION:
            raise ValueError(f"예상 1024차원과 다릅니다: 실제 {dimension}. 모델 상태를 확인해 주세요.")
        return data["embeddings"]
    finally:
        connection.close()


def make_store(text, title, source, chunks, vectors, model=MODEL):
    dimension = validate_vectors({"embeddings": vectors}, len(chunks))
    return {
        "version": 1, "model": model, "dimension": dimension,
        "document": {"title": title, "source": source, "text": text,
                     "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()},
        "chunks": [dict(chunk, vector=vector) for chunk, vector in zip(chunks, vectors)],
    }


def validate_store(data, model=MODEL, dimension=EXPECTED_DIMENSION):
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("지원하지 않는 저장 형식입니다.")
    if data.get("model") != model or data.get("dimension") != dimension:
        raise ValueError("저장된 모델·차원과 현재 검색 설정이 다릅니다.")
    document = data.get("document")
    if not isinstance(document, dict) or any(not isinstance(document.get(k), str) or not document[k].strip() for k in ("text", "title", "source")):
        raise ValueError("문서 정보가 올바르지 않습니다.")
    text = document["text"]
    if document.get("sha256") != hashlib.sha256(text.encode("utf-8")).hexdigest():
        raise ValueError("문서 해시가 일치하지 않습니다.")
    chunks = data.get("chunks")
    if not isinstance(chunks, list) or not chunks:
        raise ValueError("저장된 구간이 없습니다.")
    ids = set()
    vectors = []
    for chunk in chunks:
        if not isinstance(chunk, dict):
            raise ValueError("구간 형식이 올바르지 않습니다.")
        ident, start, end = chunk.get("id"), chunk.get("start"), chunk.get("end")
        if type(ident) is not int or ident in ids or type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text):
            raise ValueError("구간 ID·원문 위치가 올바르지 않습니다.")
        if chunk.get("text") != text[start:end]:
            raise ValueError("구간 내용과 원문 위치가 일치하지 않습니다.")
        ids.add(ident)
        vectors.append(chunk.get("vector"))
    if validate_vectors({"embeddings": vectors}, len(chunks)) != dimension:
        raise ValueError("저장 벡터 차원이 일치하지 않습니다.")
    return data


def _publish_new_file(temp, path):
    """완성된 임시 파일만 공개하며, 그 사이 생성된 대상도 덮어쓰지 않는다."""
    if os.name == "nt":
        # Windows rename은 대상이 존재하면 FileExistsError로 거절한다.
        os.rename(temp, path)
    else:
        # Unix rename의 덮어쓰기 동작을 피한다. 같은 폴더이므로 같은 파일시스템이다.
        os.link(temp, path)


def save_new_store(path, data):
    """새 경로 전용. 완성된 파일을 기존 대상 교체 없이 공개한다."""
    path = Path(path)
    validate_store(data, model=data.get("model"), dimension=data.get("dimension"))
    if path.exists():
        raise FileExistsError("기존 저장 파일은 덮어쓰지 않습니다.")
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
    if len(raw) > MAX_STORE_BYTES:
        raise ValueError("시험 저장소 크기 제한을 초과했습니다.")
    temp = path.with_suffix(".tmp")
    created = False
    try:
        with temp.open("xb") as stream:
            created = True
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        _publish_new_file(temp, path)
    finally:
        if created and temp.exists():
            temp.unlink()


def save_document_store(data_root, data):
    """새 문서 폴더를 만들고 저장한다. 실패하면 자신이 만든 빈 폴더만 정리한다."""
    validate_store(data, model=data.get("model"), dimension=data.get("dimension"))
    folder = Path(data_root) / uuid.uuid4().hex
    folder.mkdir(parents=True, exist_ok=False)
    try:
        save_new_store(folder / "store.json", data)
    except BaseException:
        try:
            folder.rmdir()  # 내용이 있거나 다른 작업이 만든 폴더는 삭제하지 않는다.
        except OSError:
            pass
        raise
    return folder.name


def load_store(path, model=MODEL, dimension=EXPECTED_DIMENSION):
    path = Path(path)
    if path.stat().st_size > MAX_STORE_BYTES:
        raise ValueError("시험 저장소 크기 제한을 초과했습니다.")
    return validate_store(json.loads(path.read_text(encoding="utf-8")), model, dimension)


def cosine_similarity(left, right):
    validate_vectors({"embeddings": [left, right]}, 2)
    left_norm, right_norm = math.hypot(*left), math.hypot(*right)
    value = math.fsum((a / left_norm) * (b / right_norm) for a, b in zip(left, right))
    return max(-1.0, min(1.0, value))


def search(store, query_vector, top_k=3):
    dimension = store["dimension"]
    if validate_vectors({"embeddings": [query_vector]}, 1) != dimension:
        raise ValueError("질문 벡터와 저장 벡터의 차원이 다릅니다.")
    if type(top_k) is not int or top_k < 1:
        raise ValueError("검색 개수는 1 이상이어야 합니다.")
    results = [dict(chunk, score=cosine_similarity(query_vector, chunk["vector"])) for chunk in store["chunks"]]
    return sorted(results, key=lambda item: (-item["score"], item["id"]))[:top_k]
