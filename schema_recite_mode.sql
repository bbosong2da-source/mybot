-- 계시록 암송: 채점 방식 기본값 (schema_recite_exam.sql 다음에 한 번만 실행)
-- 'self' 정답 보고 스스로 채점 / 'type' 암송 단계에서 답장 입력창이 바로 열림
alter table recite_members add column if not exists grade_mode text not null default 'self';
