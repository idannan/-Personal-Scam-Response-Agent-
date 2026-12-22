<?php

namespace Tests\Feature\Auth;

use App\Models\Report;
use App\Models\User;
use Illuminate\Support\Facades\Gate;
use Illuminate\Support\Facades\Route;
use Tests\Concerns\UsesInMemoryAuthDatabase;
use Tests\TestCase;

class RbacAuthorizationTest extends TestCase
{
    use UsesInMemoryAuthDatabase;

    protected function setUp(): void
    {
        parent::setUp();
        $this->setUpInMemoryAuthDatabase();

        Route::middleware(['api', 'auth:api', 'role:admin'])
            ->get('/api/v1/_test/admin-only', fn () => response()->json(['status' => 'success']));

        Route::middleware(['api', 'auth:api', 'role:user,admin'])
            ->get('/api/v1/_test/any-role', fn () => response()->json(['status' => 'success']));
    }

    public function test_role_middleware_enforces_unauthenticated_401_and_forbidden_403(): void
    {
        $this->getJson('/api/v1/_test/admin-only')
            ->assertUnauthorized()
            ->assertJson(['status' => 'error']);

        $regularUser = User::factory()->create();
        $userToken = auth('api')->login($regularUser);
        $this->resetJwtState();

        $this->withHeader('Authorization', 'Bearer '.$userToken)
            ->getJson('/api/v1/_test/admin-only')
            ->assertForbidden()
            ->assertJson([
                'status' => 'error',
                'message' => 'Forbidden: insufficient role permissions.',
            ]);

        $this->resetJwtState();

        $this->withHeader('Authorization', 'Bearer '.$userToken)
            ->getJson('/api/v1/_test/any-role')
            ->assertOk();

        $this->resetJwtState();

        $admin = User::factory()->admin()->create();
        $adminToken = auth('api')->login($admin);
        $this->resetJwtState();

        $this->withHeader('Authorization', 'Bearer '.$adminToken)
            ->getJson('/api/v1/_test/admin-only')
            ->assertOk()
            ->assertJson(['status' => 'success']);

        $this->resetJwtState();

        $this->withHeader('Authorization', 'Bearer '.$adminToken)
            ->getJson('/api/v1/_test/any-role')
            ->assertOk();
    }

    public function test_report_policy_enforces_owner_and_admin_boundaries(): void
    {
        $owner = User::factory()->create();
        $otherUser = User::factory()->create();
        $admin = User::factory()->admin()->create();

        $report = Report::create([
            'ticket_number' => 'PLH-2026-00001',
            'user_id' => $owner->id,
            'title' => 'Dugaan Transfer Palsu',
            'category' => 'fake_transfer',
            'status' => 'submitted',
            'version' => 'v1.0',
        ]);

        // Owner has full access to their own report.
        $this->assertTrue(Gate::forUser($owner)->allows('view', $report));
        $this->assertTrue(Gate::forUser($owner)->allows('update', $report));
        $this->assertTrue(Gate::forUser($owner)->allows('uploadEvidence', $report));
        $this->assertTrue(Gate::forUser($owner)->allows('approve', $report));
        $this->assertTrue(Gate::forUser($owner)->allows('downloadPdf', $report));
        $this->assertTrue(Gate::forUser($owner)->allows('delete', $report));
        $this->assertFalse(Gate::forUser($owner)->allows('access-admin'));

        // Another regular user is denied everything on someone else's report.
        $this->assertFalse(Gate::forUser($otherUser)->allows('view', $report));
        $this->assertFalse(Gate::forUser($otherUser)->allows('update', $report));
        $this->assertFalse(Gate::forUser($otherUser)->allows('uploadEvidence', $report));
        $this->assertFalse(Gate::forUser($otherUser)->allows('approve', $report));
        $this->assertFalse(Gate::forUser($otherUser)->allows('downloadPdf', $report));
        $this->assertFalse(Gate::forUser($otherUser)->allows('delete', $report));

        // Admin can view report metadata & pass access-admin gate, but cannot
        // approve, mutate, or download sensitive user files (SRS 3.2).
        $this->assertTrue(Gate::forUser($admin)->allows('access-admin'));
        $this->assertTrue(Gate::forUser($admin)->allows('view', $report));
        $this->assertFalse(Gate::forUser($admin)->allows('update', $report));
        $this->assertFalse(Gate::forUser($admin)->allows('uploadEvidence', $report));
        $this->assertFalse(Gate::forUser($admin)->allows('approve', $report));
        $this->assertFalse(Gate::forUser($admin)->allows('downloadPdf', $report));
        $this->assertFalse(Gate::forUser($admin)->allows('delete', $report));
    }

    public function test_user_role_helpers(): void
    {
        $user = User::factory()->create();
        $admin = User::factory()->admin()->create();

        $this->assertFalse($user->isAdmin());
        $this->assertTrue($user->hasRole(User::ROLE_USER));
        $this->assertFalse($user->hasRole(User::ROLE_ADMIN));
        $this->assertTrue($user->hasRole(User::ROLE_USER, User::ROLE_ADMIN));

        $this->assertTrue($admin->isAdmin());
        $this->assertTrue($admin->hasRole(User::ROLE_ADMIN));
        $this->assertFalse($admin->hasRole(User::ROLE_USER));
    }
}
