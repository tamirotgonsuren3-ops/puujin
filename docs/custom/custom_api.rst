Custom Skystream API
==================

Custom Skystream는 기존 Skystream API를 확장하여 KIM(한국 통합 모델) 기상 데이터 지원과 매크로 예측 기능을 추가합니다.

API 개요
--------

**기본 URL**: ``/api/v1/``

**지원 모델**:
- ``gfs``: 전 지구 예보 시스템 (Global Forecast System)
- ``kim``: 한국 통합 모델 (Korea Integrated Model)

인증 (Authentication)   <- 배포시 구현 가능성 존재
---------------------

모든 API 요청에는 인증이 필요합니다. 발급받은 API 키를 HTTP 요청 헤더에 포함하여 요청해야 합니다.

**인증 헤더**:

.. code-block:: http

   X-API-Key: {your_api_key}

**API 키 발급**:

API 키는 서비스 대시보드에서 발급받을 수 있습니다. 각 키는 고유하며 요청량 추적 및 접근 제어에 사용됩니다.

**인증 오류**:

.. list-table::
   :header-rows: 1

   * - HTTP 상태
     - 설명
     - 해결 방법
   * - ``401 Unauthorized``
     - API 키가 제공되지 않음
     - X-API-Key 헤더 추가
   * - ``403 Forbidden``
     - 유효하지 않은 API 키
     - 올바른 API 키 확인
   * - ``429 Too Many Requests``
     - 사용량 제한 초과
     - 요청 간격 조정 또는 계정 업그레이드

사용량 제한 (Rate Limiting)  <- 배포시 구현 가능성 존재
---------------------------

API 호출 횟수는 다음과 같이 제한됩니다:

**제한 정책**:

.. list-table::
   :header-rows: 1

   * - API 유형
     - 분당 제한
     - 일일 제한
     - 동시 요청
   * - 단일 예측 API
     - 60회
     - 1,000회
     - 5개
   * - 매크로 예측 API
     - 5회
     - 50회
     - 2개
   * - 상태 조회 API
     - 300회
     - 무제한
     - 10개

**응답 헤더**:

사용량 제한 관련 정보는 다음 HTTP 헤더로 제공됩니다:

.. code-block:: http

   X-RateLimit-Limit: 60
   X-RateLimit-Remaining: 45
   X-RateLimit-Reset: 1694764800

**제한 초과 시**:

.. code-block:: json

   {
     "error": {
       "type": "RateLimitExceeded",
       "description": "API rate limit exceeded. Try again in 60 seconds."
     },
     "retry_after": 60
   }

API 엔드포인트
--------------

단일 예측 API
~~~~~~~~~~~~~

**엔드포인트**: ``GET /api/v1/``

**설명**: 단일 풍선 궤적 예측을 수행합니다.

**요청 방식**: HTTP GET (쿼리 파라미터)

**필수 매개변수**:

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - 매개변수
     - 타입
     - 설명
   * - ``launch_latitude``
     - float
     - 발사 위도 (-90.0 ~ 90.0)
   * - ``launch_longitude``
     - float
     - 발사 경도 (0.0 ~ 360.0)
   * - ``launch_datetime``
     - string
     - 발사 시간 (RFC3339 형식, 예: "2024-09-15T09:00:00Z")
   * - ``ascent_rate``
     - float
     - 상승 속도 (m/s, > 0)
   * - ``burst_altitude``
     - float
     - 파열 고도 (m, 발사고도보다 높음)
   * - ``descent_rate``
     - float
     - 하강 속도 (m/s, > 0)

**선택적 매개변수**:

.. list-table::
   :header-rows: 1
   :widths: 20 15 15 50

   * - 매개변수
     - 타입
     - 기본값
     - 설명
   * - ``launch_altitude``
     - float
     - 자동계산
     - 발사 고도 (m). 제공하지 않으면 Ruaumoko에서 자동 조회
   * - ``dataset``
     - string
     - "latest"
     - 사용할 데이터셋 ("latest", "gfs", "kim", 또는 RFC3339 타임스탬프)
   * - ``profile``
     - string
     - "standard_profile"
     - 예측 프로파일 ("standard_profile" 또는 "float_profile")
   * - ``format``
     - string
     - "json"
     - 출력 형식 ("json", "csv", "kml")

**응답 형식**: JSON

**HTTP 상태 코드**:
- ``200 OK``: 성공
- ``400 Bad Request``: 잘못된 매개변수
- ``404 Not Found``: 데이터셋을 찾을 수 없음
- ``500 Internal Server Error``: 서버 오류

매크로 예측 API  
~~~~~~~~~~~~~~~

**엔드포인트**: ``POST /api/v1/macro_predict``

**설명**: 300개의 변형된 시나리오로 불확실성 분석을 수행하고 GFS/KIM 모델을 비교합니다.

**요청 방식**: HTTP POST (JSON body)

**Content-Type**: ``application/json``

**필수 JSON 필드**:

.. list-table::
   :header-rows: 1
   :widths: 25 15 60

   * - 필드
     - 타입
     - 설명
   * - ``launch_latitude``
     - float
     - 발사 위도 (-90.0 ~ 90.0)
   * - ``launch_longitude``
     - float
     - 발사 경도 (0.0 ~ 360.0)
   * - ``launch_datetime``
     - string
     - 발사 시간 (RFC3339 형식)
   * - ``ascent_rate``
     - float
     - 기준 상승 속도 (m/s, > 0)
   * - ``burst_altitude``
     - float
     - 기준 파열 고도 (m)
   * - ``descent_rate``
     - float
     - 기준 하강 속도 (m/s, > 0)

**선택적 JSON 필드**:

.. list-table::
   :header-rows: 1
   :widths: 25 15 60

   * - 필드
     - 타입
     - 설명
   * - ``launch_altitude``
     - float
     - 발사 고도 (m). 생략시 자동 계산(ruaumoko)

**응답 형식**: JSON (GFS/KIM 모델별 결과 및 통계)

**HTTP 상태 코드**:
- ``200 OK``: 성공
- ``400 Bad Request``: 잘못된 JSON 또는 필수 필드 누락
- ``500 Internal Server Error``: 서버 오류

**처리 방식**: 비동기 처리 (Asynchronous)

매크로 예측은 처리 시간이 5-15분으로 길기 때문에 비동기적으로 처리됩니다:

1. **요청 제출**: POST 요청 시 즉시 ``202 Accepted`` 응답과 작업 ID 반환
2. **상태 조회**: 작업 ID로 주기적 상태 확인
3. **결과 수신**: 완료 시 최종 결과 반환

**초기 응답** (202 Accepted):

.. code-block:: json

   {
     "job_id": "macro_20240915_093045_abc123",
     "status": "submitted",
     "estimated_completion": "2024-09-15T09:45:00Z",
     "status_url": "/api/v1/macro_predict/status/macro_20240915_093045_abc123"
   }

매크로 예측 상태 조회 API <- 구현 안함
~~~~~~~~~~~~~~~~~~~~~~~~~

**엔드포인트**: ``GET /api/v1/macro_predict/status/{job_id}``

**설명**: 제출된 매크로 예측 작업의 진행 상태를 조회합니다.

**URL 매개변수**:

.. list-table::
   :header-rows: 1

   * - 매개변수
     - 타입
     - 설명
   * - ``job_id``
     - string
     - 매크로 예측 요청 시 반환된 작업 ID

**응답 상태별 예시**:

**처리 중**:

.. code-block:: json

   {
     "job_id": "macro_20240915_093045_abc123",
     "status": "processing",
     "progress": {
       "completed_scenarios": 150,
       "total_scenarios": 600,
       "completion_percentage": 25,
       "current_model": "gfs"
     },
     "started_at": "2024-09-15T09:30:45Z",
     "estimated_completion": "2024-09-15T09:45:00Z"
   }

**완료**:

.. code-block:: json

   {
     "job_id": "macro_20240915_093045_abc123",
     "status": "completed",
     "started_at": "2024-09-15T09:30:45Z",
     "completed_at": "2024-09-15T09:42:15Z",
     "result": {
       "run_metadata": {...},
       "comparison_results": {...}
     }
   }

**실패**:

.. code-block:: json

   {
     "job_id": "macro_20240915_093045_abc123",
     "status": "failed",
     "started_at": "2024-09-15T09:30:45Z",
     "failed_at": "2024-09-15T09:35:20Z",
     "error": {
       "type": "DatasetNotAvailable",
       "description": "Required weather datasets are not available for the specified time range."
     }
   }

데이터 상태 API <- 구현안함
~~~~~~~~~~~~~~~

**엔드포인트**: ``GET /api/v1/status``

**설명**: 현재 사용 가능한 최신 기상 데이터셋 정보를 반환합니다.

**응답 예시**:

.. code-block:: json

   {
     "service_status": "operational",
     "latest_datasets": {
       "gfs": {
         "timestamp": "2024-09-15T12:00:00Z",
         "coverage": "global",
         "resolution": "0.25°",
         "forecast_hours": 384
       },
       "kim": {
         "timestamp": "2024-09-15T09:00:00Z",
         "coverage": "east_asia",
         "resolution": "0.125°",
         "forecast_hours": 87
       }
     },
     "system_info": {
       "api_version": "1.0",
       "last_updated": "2024-09-15T15:01:00Z",
       "uptime_seconds": 86400,
       "active_predictions": 12
     }
   }

새로운 기능
-----------

KIM 모델 지원
~~~~~~~~~~~~~

Custom Skystream는 KMA(기상청)에서 제공하는 KIM 모델 데이터를 지원합니다.

**요청 예시**:

.. code-block:: bash

   $ curl "http://localhost:5000/api/v1/?launch_latitude=37.5&launch_longitude=127.0&launch_datetime=2024-09-15T09:00:00Z&ascent_rate=5&burst_altitude=30000&descent_rate=10&dataset=kim"

**응답**:

.. code-block:: json

   {
     "request": {
       "launch_latitude": 37.5,
       "launch_longitude": 127.0,
       "launch_datetime": "2024-09-15T09:00:00Z",
       "ascent_rate": 5.0,
       "burst_altitude": 30000.0,
       "descent_rate": 10.0,
       "dataset": "2024-09-15T06:00:00Z",
       "model": "kim",
       "profile": "standard_profile",
       "version": 1
     },
     "prediction": [
       {
         "stage": "ascent",
         "trajectory": [...]
       },
       {
         "stage": "descent", 
         "trajectory": [...]
       }
     ],
     "metadata": {
       "start_datetime": "2024-09-15T09:30:00Z",
       "complete_datetime": "2024-09-15T09:30:05Z"
     }
   }

**변형 매개변수**:

- ``ascent_rate``: 기본값의 ±10% 정규분포
- ``descent_rate``: 기본값의 ±10% 정규분포  
- ``burst_altitude``: 기본값 ±500m 정규분포

KIM 데이터 처리 워크플로우
--------------------------

KIM 데이터는 다음 단계로 처리됩니다:

**데이터 흐름도**:

.. code-block::

   [KMA 기상자료개방포털]
             |
             | (매시 15분 자동 실행)
             v
   ┌─────────────────────────┐
   │   kmadown.py           │ ← Selenium 기반 자동 다운로드
   │   GRIB2 원본 파일       │
   │   다운로드              │
   └─────────────────────────┘
             |
             v
   ┌─────────────────────────┐
   │   fetch_kim.sh         │ ← KMA API + wget
   │   GRIB2 → NetCDF4      │
   │   포맷 변환             │
   └─────────────────────────┘
             |
             v
   ┌─────────────────────────┐
   │   process_kim.sh       │ ← 격자 보간 및 재구성, wgrib2 도구
   │   GFS 호환 격자로       │
   │   보간 및 패키징        │
   └─────────────────────────┘
             |
             v
   ┌─────────────────────────┐
   │  Skystream 호환 데이터셋  │ ← /datasets/kim/ 저장
   │  (Binary 형식)          │
   └─────────────────────────┘
             |
             v
   ┌─────────────────────────┐
   │   Custom Skystream API   │ ← dataset=kim 매개변수
   │   (dataset=kim)        │
   └─────────────────────────┘
             |
             v
        [예측 결과]

**단계별 상세 설명**:

1. **자동 다운로드** (``kmadown.py``):
   - **스케줄**: 매시 15분 cron 작업
   - **방식**: Selenium WebDriver로 브라우저 자동화
   - **대상**: KMA RDPS GRIB2 파일 (한국 지역, 3시간 간격)
   - **저장 위치**: ``C:\kma_rdps_data\``

2. **포맷 변환** (``fetch_kim.sh``):
   - **도구**: CDO (Climate Data Operators)
   - **입력**: GRIB2 형식 원본 파일
   - **출력**: NetCDF4 형식 중간 파일
   - **처리**: 메타데이터 정규화

3. **격자 처리** (``process_kim.sh``):
   - **보간**: KIM 격자 → GFS 호환 격자 (0.25° 해상도)
   - **변수 매핑**: 풍속(U,V), 온도, 습도, 기압
   - **시간 축**: UTC 기준 시간 정렬
   - **출력**: Skystream 바이너리 형식

4. **API 통합**:
   - **매개변수**: ``dataset=kim`` 또는 ``dataset=latest``
   - **디렉토리**: ``/datasets/kim/YYYYMMDDHHMM``
   - **호환성**: 기존 GFS API와 동일한 인터페이스

**처리 주기**:

.. list-table::
   :header-rows: 1

   * - 시간
     - KMA 데이터 발표
     - 다운로드 시작
     - API 사용 가능
   * - 00:00 KST
     - 00:15 KST
     - 00:15 KST
     - 00:45 KST
   * - 06:00 KST  
     - 06:15 KST
     - 06:15 KST
     - 06:45 KST
   * - 12:00 KST
     - 12:15 KST
     - 12:15 KST
     - 12:45 KST
   * - 18:00 KST
     - 18:15 KST
     - 18:15 KST
     - 18:45 KST

**데이터 품질 보장**:

- **중복 방지**: 이미 존재하는 파일은 건너뛰기
- **무결성 검사**: 파일 크기 및 헤더 정보 검증
- **로그 기록**: 모든 처리 단계 상세 로그
- **오류 복구**: 네트워크 오류 시 자동 재시도 (최대 3회)

매개변수 참조
-------------

**기존 매개변수** (모든 요청에 적용):

.. list-table::
   :header-rows: 1

   * - 매개변수
     - 필수
     - 기본값
     - 설명
   * - ``launch_latitude``
     - 필수
     - 
     - 발사 위도 (십진도, -90~90)
   * - ``launch_longitude``
     - 필수
     - 
     - 발사 경도 (십진도, 0~360)
   * - ``launch_datetime``
     - 필수
     - 
     - 발사 시간 (RFC3339 형식)
   * - ``ascent_rate``
     - 필수
     - 
     - 상승 속도 (m/s, >0)
   * - ``burst_altitude``
     - 필수
     - 
     - 파열 고도 (m, 발사고도보다 높음)
   * - ``descent_rate``
     - 필수
     - 
     - 하강 속도 (m/s, >0)

**새로운 매개변수**:

.. list-table::
   :header-rows: 1

   * - 매개변수
     - 필수
     - 기본값
     - 설명
   * - ``model``
     - 선택
     - ``gfs``
     - 사용할 기상 모델 (``gfs`` 또는 ``kim``)
   * - ``dataset``
     - 선택
     - ``latest``
     - 데이터셋 타임스탬프 또는 모델명 (``gfs``, ``kim``, 또는 RFC3339 형식)

통계 출력
---------

매크로 예측은 다음 통계를 생성합니다:

**착륙점 통계**:
- 평균 위도/경도
- 표준편차
- 신뢰구간 (95%)

**비행 시간 통계**:
- 평균 비행 시간
- 표준편차
- 분포 히스토그램

**출력 파일**:
- ``ideal_trajectory.csv``: 이상적 궤적 CSV
- ``ideal_trajectory.kml``: 이상적 궤적 KML
- ``ensemble_landing_points.csv``: 모든 착륙점 데이터
- ``statistics_summary.json``: 요약 통계

오류 처리
---------

Custom Skystream는 다음 오류 유형을 반환합니다:

.. list-table::
   :header-rows: 1

   * - 오류 유형
     - HTTP 상태
     - 설명
   * - ``RequestException``
     - 400
     - 잘못된 요청 매개변수
   * - ``InvalidDatasetException``
     - 404
     - 요청된 데이터셋을 찾을 수 없음
   * - ``PredictionException``
     - 500
     - 예측 계산 오류
   * - ``InternalException``
     - 500
     - 내부 서버 오류

사용 예시
---------

**단일 예측 (KIM 모델)**:

.. code-block:: bash

   curl -X GET "http://localhost:5000/api/v1/" \
     -d "launch_latitude=37.5" \
     -d "launch_longitude=127.0" \
     -d "launch_datetime=2024-09-15T09:00:00Z" \
     -d "ascent_rate=5" \
     -d "burst_altitude=30000" \
     -d "descent_rate=10" \
     -d "dataset=kim"

**매크로 예측**:

.. code-block:: bash

   curl -X GET "http://localhost:5000/api/v1/macro_predict" \
     -H "Content-Type: application/json" \
     -d '{
       "launch_latitude": 37.5,
       "launch_longitude": 127.0,
       "launch_datetime": "2024-09-15T09:00:00Z",
       "ascent_rate": 5.0,
       "burst_altitude": 30000.0,
       "descent_rate": 10.0
     }'

**Python 클라이언트 예시**:

.. code-block:: python

   import requests
   import json

   # 매크로 예측 실행
   config = {
       "launch_latitude": 37.5,
       "launch_longitude": 127.0,
       "launch_datetime": "2024-09-15T09:00:00Z",
       "ascent_rate": 5.0,
       "burst_altitude": 30000.0,
       "descent_rate": 10.0
   }

   response = requests.post(
       "http://localhost:5000/api/v1/macro_predict",
       json=config
   )

   results = response.json()
   print(json.dumps(results, indent=2))

배포 및 설정
------------

**환경 변수**:

- ``WIND_DATASET_DIR``: 기상 데이터 디렉토리 경로
- ``ELEVATION_DATASET``: 고도 데이터셋 경로

**디렉토리 구조**:

.. code-block::

   WIND_DATASET_DIR/
   ├── gfs/          # GFS 데이터
   └── kim/          # KIM 데이터
       ├── 202409150600
       ├── 202409151200
       └── ...

제한사항
--------

- KIM 모델은 한국 및 동아시아 지역에 최적화됨
- 매크로 예측은 300개 시나리오로 제한
- 동시 요청 수 제한 권장 (서버 리소스 고려)

추가 정보
---------

- `원본 Skystream 문서 <http://predict.cusf.co.uk/api/v1/>`_
- `KMA 기상자료개방포털 <https://data.kma.go.kr/>`_
- `skystream 프로젝트 GitHub <https://github.com/cuspaceflight/skystream>`_