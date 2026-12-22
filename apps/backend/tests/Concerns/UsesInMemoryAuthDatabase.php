<?php

namespace Tests\Concerns;

use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Config;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use Illuminate\Support\Str;
use PHPOpenSourceSaver\JWTAuth\Facades\JWTAuth;

/**
 * Sets up an isolated SQLite in-memory database matching the TASK-104 schema
 * subset needed for Auth/RBAC tests when PostgreSQL is not running locally.
 * Does not modify the PostgreSQL migrations.
 */
trait UsesInMemoryAuthDatabase
{
    protected function setUpInMemoryAuthDatabase(): void
    {
        Config::set('database.default', 'sqlite');
        Config::set('database.connections.sqlite.database', ':memory:');
        Config::set('jwt.secret', base64_encode(random_bytes(48)));
        Config::set('jwt.blacklist_enabled', true);
        Config::set('cache.default', 'array');

        DB::purge('sqlite');
        DB::reconnect('sqlite');

        Schema::create('users', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->string('name', 255);
            $table->string('email', 255)->unique();
            $table->string('password_hash', 255);
            $table->string('role', 50)->default('user');
            $table->timestampTz('created_at')->useCurrent();
            $table->timestampTz('updated_at')->useCurrent();
        });

        Schema::create('reports', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->string('ticket_number', 50)->unique();
            $table->uuid('user_id');
            $table->string('title', 255);
            $table->string('category', 100);
            $table->text('description')->nullable();
            $table->timestampTz('incident_date')->nullable();
            $table->string('status', 50)->default('submitted');
            $table->string('version', 20)->default('v1.0');
            $table->timestampTz('created_at')->useCurrent();
            $table->timestampTz('updated_at')->useCurrent();
        });

        Schema::create('evidences', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->uuid('report_id');
            $table->string('file_name', 255);
            $table->string('file_path', 512);
            $table->string('file_type', 50);
            $table->string('mime_type', 100);
            $table->bigInteger('file_size_bytes');
            $table->string('sha256_hash', 64);
            $table->text('extracted_text')->nullable();
            $table->timestampTz('created_at')->useCurrent();
        });

        Schema::create('investigations', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->uuid('report_id');
            $table->string('thread_id', 255)->unique();
            $table->string('current_node', 100)->nullable();
            $table->string('execution_status', 50)->default('running');
            $table->text('error_message')->nullable();
            $table->timestampTz('started_at')->useCurrent();
            $table->timestampTz('completed_at')->nullable();
        });

        Schema::create('risk_assessments', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->uuid('report_id');
            $table->uuid('investigation_id');
            $table->integer('risk_score');
            $table->string('risk_level', 30);
            $table->float('confidence_score')->nullable();
            $table->json('risk_indicators');
            $table->text('summary');
            $table->timestampTz('created_at')->useCurrent();
        });

        // Ensure APP_KEY exists for Laravel runtime helpers during tests.
        if (empty(config('app.key'))) {
            Config::set('app.key', 'base64:'.base64_encode(Str::random(32)));
        }
    }

    /**
     * Clear cached guard user and JWT singleton token between simulated HTTP
     * requests in the same PHPUnit process.
     */
    protected function resetJwtState(): void
    {
        auth('api')->forgetUser();
        $this->app['auth']->forgetGuards();
        $this->app->make('tymon.jwt')->unsetToken();
        JWTAuth::unsetToken();
    }
}
