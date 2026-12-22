<?php

namespace Tests\Feature\Auth;

use App\Models\User;
use Illuminate\Support\Facades\Hash;
use PHPOpenSourceSaver\JWTAuth\Facades\JWTAuth;
use Tests\Concerns\UsesInMemoryAuthDatabase;
use Tests\TestCase;

class JwtAuthTest extends TestCase
{
    use UsesInMemoryAuthDatabase;

    protected function setUp(): void
    {
        parent::setUp();
        $this->setUpInMemoryAuthDatabase();
    }

    public function test_register_creates_user_with_hashed_password_and_default_user_role(): void
    {
        $response = $this->postJson('/api/v1/auth/register', [
            'name' => '  Budi Santoso  ',
            'email' => '  Budi@Example.com ',
            'password' => 'Aman1234',
            'role' => User::ROLE_ADMIN, // Must be ignored (no privilege escalation)
        ]);

        $response->assertCreated()
            ->assertJsonStructure([
                'status',
                'data' => ['id', 'name', 'email', 'role', 'created_at'],
            ])
            ->assertJson([
                'status' => 'success',
                'data' => [
                    'name' => 'Budi Santoso',
                    'email' => 'budi@example.com',
                    'role' => User::ROLE_USER,
                ],
            ])
            ->assertJsonMissingPath('data.password_hash')
            ->assertJsonMissingPath('data.password');

        $user = User::where('email', 'budi@example.com')->firstOrFail();
        $this->assertSame(User::ROLE_USER, $user->role);
        $this->assertNotSame('Aman1234', $user->password_hash);
        $this->assertTrue(Hash::check('Aman1234', $user->password_hash));
    }

    public function test_register_rejects_duplicate_email_case_insensitively(): void
    {
        User::factory()->create([
            'email' => 'siti@example.com',
        ]);

        $response = $this->postJson('/api/v1/auth/register', [
            'name' => 'Siti Lain',
            'email' => 'SITI@EXAMPLE.COM',
            'password' => 'Password1',
        ]);

        $response->assertUnprocessable()
            ->assertJson(['status' => 'error'])
            ->assertJsonStructure(['status', 'message', 'errors' => ['email']]);
    }

    public function test_register_enforces_fsd_password_strength(): void
    {
        foreach (['Ab1', 'abcdefgh', '12345678'] as $weakPassword) {
            $response = $this->postJson('/api/v1/auth/register', [
                'name' => 'User Test',
                'email' => uniqid('u', true).'@example.com',
                'password' => $weakPassword,
            ]);

            $response->assertUnprocessable()
                ->assertJson(['status' => 'error'])
                ->assertJsonStructure(['status', 'message', 'errors' => ['password']]);
        }
    }

    public function test_login_issues_valid_bearer_jwt_with_role_claim(): void
    {
        $user = User::factory()->create([
            'email' => 'korban@example.com',
            'password_hash' => 'Rahasia123',
            'role' => User::ROLE_USER,
        ]);

        $response = $this->postJson('/api/v1/auth/login', [
            'email' => 'KORBAN@example.com',
            'password' => 'Rahasia123',
        ]);

        $response->assertOk()
            ->assertJson([
                'status' => 'success',
                'data' => [
                    'token_type' => 'Bearer',
                    'user' => [
                        'id' => $user->id,
                        'email' => 'korban@example.com',
                        'role' => User::ROLE_USER,
                    ],
                ],
            ])
            ->assertJsonStructure([
                'status',
                'data' => ['token', 'token_type', 'expires_in', 'user'],
            ]);

        $token = $response->json('data.token');
        $payload = JWTAuth::setToken($token)->getPayload();

        $this->assertSame($user->id, $payload->get('sub'));
        $this->assertSame(User::ROLE_USER, $payload->get('role'));
        $this->assertGreaterThan(0, $response->json('data.expires_in'));
    }

    public function test_login_rejects_invalid_credentials(): void
    {
        User::factory()->create([
            'email' => 'user@example.com',
            'password_hash' => 'Password1',
        ]);

        $this->postJson('/api/v1/auth/login', [
            'email' => 'user@example.com',
            'password' => 'WrongPass1',
        ])->assertUnauthorized()
            ->assertJson(['status' => 'error']);

        $this->postJson('/api/v1/auth/login', [
            'email' => 'unknown@example.com',
            'password' => 'Password1',
        ])->assertUnauthorized()
            ->assertJson(['status' => 'error']);
    }

    public function test_me_requires_valid_bearer_token(): void
    {
        // Even without Accept: application/json header, API must return 401 JSON.
        $this->get('/api/v1/auth/me')
            ->assertUnauthorized()
            ->assertJson(['status' => 'error']);

        $this->withHeader('Authorization', 'Bearer not.a.valid.jwt')
            ->getJson('/api/v1/auth/me')
            ->assertUnauthorized()
            ->assertJson(['status' => 'error']);

        $user = User::factory()->create();
        $token = auth('api')->login($user);
        $this->resetJwtState();

        // Tampered signature must fail.
        $tampered = substr($token, 0, -4).'XXXX';
        $this->withHeader('Authorization', 'Bearer '.$tampered)
            ->getJson('/api/v1/auth/me')
            ->assertUnauthorized()
            ->assertJson(['status' => 'error']);

        $this->resetJwtState();

        $this->withHeader('Authorization', 'Bearer '.$token)
            ->getJson('/api/v1/auth/me')
            ->assertOk()
            ->assertJson([
                'status' => 'success',
                'data' => [
                    'id' => $user->id,
                    'email' => $user->email,
                    'role' => $user->role,
                ],
            ]);
    }

    public function test_refresh_rotates_token_and_invalidates_previous_token(): void
    {
        $user = User::factory()->admin()->create();
        $oldToken = auth('api')->login($user);
        $this->resetJwtState();

        $response = $this->withHeader('Authorization', 'Bearer '.$oldToken)
            ->postJson('/api/v1/auth/refresh');

        $response->assertOk()
            ->assertJson([
                'status' => 'success',
                'data' => [
                    'token_type' => 'Bearer',
                    'user' => [
                        'id' => $user->id,
                        'role' => User::ROLE_ADMIN,
                    ],
                ],
            ]);

        $newToken = $response->json('data.token');
        $this->assertNotSame($oldToken, $newToken);

        $newPayload = JWTAuth::setToken($newToken)->getPayload();
        $this->assertSame($user->id, $newPayload->get('sub'));
        $this->assertSame(User::ROLE_ADMIN, $newPayload->get('role'));

        $this->resetJwtState();

        $this->withHeader('Authorization', 'Bearer '.$oldToken)
            ->getJson('/api/v1/auth/me')
            ->assertUnauthorized();

        $this->resetJwtState();

        $this->withHeader('Authorization', 'Bearer '.$newToken)
            ->getJson('/api/v1/auth/me')
            ->assertOk()
            ->assertJson(['data' => ['id' => $user->id]]);
    }

    public function test_logout_blacklists_token(): void
    {
        $user = User::factory()->create();
        $token = auth('api')->login($user);
        $this->resetJwtState();

        $this->withHeader('Authorization', 'Bearer '.$token)
            ->postJson('/api/v1/auth/logout')
            ->assertOk()
            ->assertJson(['status' => 'success']);

        $this->resetJwtState();

        $this->withHeader('Authorization', 'Bearer '.$token)
            ->getJson('/api/v1/auth/me')
            ->assertUnauthorized()
            ->assertJson(['status' => 'error']);
    }
}
