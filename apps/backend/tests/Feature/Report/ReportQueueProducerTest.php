<?php

namespace Tests\Feature\Report;

use App\Models\Report;
use App\Models\User;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\RateLimiter;
use Illuminate\Support\Facades\Redis;
use Illuminate\Support\Facades\Storage;
use Mockery;
use Tests\Concerns\UsesInMemoryAuthDatabase;
use Tests\TestCase;

class ReportQueueProducerTest extends TestCase
{
    use UsesInMemoryAuthDatabase;

    protected function setUp(): void
    {
        parent::setUp();
        $this->setUpInMemoryAuthDatabase();
        Storage::fake('local');
        RateLimiter::clear('reports:hourly:*');
    }

    protected function tearDown(): void
    {
        Mockery::close();
        parent::tearDown();
    }

    public function test_create_report_persists_evidence_hash_and_publishes_redis_job(): void
    {
        $user = User::factory()->create();
        $token = auth('api')->login($user);
        $this->resetJwtState();

        $file = UploadedFile::fake()->image('struk-transfer.png', 200, 200);
        $expectedSha = hash_file('sha256', $file->getRealPath());

        $capturedPayload = null;
        $redisConn = Mockery::mock();
        $redisConn->shouldReceive('rpush')
            ->once()
            ->with(
                'pulih:queue:investigations',
                Mockery::on(function (string $json) use (&$capturedPayload): bool {
                    $capturedPayload = json_decode($json, true, 512, JSON_THROW_ON_ERROR);

                    return is_array($capturedPayload);
                }),
            )
            ->andReturn(1);

        Redis::shouldReceive('connection')
            ->once()
            ->with('default')
            ->andReturn($redisConn);

        $response = $this->withHeader('Authorization', 'Bearer '.$token)
            ->post('/api/v1/reports', [
                'title' => 'Dugaan Transfer Palsu',
                'category' => 'fake_transfer',
                'description' => 'Pembeli mengirim struk mencurigakan.',
                'evidence_files' => [$file],
            ]);

        $response->assertCreated()
            ->assertJson([
                'status' => 'success',
                'data' => [
                    'status' => 'submitted',
                ],
            ])
            ->assertJsonStructure([
                'status',
                'data' => ['report_id', 'ticket_number', 'status', 'investigation_id', 'job_id', 'created_at'],
            ]);

        $reportId = $response->json('data.report_id');
        $ticket = $response->json('data.ticket_number');

        $this->assertMatchesRegularExpression('/^PLH-\d{4}-00001$/', $ticket);
        $this->assertSame('incident_investigation', $capturedPayload['job_type']);
        $this->assertSame($reportId, $capturedPayload['report_id']);
        $this->assertSame($reportId, $capturedPayload['thread_id']);
        $this->assertSame($user->id, $capturedPayload['user_id']);
        $this->assertSame('v1.0', $capturedPayload['version']);
        $this->assertSame(1, $capturedPayload['attempt']);
        $this->assertSame(3, $capturedPayload['max_attempts']);
        $this->assertCount(1, $capturedPayload['evidence_list']);
        $this->assertSame($expectedSha, $capturedPayload['evidence_list'][0]['sha256']);
        Storage::disk('local')->assertExists($capturedPayload['evidence_list'][0]['file_path']);
    }

    public function test_create_report_enforces_br01_file_validation(): void
    {
        $user = User::factory()->create();
        $token = auth('api')->login($user);
        $this->resetJwtState();

        // Unsupported extension (.exe)
        $badFile = UploadedFile::fake()->create('malware.exe', 100, 'application/octet-stream');
        $this->withHeader('Authorization', 'Bearer '.$token)
            ->post('/api/v1/reports', [
                'title' => 'File Berbahaya',
                'category' => 'malicious_apk',
                'evidence_files' => [$badFile],
            ])
            ->assertUnprocessable()
            ->assertJson(['status' => 'error'])
            ->assertJsonStructure(['errors' => ['evidence_files.0']]);

        $this->resetJwtState();

        // Image exceeding 10 MB
        $hugeImage = UploadedFile::fake()->create('huge.jpg', 11 * 1024, 'image/jpeg');
        $this->withHeader('Authorization', 'Bearer '.$token)
            ->post('/api/v1/reports', [
                'title' => 'Gambar Terlalu Besar',
                'category' => 'fake_transfer',
                'evidence_files' => [$hugeImage],
            ])
            ->assertUnprocessable()
            ->assertJsonStructure(['errors' => ['evidence_files.0']]);
    }

    public function test_create_report_enforces_br06_hourly_rate_limit(): void
    {
        $user = User::factory()->create();
        $token = auth('api')->login($user);

        $redisConn = Mockery::mock();
        $redisConn->shouldReceive('rpush')->times(5)->andReturn(1);
        Redis::shouldReceive('connection')->times(5)->with('default')->andReturn($redisConn);

        for ($i = 1; $i <= 5; $i++) {
            $this->resetJwtState();
            $file = UploadedFile::fake()->create("note-{$i}.txt", 1, 'text/plain');
            $this->withHeader('Authorization', 'Bearer '.$token)
                ->post('/api/v1/reports', [
                    'title' => "Laporan #{$i}",
                    'category' => 'phishing',
                    'evidence_files' => [$file],
                ])
                ->assertCreated();
        }

        $this->resetJwtState();
        $sixth = UploadedFile::fake()->create('note-6.txt', 1, 'text/plain');
        $response = $this->withHeader('Authorization', 'Bearer '.$token)
            ->post('/api/v1/reports', [
                'title' => 'Laporan Ke-6',
                'category' => 'phishing',
                'evidence_files' => [$sixth],
            ]);

        $response->assertStatus(429)
            ->assertJson(['status' => 'error']);
        $this->assertTrue($response->headers->has('Retry-After'));
    }

    public function test_index_and_show_enforce_rbac_ownership(): void
    {
        $owner = User::factory()->create();
        $other = User::factory()->create();
        $admin = User::factory()->admin()->create();

        $report = Report::create([
            'ticket_number' => 'PLH-2026-00010',
            'user_id' => $owner->id,
            'title' => 'Phishing Link',
            'category' => 'phishing',
            'status' => 'submitted',
            'version' => 'v1.0',
        ]);

        // Owner sees their own report in list & detail
        $ownerToken = auth('api')->login($owner);
        $this->resetJwtState();
        $this->withHeader('Authorization', 'Bearer '.$ownerToken)
            ->getJson('/api/v1/reports')
            ->assertOk()
            ->assertJsonCount(1, 'data')
            ->assertJsonPath('data.0.id', $report->id);

        $this->resetJwtState();
        $this->withHeader('Authorization', 'Bearer '.$ownerToken)
            ->getJson("/api/v1/reports/{$report->id}")
            ->assertOk()
            ->assertJsonPath('data.report.id', $report->id);

        // Other user sees empty list and 403 on detail
        $otherToken = auth('api')->login($other);
        $this->resetJwtState();
        $this->withHeader('Authorization', 'Bearer '.$otherToken)
            ->getJson('/api/v1/reports')
            ->assertOk()
            ->assertJsonCount(0, 'data');

        $this->resetJwtState();
        $this->withHeader('Authorization', 'Bearer '.$otherToken)
            ->getJson("/api/v1/reports/{$report->id}")
            ->assertForbidden();

        // Admin can view metadata on detail
        $adminToken = auth('api')->login($admin);
        $this->resetJwtState();
        $this->withHeader('Authorization', 'Bearer '.$adminToken)
            ->getJson("/api/v1/reports/{$report->id}")
            ->assertOk()
            ->assertJsonPath('data.report.id', $report->id);
    }

    public function test_upload_supplementary_evidence_bumps_version_and_enqueues_job(): void
    {
        $owner = User::factory()->create();
        $admin = User::factory()->admin()->create();

        $report = Report::create([
            'ticket_number' => 'PLH-2026-00020',
            'user_id' => $owner->id,
            'title' => 'Rekening Penipu',
            'category' => 'fake_transfer',
            'status' => 'completed',
            'version' => 'v1.0',
        ]);

        // Admin cannot upload evidence to someone else's report (SRS 3.2)
        $adminToken = auth('api')->login($admin);
        $this->resetJwtState();
        $this->withHeader('Authorization', 'Bearer '.$adminToken)
            ->post("/api/v1/reports/{$report->id}/evidences", [
                'files' => [UploadedFile::fake()->create('extra.pdf', 10, 'application/pdf')],
            ])
            ->assertForbidden();

        $ownerToken = auth('api')->login($owner);
        $this->resetJwtState();

        $capturedPayload = null;
        $redisConn = Mockery::mock();
        $redisConn->shouldReceive('rpush')
            ->once()
            ->with(
                'pulih:queue:investigations',
                Mockery::on(function (string $json) use (&$capturedPayload): bool {
                    $capturedPayload = json_decode($json, true, 512, JSON_THROW_ON_ERROR);

                    return true;
                }),
            )
            ->andReturn(1);
        Redis::shouldReceive('connection')->once()->with('default')->andReturn($redisConn);

        $response = $this->withHeader('Authorization', 'Bearer '.$ownerToken)
            ->post("/api/v1/reports/{$report->id}/evidences", [
                'files' => [UploadedFile::fake()->create('bukti-susulan.pdf', 10, 'application/pdf')],
            ]);

        $response->assertCreated()
            ->assertJsonPath('data.version', 'v1.1')
            ->assertJsonCount(1, 'data.evidences');

        $this->assertSame('v1.1', $capturedPayload['version']);
        $this->assertStringStartsWith("{$report->id}-v1.1-", $capturedPayload['thread_id']);
    }
}
