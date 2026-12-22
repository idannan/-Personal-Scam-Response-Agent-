<?php

namespace App\Http\Controllers\Api\V1;

use App\Http\Controllers\Controller;
use App\Http\Requests\Auth\LoginRequest;
use App\Http\Requests\Auth\RegisterRequest;
use App\Http\Resources\UserResource;
use App\Models\User;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use PHPOpenSourceSaver\JWTAuth\JWTGuard;

class AuthController extends Controller
{
    /**
     * Register a new user account with the default `user` role (FSD-01).
     */
    public function register(RegisterRequest $request): JsonResponse
    {
        $validated = $request->validated();

        $user = User::create([
            'name' => $validated['name'],
            'email' => $validated['email'],
            'password_hash' => $validated['password'],
            // Always force default role to prevent self-escalation.
            'role' => User::ROLE_USER,
        ]);

        $user->refresh();

        return response()->json([
            'status' => 'success',
            'data' => (new UserResource($user))->resolve($request),
        ], 201);
    }

    /**
     * Authenticate credentials and issue a signed Bearer JWT.
     */
    public function login(LoginRequest $request): JsonResponse
    {
        $credentials = $request->validated();

        $guard = $this->guard();
        $token = $guard->attempt($credentials);

        if (! $token) {
            return response()->json([
                'status' => 'error',
                'message' => 'Invalid email or password.',
            ], 401);
        }

        /** @var User $user */
        $user = $guard->user();

        return $this->tokenResponse($request, $token, $user);
    }

    /**
     * Return the currently authenticated user's profile.
     */
    public function me(Request $request): JsonResponse
    {
        /** @var User $user */
        $user = $this->guard()->user();

        return response()->json([
            'status' => 'success',
            'data' => (new UserResource($user))->resolve($request),
        ]);
    }

    /**
     * Rotate and reissue a fresh JWT while invalidating the previous token.
     */
    public function refresh(Request $request): JsonResponse
    {
        $guard = $this->guard();

        /** @var User $user */
        $user = $guard->user();
        $token = $guard->refresh();

        return $this->tokenResponse($request, $token, $user);
    }

    /**
     * Invalidate the current JWT token (blacklist enabled).
     */
    public function logout(): JsonResponse
    {
        $this->guard()->logout();

        return response()->json([
            'status' => 'success',
            'message' => 'Successfully logged out.',
        ]);
    }

    private function tokenResponse(Request $request, string $token, User $user): JsonResponse
    {
        return response()->json([
            'status' => 'success',
            'data' => [
                'token' => $token,
                'token_type' => 'Bearer',
                'expires_in' => $this->guard()->factory()->getTTL() * 60,
                'user' => (new UserResource($user))->resolve($request),
            ],
        ]);
    }

    private function guard(): JWTGuard
    {
        /** @var JWTGuard $guard */
        $guard = auth('api');

        return $guard;
    }
}
