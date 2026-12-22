<?php

namespace App\Policies;

use App\Models\Report;
use App\Models\User;

/**
 * RBAC policy for incident reports (FSD-01, SRS 3.1/3.2, docs/openapi.yaml).
 *
 * - Metadata `view` is allowed for the report owner or an admin.
 * - Mutating actions, HITL approval, and sensitive file downloads remain
 *   strictly restricted to the owning user so administrators cannot browse
 *   sensitive user evidence files arbitrarily (SRS 3.2).
 */
class ReportPolicy
{
    public function viewAny(User $user): bool
    {
        return true;
    }

    public function view(User $user, Report $report): bool
    {
        return $this->isOwner($user, $report) || $user->isAdmin();
    }

    public function create(User $user): bool
    {
        return true;
    }

    public function update(User $user, Report $report): bool
    {
        return $this->isOwner($user, $report);
    }

    public function uploadEvidence(User $user, Report $report): bool
    {
        return $this->isOwner($user, $report);
    }

    public function approve(User $user, Report $report): bool
    {
        return $this->isOwner($user, $report);
    }

    public function downloadPdf(User $user, Report $report): bool
    {
        return $this->isOwner($user, $report);
    }

    public function delete(User $user, Report $report): bool
    {
        return $this->isOwner($user, $report);
    }

    private function isOwner(User $user, Report $report): bool
    {
        return $report->user_id === $user->id;
    }
}
