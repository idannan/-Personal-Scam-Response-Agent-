<?php

namespace App\Http\Controllers\Api\V1;

use App\Contracts\InvestigationQueueProducerInterface;
use App\Http\Controllers\Controller;
use App\Http\Requests\Report\CreateReportRequest;
use App\Http\Requests\Report\UploadEvidenceRequest;
use App\Http\Resources\EvidenceResource;
use App\Http\Resources\ReportResource;
use App\Models\Evidence;
use App\Models\Investigation;
use App\Models\Report;
use App\Models\User;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Collection;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Gate;
use Illuminate\Support\Facades\RateLimiter;
use Illuminate\Support\Facades\Storage;
use Illuminate\Support\Str;

class ReportController extends Controller
{
    private const HOURLY_REPORT_LIMIT = 5;

    private const DAILY_REPORT_LIMIT = 20;

    public function __construct(
        private readonly InvestigationQueueProducerInterface $producer,
    ) {}

    /**
     * List reports owned by the authenticated user (RBAC, FSD-01).
     */
    public function index(Request $request): JsonResponse
    {
        /** @var User $user */
        $user = auth('api')->user();

        $perPage = min(max((int) $request->query('per_page', 20), 1), 100);
        $query = Report::query()
            ->where('user_id', $user->id)
            ->latest('created_at');

        if ($status = $request->query('status')) {
            $query->where('status', (string) $status);
        }

        $paginator = $query->paginate($perPage);

        return response()->json([
            'status' => 'success',
            'data' => ReportResource::collection($paginator->items())->resolve($request),
            'meta' => [
                'current_page' => $paginator->currentPage(),
                'per_page' => $paginator->perPage(),
                'total' => $paginator->total(),
            ],
        ]);
    }

    /**
     * Create an incident report, persist evidence hashes privately, and
     * publish an `incident_investigation` job to Redis (FSD-02, TASK-302).
     */
    public function store(CreateReportRequest $request): JsonResponse
    {
        /** @var User $user */
        $user = auth('api')->user();

        if ($retryAfter = $this->checkRateLimits($user)) {
            return response()->json([
                'status' => 'error',
                'message' => 'Report creation quota exceeded (BR-06: max 5/hour, 20/day).',
            ], 429)->header('Retry-After', (string) $retryAfter);
        }

        $validated = $request->validated();
        /** @var array<int, UploadedFile> $files */
        $files = $request->file('evidence_files', []);

        [$report, $investigation, $evidences] = DB::transaction(function () use ($user, $validated, $files): array {
            $report = Report::create([
                'ticket_number' => $this->generateTicketNumber(),
                'user_id' => $user->id,
                'title' => $validated['title'],
                'category' => $validated['category'],
                'description' => $validated['description'] ?? null,
                'incident_date' => $validated['incident_date'] ?? null,
                'status' => 'submitted',
                'version' => 'v1.0',
            ]);

            $evidences = $this->storeEvidences($report, $files);

            $investigation = Investigation::create([
                'report_id' => $report->id,
                'thread_id' => $report->id,
                'current_node' => 'queued',
                'execution_status' => 'running',
                'started_at' => now(),
            ]);

            return [$report, $investigation, $evidences];
        });

        $this->hitRateLimits($user);

        $jobId = $this->producer->enqueue($report, $investigation, $evidences);

        return response()->json([
            'status' => 'success',
            'data' => [
                'report_id' => $report->id,
                'ticket_number' => $report->ticket_number,
                'status' => $report->status,
                'investigation_id' => $investigation->id,
                'job_id' => $jobId,
                'created_at' => $report->created_at?->toIso8601String(),
            ],
        ], 201);
    }

    /**
     * Get report detail, evidence list, investigations, and latest risk assessment.
     */
    public function show(Request $request, Report $report): JsonResponse
    {
        /** @var User $user */
        $user = auth('api')->user();
        Gate::forUser($user)->authorize('view', $report);

        $report->load([
            'evidences',
            'investigations',
            'riskAssessments' => fn ($query) => $query->latest('created_at')->limit(1),
        ]);

        return response()->json([
            'status' => 'success',
            'data' => [
                'report' => (new ReportResource($report))->resolve($request),
                'risk_assessment' => $report->riskAssessments->first(),
                'evidences' => EvidenceResource::collection($report->evidences)->resolve($request),
                'investigations' => $report->investigations->values()->all(),
            ],
        ]);
    }

    /**
     * Add supplementary evidence, bump report version, and enqueue an
     * incremental re-investigation job (FSD-07, TASK-302).
     */
    public function uploadEvidences(UploadEvidenceRequest $request, Report $report): JsonResponse
    {
        /** @var User $user */
        $user = auth('api')->user();
        Gate::forUser($user)->authorize('uploadEvidence', $report);

        /** @var array<int, UploadedFile> $files */
        $files = $request->file('files', []);

        [$newEvidences, $investigation] = DB::transaction(function () use ($report, $files): array {
            $nextVersion = $this->bumpVersion($report->version);
            $report->update([
                'version' => $nextVersion,
                'status' => 'submitted',
            ]);

            $evidences = $this->storeEvidences($report, $files);

            $investigation = Investigation::create([
                'report_id' => $report->id,
                'thread_id' => "{$report->id}-{$nextVersion}-".Str::lower(Str::random(6)),
                'current_node' => 'queued',
                'execution_status' => 'running',
                'started_at' => now(),
            ]);

            return [$evidences, $investigation];
        });

        $jobId = $this->producer->enqueue($report->fresh(), $investigation, $newEvidences);

        return response()->json([
            'status' => 'success',
            'data' => [
                'version' => $report->version,
                'investigation_id' => $investigation->id,
                'job_id' => $jobId,
                'evidences' => EvidenceResource::collection($newEvidences)->resolve($request),
            ],
        ], 201);
    }

    /**
     * Store uploaded evidence files privately with SHA-256 checksums.
     *
     * @param  array<int, UploadedFile>  $files
     * @return Collection<int, Evidence>
     */
    private function storeEvidences(Report $report, array $files): Collection
    {
        $created = collect();

        foreach ($files as $file) {
            $extension = strtolower($file->getClientOriginalExtension());
            $storedName = Str::uuid().($extension !== '' ? ".{$extension}" : '');
            $filePath = Storage::disk('local')->putFileAs(
                "evidences/{$report->id}",
                $file,
                $storedName,
            );

            $sha256 = hash_file('sha256', $file->getRealPath());

            $created->push(Evidence::create([
                'report_id' => $report->id,
                'file_name' => $file->getClientOriginalName(),
                'file_path' => (string) $filePath,
                'file_type' => $this->resolveFileType($extension),
                'mime_type' => (string) ($file->getMimeType() ?? 'application/octet-stream'),
                'file_size_bytes' => (int) ($file->getSize() ?? 0),
                'sha256_hash' => (string) $sha256,
            ]));
        }

        return $created;
    }

    private function resolveFileType(string $extension): string
    {
        return match ($extension) {
            'jpg', 'jpeg', 'png', 'webp' => 'image',
            'pdf' => 'pdf',
            'docx' => 'docx',
            default => 'txt',
        };
    }

    private function generateTicketNumber(): string
    {
        $year = now()->format('Y');
        $prefix = "PLH-{$year}-";
        $latest = Report::query()
            ->where('ticket_number', 'like', "{$prefix}%")
            ->orderByDesc('ticket_number')
            ->value('ticket_number');

        $next = 1;
        if (is_string($latest)) {
            $sequence = (int) substr($latest, strlen($prefix));
            $next = $sequence + 1;
        }

        return $prefix.str_pad((string) $next, 5, '0', STR_PAD_LEFT);
    }

    private function bumpVersion(string $current): string
    {
        if (preg_match('/^v(\d+)\.(\d+)$/', $current, $matches) === 1) {
            return 'v'.$matches[1].'.'.((int) $matches[2] + 1);
        }

        return 'v1.1';
    }

    private function checkRateLimits(User $user): ?int
    {
        $hourlyKey = "reports:hourly:{$user->id}";
        if (RateLimiter::tooManyAttempts($hourlyKey, self::HOURLY_REPORT_LIMIT)) {
            return RateLimiter::availableIn($hourlyKey);
        }

        $dailyKey = "reports:daily:{$user->id}";
        if (RateLimiter::tooManyAttempts($dailyKey, self::DAILY_REPORT_LIMIT)) {
            return RateLimiter::availableIn($dailyKey);
        }

        return null;
    }

    private function hitRateLimits(User $user): void
    {
        RateLimiter::hit("reports:hourly:{$user->id}", 3600);
        RateLimiter::hit("reports:daily:{$user->id}", 86400);
    }
}
