<?php

namespace App\Contracts;

use App\Models\Evidence;
use App\Models\Investigation;
use App\Models\Report;
use Illuminate\Support\Collection;

/**
 * Contract for publishing incident_investigation jobs to the Redis queue
 * consumed by the Python FastAPI LangGraph worker (SRS §6.5, TASK-302).
 */
interface InvestigationQueueProducerInterface
{
    /**
     * Publish an investigation job payload as JSON and return the job id.
     *
     * @param  Collection<int, Evidence>  $evidences
     */
    public function enqueue(Report $report, Investigation $investigation, Collection $evidences): string;
}
