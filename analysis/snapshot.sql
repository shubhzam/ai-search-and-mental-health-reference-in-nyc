-- Run with psql -X -qAt -v ON_ERROR_STOP=1. One JSON object per passed answer.
SELECT row_to_json(t)
FROM (
    SELECT a.source_path AS response_key, e.execution_id, e.provider, e.prompt_id,
           e.requested_model, a.returned_model, a.batch_id, e.planned_date,
           a.started_at, a.finished_at, a.output_token_limit,
           a.metadata -> 'request' AS request,
           a.metadata -> 'transport_timeout_ms' AS request_timeout_ms,
           a.metadata -> 'plan_sha256' AS plan_sha256,
           a.raw_path, a.raw_sha256, a.response
    FROM attempts a JOIN executions e USING (execution_id)
    WHERE e.scope = 'collection' AND e.outcome = 'passed' AND a.status = 'passed'
    ORDER BY e.prompt_id, e.requested_model
) t;
