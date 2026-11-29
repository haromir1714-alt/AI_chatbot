"""다음 단계 준비: 로컬 임베딩 생성과 반환 벡터의 형식만 확인한다."""
import http.client
import json
import math
import time

MODEL = "qwen3-embedding:0.6b"
TEXTS = ["도서관은 평일 오전 9시에 문을 엽니다.", "도서관 운영 시간을 확인합니다."]


def validate_vectors(data, expected_count):
    vectors = data.get("embeddings") if isinstance(data, dict) else None
    if not isinstance(vectors, list) or len(vectors) != expected_count:
        raise ValueError("입력 수와 반환 벡터 수가 일치하지 않습니다.")
    dimension = None
    for vector in vectors:
        if not isinstance(vector, list) or not vector:
            raise ValueError("비어 있거나 올바르지 않은 벡터입니다.")
        if dimension is None:
            dimension = len(vector)
        if len(vector) != dimension:
            raise ValueError("벡터 차원이 서로 다릅니다.")
        if any(type(value) not in (int, float) or not math.isfinite(value) for value in vector):
            raise ValueError("벡터에 올바르지 않은 숫자가 있습니다.")
        if not any(value != 0 for value in vector):
            raise ValueError("모든 값이 0인 벡터입니다.")
    return dimension


def main():
    print("Checking local embeddings... first load may take time.", flush=True)
    connection = http.client.HTTPConnection("127.0.0.1", 11434, timeout=120)
    started = time.perf_counter()
    try:
        payload = json.dumps({"model": MODEL, "input": TEXTS, "truncate": False}, ensure_ascii=False).encode("utf-8")
        connection.request("POST", "/api/embed", body=payload,
                           headers={"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"Ollama HTTP 상태: {response.status}. Ollama와 모델 설치 상태를 확인해 주세요.")
        raw = response.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise ValueError("응답 크기가 허용 범위를 초과했습니다.")
        data = json.loads(raw)
        dimension = validate_vectors(data, len(TEXTS))
    except (OSError, http.client.HTTPException, ValueError) as exc:
        print(f"EMBEDDING_FAILED: {exc}")
        raise SystemExit(1)
    finally:
        connection.close()
    print("EMBEDDING_OK")
    print(f"MODEL={MODEL}")
    print(f"VECTOR_COUNT={len(TEXTS)}")
    print(f"DIMENSION={dimension}")
    print(f"ELAPSED_SECONDS={time.perf_counter()-started:.2f}")
    print("Shape check only. Retrieval quality and GPU placement are not tested.")


if __name__ == "__main__":
    main()
