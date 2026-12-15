"""ML 예측 (5단계). 원칙: 예측은 반드시 기준선(항상 상승, 단순 모멘텀)과 비교하고 백테스트로 검증한 뒤에만 보여줌.

- features: 가격에서 피처 (그날까지 정보만)
- models: 모델 등록 (logistic, gbm, forest). 새 모델은 MODELS 에 한 줄
- walkforward: 일정 간격으로 다시 학습하며 다음 구간 예측 (라벨이 확정된 표본만 학습 = purge)
- evaluate: 적중률, AUC, 정보계수, 우연 여부 검정
- service: 데이터 → 검증 → 신호 전략 백테스트 → 결과
"""
