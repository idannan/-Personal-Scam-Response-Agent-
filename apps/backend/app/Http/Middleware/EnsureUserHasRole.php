<?php

namespace App\Http\Middleware;

use App\Models\User;
use Closure;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;

/**
 * Role-Based Access Control (RBAC) middleware.
 *
 * Usage: `->middleware(['auth:api', 'role:admin'])`
 *    or: `->middleware(['auth:api', 'role:user,admin'])`
 */
class EnsureUserHasRole
{
    public function handle(Request $request, Closure $next, string ...$roles): Response
    {
        $user = $request->user('api') ?? $request->user();

        if (! $user instanceof User) {
            return response()->json([
                'status' => 'error',
                'message' => 'Unauthenticated.',
            ], 401);
        }

        if ($roles === [] || ! $user->hasRole(...$roles)) {
            return response()->json([
                'status' => 'error',
                'message' => 'Forbidden: insufficient role permissions.',
            ], 403);
        }

        return $next($request);
    }
}
