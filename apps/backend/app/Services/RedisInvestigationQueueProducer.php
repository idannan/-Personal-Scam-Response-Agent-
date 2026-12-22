<?php

namespace App\Services;

use App\Contracts\InvestigationQueueProducerInterface;
use App\Models\Evidence;
use App\Models\Investigation;
use App\Models\Report;
use Illuminate\Support\Collection;
use Illuminate\Support\Facades\Redis;
use Illuminate\Support\Str;

/**
 * Publishes language-agnostic JSON `incident_investigation` payloads to a
 * Redis list (`RPUSH`) so the Python FastAPI worker can consume them via
 * `BLPOP` without PHP serialization coupling (TASK-302, SRS §6.5).
 */
class RedisInvestigationQueueProducer implements InvestigationQueueProducerInterface
{
    /**
     * @param  Collection<int, Evidence>  $evidences
     */
    public function enqueue(Report $report, Investigation $investigation, Collection $evidences): string
    {
        $jobId = (string) Str::uuid();
        $queueKey = (string) config('services.agent_queue.queue', 'pulih:queue:investigations');
        $connectionName = (string) config('services.agent_queue.connection', 'default');
        $maxAttempts = (int) config('services.agent_queue.max_attempts', 3);

        $payload = $this->buildPayload($jobId, $report, $investigation, $evidences, $maxAttempts);

        Redis::connection($connectionName)->rpush(
            $queueKey,
            json_encode($payload, JSON_THROW_ON_ERROR | JSON_UNESCAPED_SLASHES),
        );

        return $jobId;
    }

    /**
     * Build the shared JSON contract matching apps/agent-service/worker.py
     * and apps/agent-service/models/state.py (EvidenceItem).
     *
     * @param  Collection<int, Evidence>  $evidences
     * @return array<string, mixed>
     */
    public function buildPayload(
        string $jobId,
        Report $report,
        Investigation $investigation,
        Collection $evidences,
        int $maxAttempts = 3,
    ): array {
        return [
            'job_type' => 'incident_investigation',
            'job_id' => $jobId,
            'report_id' => $report->id,
            'thread_id' => $investigation->thread_id,
            'investigation_id' => $investigation->id,
            'user_id' => $report->user_id,
            'ticket_number' => $report->ticket_number,
            'version' => $report->version,
            'category' => $report->category,
            'title' => $report->title,
            'description' => $report->description,
            'evidence_list' => $evidences->map(fn (Evidence $evidence): array => [
                'file_path' => $evidence->file_path,
                'sha256' => $evidence->sha256_hash,
                'mime_type' => $evidence->mime_type,
            ])->values()->all(),
            'attempt' => 1,
            'max_attempts' => $maxAttempts,
            'enqueued_at' => now()->toIso8601String(),
        ];
    }
}
